"""Publish live YOLO detections as the SPG vision contract v1."""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def image_quality(previous_gray, frame_gray, mean_threshold: float = 15.0) -> dict:
    import cv2

    mean_brightness = float(frame_gray.mean())
    if mean_brightness < mean_threshold:
        return {"ok": False, "reason": "dark"}

    if previous_gray is not None:
        diff = cv2.absdiff(previous_gray, frame_gray)
        if float(diff.mean()) > mean_threshold * 2:
            return {"ok": False, "reason": "lighting_event"}
    return {"ok": True, "reason": None}


def vision_message(
    *,
    zone: int,
    model: str,
    frame_width: int,
    frame_height: int,
    detections: list[dict],
    quality: dict,
    activity: float | None,
    timestamp: str | None = None,
    health_alerts: list[dict] | None = None,
) -> dict:
    if not isinstance(quality, dict) or "ok" not in quality:
        raise ValueError("image_quality must include 'ok'")
    tracked_ids = {
        detection["track_id"]
        for detection in detections
        if detection.get("track_id") is not None
    }
    return {
        "contract": "v1",
        "ts": timestamp or utc_now(),
        "zone": zone,
        "model": model,
        "bird_count": len(detections),
        "tracked": len(tracked_ids),
        "immobile": None,
        "image_quality": quality,
        "activity": activity,
        "regions": None,
        "frame_wh": [frame_width, frame_height],
        "detections": detections,
        "panting_fraction": None,
        "health_alerts": health_alerts or [],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", help="YOLO .pt or exported model")
    parser.add_argument("source", help="RTSP URL, camera index, or video file")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--user", default="vision")
    parser.add_argument("--password")
    parser.add_argument("--farm-id", default="zaghouan-01")
    parser.add_argument("--zone", type=int, default=1)
    parser.add_argument("--interval", type=float, default=10.0, help="Seconds between MQTT reports")
    parser.add_argument("--track-fps", type=float, default=5.0,
                        help="Target tracker updates per second with --track (hardware permitting)")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.35)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--track", action="store_true")
    parser.add_argument(
        "--enable-twin",
        action="store_true",
        default=True,
        help="Enable individual behavioral digital twin and anomaly tracking",
    )
    parser.add_argument(
        "--clip-dir",
        default="clips",
        help="Directory to save 5-second incident evidence clips",
    )
    parser.add_argument(
        "--anomaly-thresh",
        type=float,
        default=0.70,
        help="Composite anomaly score threshold (0-1) for raising health alerts",
    )
    parser.add_argument("--no-twin", dest="enable_twin", action="store_false",
                        help="turn the behavioural digital twin off")
    parser.add_argument("--fallen-watch", action="store_true",
                        help="flag a bird that is knocked over or vanished where it stood (posture_watch.py)")
    parser.add_argument("--expected-birds", type=int, default=5, help="flock size for --fallen-watch")
    parser.add_argument("--demo", action="store_true",
                        help="jury demo: --track --fallen-watch --no-twin, report every 2 s")
    parser.add_argument(
        "--alert-cooldown",
        type=float,
        default=3600.0,
        help="Cooldown in seconds between alerts for the same bird track (default: 1 hour)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.demo:
        args.track, args.fallen_watch, args.enable_twin = True, True, False
        if args.interval == 10.0:
            args.interval = 2.0
    if args.zone < 1:
        raise SystemExit("--zone must be at least 1")
    if not math.isfinite(args.interval) or args.interval <= 0:
        raise SystemExit("--interval must be greater than zero")
    if not math.isfinite(args.track_fps) or args.track_fps <= 0:
        raise SystemExit("--track-fps must be finite and greater than zero")
    if not 0 < args.conf < 1:
        raise SystemExit("--conf must be between zero and one")

    try:
        import cv2
        import numpy as np
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(
            "Install cv-feasibility/requirements.txt and paho-mqtt before running."
        ) from exc

    try:
        from paho.mqtt import client as mqtt
    except ImportError as exc:
        raise SystemExit("paho-mqtt is required: pip install paho-mqtt") from exc

    # Import digital twin and ring buffer
    try:
        from behavioral_digital_twin import BehavioralDigitalTwin
        from incident_ring_buffer import IncidentRingBuffer
        from posture_watch import PostureWatch
    except ImportError:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from behavioral_digital_twin import BehavioralDigitalTwin
        from incident_ring_buffer import IncidentRingBuffer
        from posture_watch import PostureWatch

    twin = (
        BehavioralDigitalTwin(
            alert_score_threshold=args.anomaly_thresh,
            alert_cooldown_s=args.alert_cooldown,
        )
        if args.track and args.enable_twin
        else None
    )
    fallen = PostureWatch(expected_birds=args.expected_birds) if args.fallen_watch else None
    ring_buffer = (
        IncidentRingBuffer(buffer_seconds=5.0)
        if twin is not None or fallen is not None
        else None
    )

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="spg-vision-publisher")
    if args.user:
        client.username_pw_set(args.user, args.password)
    client.connect(args.host, args.port, keepalive=30)
    client.loop_start()

    source: str | int = int(args.source) if args.source.isdigit() else args.source
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        client.loop_stop()
        raise SystemExit(f"Could not open vision source: {args.source}")

    model = YOLO(args.weights, task="detect")
    model_name = Path(args.weights).stem
    topic = f"farm/{args.farm_id}/zone/{args.zone}/vision"
    previous_gray = None
    previous_flow_gray = None
    next_publish = time.monotonic()
    next_track = next_publish
    # A file capture decodes as fast as possible. Pace it by source time so
    # the tracking interval corresponds to movement in the recorded scene.
    file_fps = cap.get(cv2.CAP_PROP_FPS) if isinstance(source, str) and Path(source).is_file() else 0
    playback_start = next_publish
    frame_index = 0

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            if file_fps > 0 and math.isfinite(file_fps):
                due = playback_start + frame_index / file_fps
                frame_index += 1
                delay = due - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                elif delay < -1 / file_fps:
                    continue
            now = time.monotonic()
            if ring_buffer is not None:
                ring_buffer.push(frame, timestamp=now)

            report_due = now >= next_publish
            if not report_due and (not args.track or now < next_track):
                continue
            next_track = now + 1 / args.track_fps

            result = model.track(
                frame,
                persist=args.track,
                tracker="bytetrack.yaml",
                imgsz=args.imgsz,
                conf=args.conf,
                max_det=1500,
                device=args.device,
                verbose=False,
            )[0]
            boxes = result.boxes
            ids = boxes.id.int().tolist() if boxes is not None and boxes.id is not None else []
            if not report_due:
                if twin is not None:
                    twin.observe_visible_ids(set(ids), now)
                continue

            next_publish = now + args.interval
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            quality = image_quality(previous_gray, gray)
            flow_gray = cv2.resize(gray, (480, 270))
            activity = None
            if previous_flow_gray is not None:
                flow = cv2.calcOpticalFlowFarneback(
                    previous_flow_gray, flow_gray, None, 0.5, 3, 15, 3, 5, 1.2, 0
                )
                activity = round(float(np.linalg.norm(flow, axis=2).mean()), 3)
            previous_flow_gray = flow_gray
            previous_gray = gray
            xyxy = boxes.xyxy.cpu().numpy() if boxes is not None and len(boxes) else np.empty((0, 4))
            confidences = boxes.conf.cpu().numpy() if boxes is not None and len(boxes) else []

            detections = []
            for index, (x1, y1, x2, y2) in enumerate(xyxy):
                detection = {
                    "box": [round(float(x1), 1), round(float(y1), 1),
                            round(float(x2 - x1), 1), round(float(y2 - y1), 1)],
                    "track_id": int(ids[index]) if index < len(ids) else None,
                    "confidence": round(float(confidences[index]), 3),
                }
                detections.append(detection)

            height, width = frame.shape[:2]

            health_alerts = []
            raw_alerts = []
            if twin is not None:
                raw_alerts += twin.update(
                    detections=detections,
                    frame_wh=[width, height],
                    zone_activity=activity,
                    now=now,
                )
            if fallen is not None:
                raw_alerts += fallen.update(detections, frame, now, image_ok=quality["ok"])
            if raw_alerts:
                for alert in raw_alerts:
                    clip_info = (
                        ring_buffer.export_incident(
                            track_id=alert["track_id"],
                            bird_box=alert["bird_box"],
                            alert_type=alert["type"],
                            score=alert.get("_score", 0.8),
                            out_dir=args.clip_dir,
                        )
                        if ring_buffer is not None
                        else {}
                    )
                    health_alerts.append({
                        "track_id": alert["track_id"],
                        "bird_box": alert["bird_box"],
                        "type": alert["type"],
                        "confidence": alert["confidence"],
                        "clip_url": clip_info.get("clip_url"),
                        "snapshot_url": clip_info.get("snapshot_url"),
                    })

            message = vision_message(
                zone=args.zone,
                model=model_name,
                frame_width=width,
                frame_height=height,
                detections=detections,
                quality=quality,
                activity=activity,
                health_alerts=health_alerts,
            )
            client.publish(topic, json.dumps(message), qos=0)
            print(json.dumps(message), flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()
