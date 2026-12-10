"""Live watch on the Pi Camera: detect + track printed chickens, publish detections, and serve video.

    python pi_live_watch.py MODEL --expected 3 --roi 0.3,0.55,1,1
    python pi_live_watch.py MODEL --mqtt-host 127.0.0.1 --mqtt-password "$SPG_VISION_PASSWORD"

Jury demo with the 3D-printed chickens (MODEL = `figures`: colour detector, figure_detector.py):

    python pi_live_watch.py figures --demo --expected 5 --roi 0.1,0.1,0.9,0.9 --mqtt-host 127.0.0.1

`--demo` reports every 2 s and turns on the isolated / flipped rule: a figure taken away from the
others and laid on its side turns red within ~2 s of the hand leaving the picture, and its alert
("fallen" or "isolated", with its box) goes to the edge, which pushes it to the farmer's app.
`--source 0` (or a video file) uses OpenCV instead of the CSI camera, to rehearse on a laptop.

Capture is rpicam-vid MJPEG on stdout (OpenCV cannot open the CSI camera on Debian 13); a reader
thread keeps only the newest frame, so video never lags behind the detector. The annotated stream is
for local debugging; /raw.mjpg is the clean feed for the edge API, which adds app-toggleable boxes
from MQTT vision messages. The HTTP server binds to loopback by default.

Boxes are green with a track id; red "FLIPPED" / "ISOLATED" is the demo posture rule, calibrated on
printed figures and not a validated detector of sick birds.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

PAGE = b"""<!doctype html><html><head><meta charset="utf-8"><title>Chick-Eye live</title>
<style>body{margin:0;background:#111;color:#ddd;font:14px system-ui;display:flex;flex-direction:column;
align-items:center}img{max-width:100vw;max-height:94vh}p{margin:6px}</style></head>
<body><p>Chick-Eye &middot; Pi Camera live &middot; green = tracked chicken, red = flipped or isolated</p>
<img src="/stream.mjpg"></body></html>"""


class Camera:
    """rpicam-vid MJPEG reader that keeps only the latest JPEG."""

    def __init__(self, width: int, height: int, fps: int, rotate: int):
        cmd = ["rpicam-vid", "-n", "-t", "0", "--codec", "mjpeg", "--width", str(width), "--height", str(height),
               "--framerate", str(fps), "--rotation", str(rotate), "-o", "-"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        self.latest: bytes | None = None
        self.seq = 0
        self.cond = threading.Condition()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        buf = b""
        while True:
            chunk = self.proc.stdout.read(65536)
            if not chunk:
                return
            buf += chunk
            while True:
                s = buf.find(b"\xff\xd8")
                e = buf.find(b"\xff\xd9", s + 2) if s >= 0 else -1
                if s < 0 or e < 0:
                    if s > 0:
                        buf = buf[s:]
                    break
                with self.cond:
                    self.latest = buf[s:e + 2]
                    self.seq += 1
                    self.cond.notify_all()
                buf = buf[e + 2:]

    def wait(self, seen: int, timeout: float = 5.0) -> tuple[int, bytes | None]:
        with self.cond:
            self.cond.wait_for(lambda: self.seq != seen, timeout)
            return self.seq, self.latest


class CvCamera:
    """The same interface over OpenCV (USB camera index, video file or URL): rehearsal on a laptop."""

    def __init__(self, source: str, fps: int):
        import cv2

        self.cap = cv2.VideoCapture(int(source) if source.isdigit() else source)
        if not self.cap.isOpened():
            raise SystemExit(f"cannot open --source {source}")
        self.is_file = Path(source).is_file()
        self.period = 1.0 / max(1, fps)
        self.seq, self.latest, self.cond = 0, None, threading.Condition()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        import cv2

        while True:
            ok, frame = self.cap.read()
            if not ok:
                if self.is_file:                       # loop a rehearsal video
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                time.sleep(0.1)
                continue
            ok, enc = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if ok:
                with self.cond:
                    self.latest, self.seq = enc.tobytes(), self.seq + 1
                    self.cond.notify_all()
            if self.is_file:
                time.sleep(self.period)

    def wait(self, seen: int, timeout: float = 5.0) -> tuple[int, bytes | None]:
        with self.cond:
            self.cond.wait_for(lambda: self.seq != seen, timeout)
            return self.seq, self.latest


class Hub:
    """Latest annotated JPEG, handed to every browser client."""

    def __init__(self):
        self.jpeg: bytes | None = None
        self.seq = 0
        self.cond = threading.Condition()

    def put(self, jpeg: bytes) -> None:
        with self.cond:
            self.jpeg, self.seq = jpeg, self.seq + 1
            self.cond.notify_all()

    def get(self, seen: int) -> tuple[int, bytes | None]:
        with self.cond:
            self.cond.wait_for(lambda: self.seq != seen, 5.0)
            return self.seq, self.jpeg


def serve(hub: Hub, raw_hub: Hub, port: int, bind: str) -> None:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def stream(self, stream_hub: Hub):
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=f")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            seen = -1
            try:
                while True:
                    seen, j = stream_hub.get(seen)
                    if j is None:
                        continue
                    self.wfile.write(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                     + str(len(j)).encode() + b"\r\n\r\n" + j + b"\r\n")
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(PAGE)
            elif self.path.startswith("/frame.jpg"):
                _, j = hub.get(-1)
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.end_headers()
                self.wfile.write(j or b"")
            elif self.path.startswith("/raw.mjpg"):
                self.stream(raw_hub)
            elif self.path.startswith("/stream.mjpg"):
                self.stream(hub)
            else:
                self.send_error(404)

    ThreadingHTTPServer((bind, port), H).serve_forever()


def vision_message_for_detections(detections: list[dict], width: int, height: int,
                                  model_name: str, zone: int, quality: dict,
                                  health_alerts: list[dict] | None = None,
                                  hot_ids: set | None = None) -> dict:
    """hot_ids: tracks flagged right now (flipped, isolated): the app draws their box red."""
    from vision_publisher import vision_message

    return vision_message(
        zone=zone,
        model=model_name,
        frame_width=width,
        frame_height=height,
        detections=[
            {"box": d["box"], "track_id": d["track_id"], "confidence": d["conf"],
             **({"hot": True} if hot_ids and d["track_id"] in hot_ids else {})}
            for d in detections
        ],
        quality=quality,
        activity=None,
        health_alerts=[
            {"track_id": a.get("track_id"), "bird_box": [round(float(v), 1) for v in a["bird_box"]],
             "type": a["type"], "confidence": round(float(a["confidence"]), 3),
             "clip_url": None, "snapshot_url": None}
            for a in (health_alerts or [])
        ],
    )


def _load_failover():
    """edge/spg/runtime/failover.py: next to this script on the Pi (deploy_to_pi.sh copies it), or from the
    repository / the Pi's ~/spg tree."""
    import importlib

    here = Path(__file__).resolve().parent
    for d in (here, here.parents[1] / "edge" / "spg" / "runtime", Path.home() / "spg" / "edge" / "spg" / "runtime"):
        if (d / "failover.py").is_file():
            if str(d) not in sys.path:
                sys.path.insert(0, str(d))
            return importlib.import_module("failover")
    raise SystemExit("failover.py not found: copy edge/spg/runtime/failover.py next to this script")


POSES = ("standing", "side", "back")
DEFAULT_POSE_MODEL = Path(__file__).resolve().parent.parent / "model" / "pose_cls.onnx"


def save_crops(root: Path, frame, dets: list[dict]) -> int:
    """Save each cleanly separated chicken (confidence 0.9: its own blob, not cut out of a group) under
    root/<pose>/, the pose being the word in root/POSE. Returns how many were saved."""
    import cv2

    from pose_classifier import crop_box     # the same crop the classifier sees live

    try:
        pose = (root / "POSE").read_text().strip()
    except OSError:
        return 0
    if pose not in POSES:
        return 0
    out = root / pose
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%H%M%S")
    n = 0
    for d in dets:
        if d.get("conf", 0) < 0.85:
            continue
        crop = crop_box(frame, d["box"])
        if crop.size:
            cv2.imwrite(str(out / f"{stamp}_t{d.get('track_id')}.jpg"), crop, [cv2.IMWRITE_JPEG_QUALITY, 92])
            n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("weights", help="YOLO weights, or 'figures' for the printed-chicken colour detector")
    ap.add_argument("--source", default="csi", help="csi (rpicam-vid), or a camera index / video file / URL for OpenCV")
    ap.add_argument("--demo", action="store_true",
                    help="jury demo: report every 2 s, isolated / flipped rule on, alerts once a minute per figure")
    ap.add_argument("--figure-calib", default=str(Path(__file__).resolve().parent.parent / "figures_calib.json"),
                    help="where the figures detector keeps one figure's learned size and colour")
    ap.add_argument("--figure-thresh", type=float, default=None,
                    help="fixed Lab distance threshold for the figures detector (default: automatic)")
    ap.add_argument("--background", default=None, help="photo of the empty pen, same framing (figures detector)")
    ap.add_argument("--isolation-ratio", type=float, default=None,
                    help="flag a figure this many times further from the others than they are from each other")
    ap.add_argument("--expected", type=int, default=3, help="chickens in view")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--conf", type=float, default=0.2)
    ap.add_argument("--roi", default="0,0,1,1", help="x0,y0,x1,y1 as frame fractions; boxes centred outside are ignored")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=960)
    ap.add_argument("--fps", type=int, default=8)
    ap.add_argument("--rotate", type=int, default=0, choices=[0, 180])
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--bind", default="127.0.0.1", help="HTTP bind address; keep loopback for app integration")
    ap.add_argument("--mqtt-host", default=None, help="MQTT broker; enables contract-v1 publishing")
    ap.add_argument("--mqtt-port", type=int, default=1883)
    ap.add_argument("--mqtt-user", default="vision")
    ap.add_argument("--mqtt-password", default=os.environ.get("SPG_VISION_PASSWORD"))
    ap.add_argument("--mqtt-backup-host", default=None,
                    help="backup server's broker: the camera reports there while the Pi's edge is down "
                         "(edge/spg/runtime/failover.py)")
    ap.add_argument("--mqtt-backup-port", type=int, default=None, help="default: --mqtt-port")
    ap.add_argument("--failover-silent-s", type=float, default=30.0,
                    help="no edge heartbeat this long -> backup (the edge's last will switches at once)")
    ap.add_argument("--lens-after", type=float, default=8.0,
                    help="seconds a covered / dusty / frozen view must last before 'camera blocked' (0 = off)")
    ap.add_argument("--farm-id", default="zaghouan-01")
    ap.add_argument("--zone", type=int, default=1)
    ap.add_argument("--interval", type=float, default=10.0, help="seconds between MQTT reports")
    ap.add_argument("--sustain", type=float, default=3.0, help="seconds an odd shape must last before red")
    ap.add_argument("--shape-ratio", type=float, default=1.45)
    ap.add_argument("--area-ratio", type=float, default=1.6)
    ap.add_argument("--tilt-deg", type=float, default=30.0,
                    help="figures: a figure whose long axis leans this far from the image vertical is down "
                         "(valid for a camera looking at the pen at an angle; 0 turns it off for a camera straight overhead)")
    ap.add_argument("--min-hits", type=int, default=6, help="frames a track must have been seen before 'lost' can flag it")
    ap.add_argument("--log-every", type=float, default=2.0)
    ap.add_argument("--save-crops", default=None,
                    help="pose-photo collection: every --crop-every s, save each cleanly separated chicken to "
                         "DIR/<pose>/, where <pose> is the word in DIR/POSE (standing, side, back; anything "
                         "else or no file = paused). Nothing is saved while a hand is in view")
    ap.add_argument("--crop-every", type=float, default=1.0)
    ap.add_argument("--pose-model", default=str(DEFAULT_POSE_MODEL),
                    help="figures detector: normal/flipped classifier (ONNX, with its .json beside it). When the "
                         "file exists, a chicken is red only when the classifier sees it on its back; "
                         "'none' keeps the shape rules")
    ap.add_argument("--flip-threshold", type=float, default=0.7, help="smoothed probability that flags 'flipped'")
    ap.add_argument("--flip-hold", type=float, default=2.0,
                    help="seconds a chicken must stay on its back before its box turns red (pose classifier)")
    ap.add_argument("--pose-period", type=float, default=0.5, help="seconds between two pose classifications")
    ap.add_argument("--pose-smooth", type=float, default=0.5,
                    help="weight of the previous flip probability (0 = no smoothing, faster and noisier)")
    # huddle check shown on the picture: the edge's own index and thresholds (config/demo.yaml)
    ap.add_argument("--huddle-nn-frac", type=float, default=0.12, help="agent.vision.comfort_nn_frac")
    ap.add_argument("--huddle-on", type=float, default=0.48, help="agent.l3.huddling_on")
    ap.add_argument("--huddle-sustain", type=float, default=10.0, help="agent.l3.huddling_sustain_s")
    a = ap.parse_args()
    if a.demo:
        if a.interval == 10.0:
            a.interval = 2.0
        if a.isolation_ratio is None:
            # 2x the usual spacing (and >= 2.5 figure sizes): a figure moved two hand-widths out of a
            # spread flock counts as away (measured 240 px vs 97 px spacing on the Pi)
            a.isolation_ratio = 2.0 if a.weights == "figures" else 3.0

    import cv2
    import numpy as np
    from vision_publisher import image_quality

    from huddle_watch import HuddleWatch
    from posture_watch import PostureWatch

    if a.zone < 1:
        raise SystemExit("--zone must be at least 1")
    if not math.isfinite(a.interval) or a.interval <= 0:
        raise SystemExit("--interval must be finite and greater than zero")
    mqtt_client = None
    topic = f"farm/{a.farm_id}/zone/{a.zone}/vision"
    if a.mqtt_host:
        if not a.mqtt_password:
            raise SystemExit("set --mqtt-password or SPG_VISION_PASSWORD when --mqtt-host is used")
        try:
            from paho.mqtt import client as mqtt  # noqa: F401
        except ImportError as exc:
            raise SystemExit("paho-mqtt is required for MQTT publishing: pip install paho-mqtt") from exc
        failover = _load_failover()
        # Both brokers are followed: the Pi's while its edge lives, the backup server's when it stops.
        mqtt_client = failover.FailoverBus(
            "spg-pi-live-watch", a.mqtt_host, a.mqtt_backup_host, watch_topic=f"farm/{a.farm_id}/edge/heartbeat",
            port=a.mqtt_port, backup_port=a.mqtt_backup_port, username=a.mqtt_user, password=a.mqtt_password,
            policy=failover.FailoverPolicy(silent_after_s=a.failover_silent_s),
            log=lambda s: print(f"{time.strftime('%H:%M:%S')} {s}", flush=True))

    rx0, ry0, rx1, ry1 = (float(v) for v in a.roi.split(","))
    figures = a.weights == "figures"
    if figures:
        from figure_detector import CentroidTracker, FigureDetector

        bg = cv2.imread(a.background) if a.background else None
        detector = FigureDetector(expected=a.expected, roi=(rx0, ry0, rx1, ry1), thresh=a.figure_thresh,
                                  background=bg, calib_path=a.figure_calib)
        tracker = CentroidTracker()
        model, model_name = None, "printed-figures-colour-v1"
        print(f"figures detector; learned figure size {detector.ref_area or 'not yet (start with the figures apart)'}",
              flush=True)
    else:
        from ultralytics import YOLO

        model = YOLO(a.weights, task="detect")
        model_name = Path(a.weights).stem
    pose = None
    if figures and a.pose_model != "none" and Path(a.pose_model).is_file():
        from pose_classifier import PoseClassifier

        pose = PoseClassifier(a.pose_model, period_s=a.pose_period, smooth=a.pose_smooth)
        print(f"pose classifier {a.pose_model}: red = on its back (p >= {a.flip_threshold}, every {a.pose_period} s, "
              f"held {a.flip_hold} s)", flush=True)
    elif figures:
        print("no pose classifier: shape rules", flush=True)
    # alerts leave once a minute per figure at most; the drawing follows `watch.flagged` live
    watch = PostureWatch(expected_birds=a.expected, sustain_s=a.sustain, shape_ratio=a.shape_ratio,
                         area_ratio=a.area_ratio, lost_sustain_s=a.sustain + 2, cooldown_s=60.0,
                         isolation_ratio=a.isolation_ratio, tilt_deg=(a.tilt_deg or None) if figures else None,
                         shape_needs_isolation=figures and a.demo,
                         isolation_alone_ratio=3.0 if figures and a.demo else None,
                         flip_compact=(1.45, 1.35) if figures else None,
                         flip_p_threshold=a.flip_threshold if pose else None, flip_sustain_s=a.flip_hold)
    huddle = HuddleWatch(expected=a.expected, comfort_nn_frac=a.huddle_nn_frac, on=a.huddle_on,
                         sustain_s=a.huddle_sustain)
    cam = Camera(a.width, a.height, a.fps, a.rotate) if a.source == "csi" else CvCamera(a.source, a.fps)
    hub = Hub()
    raw_hub = Hub()
    threading.Thread(target=serve, args=(hub, raw_hub, a.port, a.bind), daemon=True).start()
    print(f"serving http://{a.bind}:{a.port}/  raw feed /raw.mjpg  expected {a.expected}  roi {a.roi}",
          flush=True)

    lost_red: dict[int, list[float]] = {}   # track id -> box, held while the track stays missing
    hits: dict[int, int] = {}               # track id -> frames detected
    announced: set[str] = set()             # red keys already printed
    seen, t_log, fps_ema, last = -1, 0.0, 0.0, time.monotonic()
    next_publish = next_crop = 0.0
    # On the demo pen, a figure vanishes whenever a hand covers it or the camera is nudged: 52 "lost"
    # pushes in one evening of rehearsal (2026-12-03). The story needs flipped / isolated only, so
    # "lost" stays a local red box and log line and is not sent to the edge (hence not to the phone).
    quiet_lost = figures and a.demo
    previous_gray = None
    pending_alerts: dict[str, dict] = {}    # raised since the last MQTT report, by figure
    from lens_watch import REASONS, LensWatch

    lens = LensWatch(after_s=a.lens_after) if a.lens_after > 0 else None
    lens_state = None
    published_hot: set = set()
    while True:
        seen, jpg = cam.wait(seen)
        if jpg is None:
            continue
        raw_hub.put(jpg)
        frame = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            continue
        fh, fw = frame.shape[:2]
        now = time.monotonic()
        dets = []
        occluded = False
        if figures:
            for d in tracker.update(detector.detect(frame)):
                d["conf"] = d.pop("confidence")
                dets.append(d)
            occluded = detector.occluded
        else:
            r = model.track(frame, imgsz=a.imgsz, conf=a.conf, persist=True, tracker="bytetrack.yaml",
                            verbose=False)[0]
        if not figures and r.boxes is not None and len(r.boxes):
            ids = r.boxes.id.tolist() if r.boxes.id is not None else [None] * len(r.boxes)
            for (x1, y1, x2, y2), c, tid in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), ids):
                cx, cy = (x1 + x2) / 2 / fw, (y1 + y2) / 2 / fh
                if not (rx0 <= cx <= rx1 and ry0 <= cy <= ry1):
                    continue
                dets.append({"box": [x1, y1, x2 - x1, y2 - y1], "conf": c,
                             "track_id": int(tid) if tid is not None else None})

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        lens_changed = False
        if lens is not None:
            st = lens.update(gray, now)
            if st != lens_state:
                print(f"{time.strftime('%H:%M:%S')} LENS {REASONS.get(st, 'view ok again')}", flush=True)
                lens_state, lens_changed = st, True
        # an alert does not wait for the next report: it leaves with the next frame (~0.2 s)
        # a box turning red or back to green is reported at once too: the edge clears the LCD with it
        hot = {int(k[1:]) for k in watch.flagged if k.startswith("t") and k[1:].isdigit()}
        if mqtt_client is not None and (now >= next_publish or pending_alerts or lens_changed
                                        or hot != published_hot):
            published_hot = hot
            quality = (lens.quality() if lens is not None else None) or image_quality(previous_gray, gray)
            previous_gray = gray
            message = vision_message_for_detections(dets, fw, fh, model_name, a.zone, quality,
                                                    health_alerts=list(pending_alerts.values()),
                                                    hot_ids=hot)
            mqtt_client.publish(topic, message, qos=0)
            for al in pending_alerts.values():
                print(f"{time.strftime('%H:%M:%S')} SENT {al['type']} #{al['track_id']} to the edge", flush=True)
            pending_alerts.clear()
            next_publish = now + a.interval

        if a.save_crops and figures and not occluded and now >= next_crop:
            next_crop = now + a.crop_every
            save_crops(Path(a.save_crops), frame, dets)

        for d in dets:
            if d["track_id"] is not None:
                hits[d["track_id"]] = hits.get(d["track_id"], 0) + 1
        if pose is not None and not occluded:
            pose.update(frame, dets, now)
        # while a hand is in the picture nothing is judged: the timers start when it leaves
        seeing = not occluded and not lens_state        # a covered or dusty lens judges nothing
        alerts = watch.update(dets, frame, now, image_ok=seeing)
        huddle.update(dets, fw, fh, now, image_ok=seeing)
        for al in alerts:
            if al["_signal"] == "lost" and quiet_lost:
                continue      # demo with printed figures: a hand or a nudge hides one, not a bird going down
            if al["_signal"] != "lost" or (al["track_id"] is not None and hits.get(al["track_id"], 0) >= a.min_hits):
                pending_alerts[f"{al['type']}{al['track_id']}"] = al
        for al in alerts:
            tid = al["track_id"]
            # a track seen only a few frames is a flicker, not a chicken that went down
            # (not in the figures demo: when a hand moves the figures their ids change, and every old id
            # was drawn as a red "FLIPPED" box although the pose classifier saw nothing)
            if al["_signal"] == "lost" and not quiet_lost and tid is not None and hits.get(tid, 0) >= a.min_hits:
                lost_red[tid] = al["bird_box"]
        visible = {d["track_id"] for d in dets}
        for tid in list(lost_red):
            if tid in visible or not watch.occupied(frame, lost_red[tid]):
                del lost_red[tid]
        odd_red = set(watch.flagged)
        red_keys = odd_red | {f"t{t}" for t in lost_red}
        for k in red_keys - announced:
            sig = "lost" if k in {f"t{t}" for t in lost_red} else watch.flagged[k]["_signal"]
            kind = "fallen" if k not in watch.flagged else watch.flagged[k]["type"]
            print(f"{time.strftime('%H:%M:%S')} ALERT {kind} {k} via {sig}", flush=True)
        for k in announced - red_keys:
            print(f"{time.strftime('%H:%M:%S')} cleared {k}", flush=True)
        announced = red_keys

        log_line = None
        if now - t_log >= a.log_every:   # silhouettes on the clean frame, before drawing
            t_log = now
            parts = []
            for d in dets:
                s = d.get("_shape") or watch.silhouette(frame, d["box"]) or (max(d["box"][2:]), min(d["box"][2:]), d["box"][2] * d["box"][3])
                flip = f" flip {d['_flip_p']:.2f}" if "_flip_p" in d else ""
                parts.append(f"#{d['track_id']}:short {s[1]:.0f} area {s[2]:.0f} conf {d['conf']:.2f}{flip}")
            log_line = " | ".join(parts)

        # draw
        cv2.rectangle(frame, (int(rx0 * fw), int(ry0 * fh)), (int(rx1 * fw) - 1, int(ry1 * fh) - 1), (90, 90, 90), 1)
        flock = [d for d in dets if watch._key(d) not in watch.flagged]   # a flagged chicken is apart, in red
        if huddle.huddled and len(flock) >= 3:        # the flock the edge sees huddling, outlined
            pts = np.array([(d["box"][0] + d["box"][2] / 2, d["box"][1] + d["box"][3] / 2) for d in flock], np.float32)
            hull = cv2.convexHull(pts)
            cxy = pts.mean(axis=0)
            pad = 0.6 * float(np.median([max(d["box"][2:]) for d in flock]))
            grown = np.array([p + pad * (p - cxy) / max(1.0, float(np.linalg.norm(p - cxy))) for p in hull[:, 0]],
                             np.int32)
            cv2.polylines(frame, [grown], True, (255, 160, 0), 4)
            top = grown[grown[:, 1].argmin()]
            cv2.putText(frame, f"HUDDLING {huddle.index:.2f}", (int(top[0]) - 90, max(70, int(top[1]) - 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 160, 0), 3)
        n_red = 0
        for d in dets:
            x, y, w, h = (int(v) for v in d["box"])
            red = watch._key(d) in odd_red
            n_red += red
            col, th = ((0, 0, 255), 5) if red else ((60, 200, 60), 2)
            kind = watch.flagged[watch._key(d)]["type"] if red else ""
            label = (f"{'ISOLATED' if kind == 'isolated' else 'FLIPPED'} #{d['track_id']}" if red
                     else f"#{d['track_id']} {d['conf']:.2f}")
            cv2.rectangle(frame, (x, y), (x + w, y + h), col, th)
            cv2.putText(frame, label, (x, max(20, y - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, col, 2)
        for tid, (x, y, w, h) in lost_red.items():
            n_red += 1
            cv2.rectangle(frame, (int(x), int(y)), (int(x + w), int(y + h)), (0, 0, 255), 5)
            cv2.putText(frame, f"FLIPPED #{tid}", (int(x), max(20, int(y) - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                        (0, 0, 255), 2)
        dt = now - last
        last = now
        fps_ema = 0.8 * fps_ema + 0.2 * (1 / dt) if dt > 0 else fps_ema
        hud = f"chickens {len(dets)}/{a.expected}   alert {n_red}   {fps_ema:.1f} fps" + ("   HAND" if occluded else "")             + (f"   {huddle.label(now)}" if huddle.label(now) else "")
        if mqtt_client is not None and mqtt_client.active == "backup":
            hud += "   BACKUP SERVER"
        cv2.rectangle(frame, (0, 0), (fw, 44), (0, 0, 0), -1)
        cv2.putText(frame, hud, (12, 31), cv2.FONT_HERSHEY_SIMPLEX, 0.95,
                    (0, 0, 255) if n_red else (255, 255, 255), 2)
        if lens_state:
            cv2.rectangle(frame, (0, fh // 2 - 40), (fw, fh // 2 + 40), (0, 0, 160), -1)
            cv2.putText(frame, f"NO VISION: {REASONS[lens_state]}", (20, fh // 2 + 14), cv2.FONT_HERSHEY_SIMPLEX,
                        1.2, (255, 255, 255), 3)
        ok, enc = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            hub.put(enc.tobytes())

        if log_line is not None:
            print(f"{time.strftime('%H:%M:%S')} n={len(dets)} fps={fps_ema:.1f} red={n_red} huddle={huddle.index} {'HUDDLED' if huddle.huddled else 'spread'} | {log_line}", flush=True)


if __name__ == "__main__":
    main()
