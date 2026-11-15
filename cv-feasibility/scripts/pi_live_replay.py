"""Replay held-out poultry footage at its recorded pace through Pi CPU inference.

The source is a video file, not a camera. Selected frames arrive on the video timeline;
late frames are dropped to model a live stream whose consumer cannot keep up.
"""

import argparse
import csv
import json
import math
import statistics
import subprocess
import time
from pathlib import Path


def cpu_temp_c():
    try:
        raw = Path("/sys/class/thermal/thermal_zone0/temp").read_text().strip()
    except OSError:
        return None
    try:
        return int(raw) / 1000
    except ValueError:
        return None


def throttled_flags():
    try:
        result = subprocess.run(
            ["vcgencmd", "get_throttled"],
            capture_output=True,
            text=True,
            check=False,
            timeout=3,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() or None


def pause_for_cooling(max_temp, resume_temp, stats):
    temp = cpu_temp_c()
    if temp is None or max_temp <= 0 or temp < max_temp:
        return

    print(f"Thermal guard: {temp:.1f} C; pausing inference until below {resume_temp:.1f} C")
    started = time.monotonic()
    while True:
        time.sleep(5)
        temp = cpu_temp_c()
        if temp is None or temp < resume_temp:
            break
    stats["thermal_pause_s"] += time.monotonic() - started


def percentile(values, percentile_value):
    ordered = sorted(values)
    if not ordered:
        return None
    index = min(len(ordered) - 1, math.ceil(percentile_value * len(ordered)) - 1)
    return ordered[index]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Simulate a live Pi camera feed by replaying a video file at its recorded pace."
    )
    parser.add_argument("model", help="Exported Ultralytics NCNN model directory")
    parser.add_argument("video", help="Held-out video file to replay")
    parser.add_argument("out_dir", help="Directory for CSV, JSON, and annotated video outputs")
    parser.add_argument("--sample-fps", type=float, default=1.0)
    parser.add_argument("--source-fps", type=float, help="Override the video's reported frame rate")
    parser.add_argument("--seconds", type=float, help="Stop after this many seconds of source video")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--max-det", type=int, default=1500)
    parser.add_argument(
        "--max-lag-seconds",
        type=float,
        help="Drop a sampled frame if it is later than this; defaults to one sample interval",
    )
    parser.add_argument("--max-temp", type=float, default=75.0)
    parser.add_argument("--resume-temp", type=float, default=65.0)
    parser.add_argument(
        "--track",
        action="store_true",
        help="Enable ByteTrack; IDs may be unreliable at low FPS",
    )
    parser.add_argument("--no-video", action="store_true", help="Do not write an annotated MP4")
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        import cv2
        import numpy as np
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(
            "Install the dependencies from cv-feasibility/requirements.txt before running the replay."
        ) from exc

    model_path = Path(args.model)
    video_path = Path(args.video)
    out_dir = Path(args.out_dir)

    if not model_path.is_dir():
        raise SystemExit(f"Model directory not found: {model_path}")
    if not video_path.is_file():
        raise SystemExit(f"Video file not found: {video_path}")
    if args.sample_fps <= 0 or args.imgsz <= 0:
        raise SystemExit("--sample-fps and --imgsz must be greater than zero")
    if args.source_fps is not None and args.source_fps <= 0:
        raise SystemExit("--source-fps must be greater than zero")
    if args.seconds is not None and args.seconds < 0:
        raise SystemExit("--seconds cannot be negative")
    if args.max_temp > 0 and args.resume_temp >= args.max_temp:
        raise SystemExit("--resume-temp must be lower than --max-temp")

    out_dir.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise SystemExit(f"Could not open video: {video_path}")

    reported_fps = cap.get(cv2.CAP_PROP_FPS)
    source_fps = args.source_fps or (reported_fps if reported_fps > 0 else 25.0)
    step = max(1, round(source_fps / args.sample_fps))
    actual_sample_fps = source_fps / step
    max_lag = (
        args.max_lag_seconds
        if args.max_lag_seconds is not None
        else 1.0 / actual_sample_fps
    )
    if max_lag < 0:
        cap.release()
        raise SystemExit("--max-lag-seconds cannot be negative")

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if width <= 0 or height <= 0:
        cap.release()
        raise SystemExit(f"Could not read video dimensions: {video_path}")

    print(
        f"Replaying {video_path} at {source_fps:.3f} source fps; "
        f"inference samples at {actual_sample_fps:.3f} fps."
    )
    print(f"Loading NCNN model: {model_path}")
    model = YOLO(str(model_path), task="detect")

    writer = None
    frame_index = 0
    sampled_frames = 0
    dropped_frames = 0
    rows = []
    inference_ms = []
    max_lag_seen = 0.0
    stats = {"thermal_pause_s": 0.0}
    start = time.monotonic()
    last_video_time = 0.0
    interrupted = False

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            video_time = frame_index / source_fps
            frame_index += 1
            if args.seconds is not None and video_time > args.seconds:
                break
            last_video_time = video_time
            if (frame_index - 1) % step:
                continue

            due = start + video_time
            wait_s = due - time.monotonic()
            if wait_s > 0:
                time.sleep(wait_s)

            pause_for_cooling(args.max_temp, args.resume_temp, stats)
            wall_elapsed = time.monotonic() - start
            lag_s = max(0.0, wall_elapsed - video_time)
            max_lag_seen = max(max_lag_seen, lag_s)
            if lag_s > max_lag:
                dropped_frames += 1
                continue

            inference_started = time.perf_counter()
            if args.track:
                result = model.track(
                    frame,
                    persist=True,
                    tracker="bytetrack.yaml",
                    imgsz=args.imgsz,
                    conf=args.conf,
                    max_det=args.max_det,
                    device="cpu",
                    verbose=False,
                )[0]
            else:
                result = model.predict(
                    frame,
                    imgsz=args.imgsz,
                    conf=args.conf,
                    max_det=args.max_det,
                    device="cpu",
                    verbose=False,
                )[0]
            elapsed_ms = (time.perf_counter() - inference_started) * 1000
            inference_ms.append(elapsed_ms)
            sampled_frames += 1

            boxes = result.boxes
            xyxy = (
                boxes.xyxy.cpu().numpy()
                if boxes is not None and len(boxes)
                else np.empty((0, 4))
            )
            zones = [0, 0, 0]
            for x1, _, x2, _ in xyxy:
                zone = max(0, min(2, int(((x1 + x2) / 2) / width * 3)))
                zones[zone] += 1

            row = {
                "video_time_s": round(video_time, 3),
                "wall_elapsed_s": round(wall_elapsed, 3),
                "lag_s": round(lag_s, 3),
                "inference_ms": round(elapsed_ms, 1),
                "detections": len(xyxy),
                "zone_1": zones[0],
                "zone_2": zones[1],
                "zone_3": zones[2],
                "cpu_temp_c": cpu_temp_c(),
            }
            rows.append(row)

            if not args.no_video:
                if writer is None:
                    annotated_path = out_dir / "annotated_replay.mp4"
                    writer = cv2.VideoWriter(
                        str(annotated_path),
                        cv2.VideoWriter_fourcc(*"mp4v"),
                        actual_sample_fps,
                        (width, height),
                    )
                    if not writer.isOpened():
                        raise RuntimeError(f"Could not create annotated video: {annotated_path}")
                annotated = result.plot()
                cv2.putText(
                    annotated,
                    f"video={video_time:.1f}s detections={len(xyxy)} lag={lag_s:.2f}s",
                    (16, 32),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 255),
                    2,
                )
                writer.write(annotated)

            print(
                f"t={video_time:7.2f}s detections={len(xyxy):4d} "
                f"inference={elapsed_ms:7.1f}ms lag={lag_s:5.2f}s "
                f"temp={row['cpu_temp_c']}"
            )
    except KeyboardInterrupt:
        interrupted = True
        print("Replay interrupted; saving partial results.")
    finally:
        cap.release()
        if writer is not None:
            writer.release()

    wall_s = time.monotonic() - start
    fields = [
        "video_time_s",
        "wall_elapsed_s",
        "lag_s",
        "inference_ms",
        "detections",
        "zone_1",
        "zone_2",
        "zone_3",
        "cpu_temp_c",
    ]
    with (out_dir / "timeseries.csv").open("w", newline="", encoding="utf-8") as file:
        csv_writer = csv.DictWriter(file, fieldnames=fields)
        csv_writer.writeheader()
        csv_writer.writerows(rows)

    summary = {
        "source_video": str(video_path),
        "model": str(model_path),
        "source_fps": round(source_fps, 3),
        "requested_sample_fps": args.sample_fps,
        "actual_sample_fps": round(actual_sample_fps, 3),
        "imgsz": args.imgsz,
        "tracking_enabled": args.track,
        "video_seconds_reached": round(last_video_time, 3),
        "wall_seconds": round(wall_s, 3),
        "sampled_frames_processed": sampled_frames,
        "sampled_frames_dropped_late": dropped_frames,
        "late_frame_fraction": round(
            dropped_frames / max(sampled_frames + dropped_frames, 1), 4
        ),
        "inference_ms_median": round(statistics.median(inference_ms), 1)
        if inference_ms
        else None,
        "inference_ms_p90": round(percentile(inference_ms, 0.9), 1)
        if inference_ms
        else None,
        "max_lag_s": round(max_lag_seen, 3),
        "thermal_pause_s": round(stats["thermal_pause_s"], 1),
        "throttled_flags": throttled_flags(),
        "interrupted": interrupted,
    }
    with (out_dir / "summary.json").open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
