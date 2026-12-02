"""Live watch on the Pi Camera: detect + track the printed chickens, flag a flipped one in red,
and serve the annotated video to a browser on the PC.

    python pi_live_watch.py MODEL --expected 3 --roi 0.3,0.55,1,1
    then open http://<pi>:8090/ on the PC

Capture is rpicam-vid MJPEG on stdout (OpenCV cannot open the CSI camera on Debian 13); a reader
thread keeps only the newest frame, so the video never lags behind the detector. Boxes: green with
the track id for a chicken, red "FLIPPED" when posture_watch.py says it is knocked over (odd
silhouette against the other prints for --sustain s, or vanished where it stood with the spot still
occupied). The red box stays until that chicken looks normal again. This is the demo rule calibrated
on printed figures, not a validated detector of sick birds.
"""
from __future__ import annotations

import argparse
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
<body><p>Chick-Eye &middot; Pi Camera live &middot; green = tracked chicken, red = flipped</p>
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


def serve(hub: Hub, port: int) -> None:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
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
            elif self.path.startswith("/stream.mjpg"):
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=f")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                seen = -1
                try:
                    while True:
                        seen, j = hub.get(seen)
                        if j is None:
                            continue
                        self.wfile.write(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                         + str(len(j)).encode() + b"\r\n\r\n" + j + b"\r\n")
                except (BrokenPipeError, ConnectionResetError):
                    pass
            else:
                self.send_error(404)

    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("weights")
    ap.add_argument("--expected", type=int, default=3, help="chickens in view")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--conf", type=float, default=0.2)
    ap.add_argument("--roi", default="0,0,1,1", help="x0,y0,x1,y1 as frame fractions; boxes centred outside are ignored")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=960)
    ap.add_argument("--fps", type=int, default=8)
    ap.add_argument("--rotate", type=int, default=0, choices=[0, 180])
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--sustain", type=float, default=3.0, help="seconds an odd shape must last before red")
    ap.add_argument("--shape-ratio", type=float, default=1.45)
    ap.add_argument("--area-ratio", type=float, default=1.6)
    ap.add_argument("--min-hits", type=int, default=6, help="frames a track must have been seen before 'lost' can flag it")
    ap.add_argument("--log-every", type=float, default=2.0)
    a = ap.parse_args()

    import cv2
    import numpy as np
    from ultralytics import YOLO

    from posture_watch import PostureWatch

    rx0, ry0, rx1, ry1 = (float(v) for v in a.roi.split(","))
    model = YOLO(a.weights, task="detect")
    watch = PostureWatch(expected_birds=a.expected, sustain_s=a.sustain, shape_ratio=a.shape_ratio,
                         area_ratio=a.area_ratio, lost_sustain_s=a.sustain + 2, cooldown_s=0.0)
    cam = Camera(a.width, a.height, a.fps, a.rotate)
    hub = Hub()
    threading.Thread(target=serve, args=(hub, a.port), daemon=True).start()
    print(f"serving http://0.0.0.0:{a.port}/  expected {a.expected}  roi {a.roi}", flush=True)

    lost_red: dict[int, list[float]] = {}   # track id -> box, held while the track stays missing
    hits: dict[int, int] = {}               # track id -> frames detected
    announced: set[str] = set()             # red keys already printed
    seen, t_log, fps_ema, last = -1, 0.0, 0.0, time.monotonic()
    while True:
        seen, jpg = cam.wait(seen)
        if jpg is None:
            continue
        frame = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            continue
        fh, fw = frame.shape[:2]
        now = time.monotonic()
        r = model.track(frame, imgsz=a.imgsz, conf=a.conf, persist=True, tracker="bytetrack.yaml", verbose=False)[0]
        dets = []
        if r.boxes is not None and len(r.boxes):
            ids = r.boxes.id.tolist() if r.boxes.id is not None else [None] * len(r.boxes)
            for (x1, y1, x2, y2), c, tid in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), ids):
                cx, cy = (x1 + x2) / 2 / fw, (y1 + y2) / 2 / fh
                if not (rx0 <= cx <= rx1 and ry0 <= cy <= ry1):
                    continue
                dets.append({"box": [x1, y1, x2 - x1, y2 - y1], "conf": c,
                             "track_id": int(tid) if tid is not None else None})

        for d in dets:
            if d["track_id"] is not None:
                hits[d["track_id"]] = hits.get(d["track_id"], 0) + 1
        alerts = watch.update(dets, frame, now)
        for al in alerts:
            tid = al["track_id"]
            # a track seen only a few frames is a flicker, not a chicken that went down
            if al["_signal"] == "lost" and tid is not None and hits.get(tid, 0) >= a.min_hits:
                lost_red[tid] = al["bird_box"]
        visible = {d["track_id"] for d in dets}
        for tid in list(lost_red):
            if tid in visible or not watch.occupied(frame, lost_red[tid]):
                del lost_red[tid]
        odd_red = {k for k, since in watch._odd_since.items() if now - since >= a.sustain}
        red_keys = odd_red | {f"t{t}" for t in lost_red}
        for k in red_keys - announced:
            sig = "lost" if k in {f"t{t}" for t in lost_red} else "shape"
            print(f"{time.strftime('%H:%M:%S')} ALERT flipped {k} via {sig}", flush=True)
        for k in announced - red_keys:
            print(f"{time.strftime('%H:%M:%S')} cleared {k}", flush=True)
        announced = red_keys

        log_line = None
        if now - t_log >= a.log_every:   # silhouettes on the clean frame, before drawing
            t_log = now
            parts = []
            for d in dets:
                s = watch.silhouette(frame, d["box"]) or (max(d["box"][2:]), min(d["box"][2:]), d["box"][2] * d["box"][3])
                parts.append(f"#{d['track_id']}:short {s[1]:.0f} area {s[2]:.0f} conf {d['conf']:.2f}")
            log_line = " | ".join(parts)

        # draw
        cv2.rectangle(frame, (int(rx0 * fw), int(ry0 * fh)), (int(rx1 * fw) - 1, int(ry1 * fh) - 1), (90, 90, 90), 1)
        n_red = 0
        for d in dets:
            x, y, w, h = (int(v) for v in d["box"])
            red = watch._key(d) in odd_red
            n_red += red
            col, th = ((0, 0, 255), 5) if red else ((60, 200, 60), 2)
            label = (f"FLIPPED #{d['track_id']}" if red else f"#{d['track_id']} {d['conf']:.2f}")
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
        hud = f"chickens {len(dets)}/{a.expected}   flipped {n_red}   {fps_ema:.1f} fps"
        cv2.rectangle(frame, (0, 0), (fw, 44), (0, 0, 0), -1)
        cv2.putText(frame, hud, (12, 31), cv2.FONT_HERSHEY_SIMPLEX, 0.95,
                    (0, 0, 255) if n_red else (255, 255, 255), 2)
        ok, enc = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            hub.put(enc.tobytes())

        if log_line is not None:
            print(f"{time.strftime('%H:%M:%S')} n={len(dets)} fps={fps_ema:.1f} red={n_red} | {log_line}", flush=True)


if __name__ == "__main__":
    main()
