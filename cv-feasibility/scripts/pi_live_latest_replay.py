"""Simulate a live camera on the Pi using the newest available video frame.

The video is paced at its recorded frame rate on a capture thread. Inference samples
the latest frame on a separate schedule, so slow inference never builds a stale queue.
"""

import argparse
import csv
import json
import math
import statistics
import subprocess
import threading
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


def percentile(values, percentile_value):
    ordered = sorted(values)
    if not ordered:
        return None
    index = min(len(ordered) - 1, math.ceil(percentile_value * len(ordered)) - 1)
    return ordered[index]


def advance_deadline(next_due, now, interval):
    """Move the sample clock past missed slots without queuing stale work."""
    missed = 0
    while next_due <= now:
        next_due += interval
        missed += 1
    return next_due, missed


def capture_frames(
    cap,
    source_fps,
    seconds,
    start,
    latest,
    lock,
    stop_event,
    loop=False,
    is_live=False,
    video_source=None,
):
    try:
        import cv2
    except ImportError:
        cv2 = None

    frame_index = 0
    total_frames_read = 0
    try:
        while not stop_event.is_set():
            ok, frame = cap.read()
            if not ok:
                if loop and not is_live and video_source and cv2 is not None:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ok, frame = cap.read()
                    if not ok:
                        cap.release()
                        cap = cv2.VideoCapture(str(video_source))
                        ok, frame = cap.read()
                        if not ok:
                            break
                    frame_index = 0
                else:
                    break

            if is_live:
                video_time = time.monotonic() - start
            else:
                video_time = total_frames_read / source_fps

            if seconds is not None and video_time > seconds:
                break

            if not is_live:
                due = start + video_time
                wait_s = due - time.monotonic()
                if wait_s > 0 and stop_event.wait(wait_s):
                    break

            with lock:
                latest.update(
                    frame=frame,
                    frame_index=frame_index,
                    video_time_s=video_time,
                    captured_at=time.monotonic(),
                    frames_read=total_frames_read + 1,
                )
            frame_index += 1
            total_frames_read += 1
    except Exception as exc:
        with lock:
            latest["capture_error"] = f"{type(exc).__name__}: {exc}"
    finally:
        with lock:
            latest["done"] = True


def pause_for_cooling(max_temp, resume_temp):
    temp = cpu_temp_c()
    if temp is None or max_temp <= 0 or temp < max_temp:
        return 0.0

    print(f"Thermal guard: {temp:.1f} C; waiting until below {resume_temp:.1f} C")
    started = time.monotonic()
    while True:
        time.sleep(5)
        temp = cpu_temp_c()
        if temp is None or temp < resume_temp:
            break
    return time.monotonic() - started


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Replay a video at camera speed and infer on the newest frame "
            "at a lower, live-like sampling rate."
        )
    )
    parser.add_argument("model", help="Exported Ultralytics NCNN model directory")
    parser.add_argument("video", help="Held-out video file, RTSP URL, or camera device index (0)")
    parser.add_argument("out_dir", help="Directory for CSV, JSON, and optional video")
    parser.add_argument(
        "--sample-fps",
        type=float,
        default=0.2,
        help="Inference rate; 0.2 means one frame every 5 seconds (default: 0.2)",
    )
    parser.add_argument("--source-fps", type=float, help="Override the video's reported FPS")
    parser.add_argument(
        "--seconds",
        type=float,
        default=600.0,
        help="Replay duration in seconds (default: 600.0 = 10 minutes)",
    )
    parser.add_argument(
        "--loop",
        action="store_true",
        help="Seamlessly loop video input to simulate continuous live stream for long sequences",
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=640,
        help="Model inference size; compare 640 and 480, do not assume smaller is more accurate",
    )
    parser.add_argument(
        "--conf",
        type=float,
        default=0.35,
        help="Detection confidence threshold (default matches the multisource model report)",
    )
    parser.add_argument("--max-det", type=int, default=1500)
    parser.add_argument("--max-temp", type=float, default=75.0)
    parser.add_argument("--resume-temp", type=float, default=65.0)
    parser.add_argument(
        "--track",
        action="store_true",
        help="Enable ByteTrack; not recommended at low sample rates",
    )
    parser.add_argument(
        "--save-video",
        action="store_true",
        help="Save an annotated MP4; adds work and is off by default for cleaner timing",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        import cv2
        import numpy as np
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(
            "Install the dependencies from cv-feasibility/requirements.txt before running."
        ) from exc

    model_path = Path(args.model)
    video_input = args.video
    is_live = (
        video_input.isdigit()
        or video_input.startswith(("rtsp://", "http://", "https://", "/dev/video"))
    )
    if not is_live:
        video_path = Path(video_input)
        if not video_path.is_file():
            raise SystemExit(f"Video file not found: {video_path}")
    else:
        video_path = Path(video_input) if not video_input.isdigit() else None
    out_dir = Path(args.out_dir)

    if not model_path.is_dir():
        raise SystemExit(f"Model directory not found: {model_path}")
    if args.sample_fps <= 0 or args.imgsz <= 0 or args.max_det <= 0:
        raise SystemExit("--sample-fps, --imgsz, and --max-det must be greater than zero")
    if args.source_fps is not None and args.source_fps <= 0:
        raise SystemExit("--source-fps must be greater than zero")
    if args.seconds <= 0:
        raise SystemExit("--seconds must be greater than zero")
    if args.max_temp > 0 and args.resume_temp >= args.max_temp:
        raise SystemExit("--resume-temp must be lower than --max-temp")
    if not 0 < args.conf < 1:
        raise SystemExit("--conf must be between zero and one")

    out_dir.mkdir(parents=True, exist_ok=True)
    if is_live:
        cap_src = int(video_input) if video_input.isdigit() else video_input
        cap = cv2.VideoCapture(cap_src)
    else:
        cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise SystemExit(f"Could not open video source: {video_input}")

    reported_fps = cap.get(cv2.CAP_PROP_FPS)
    source_fps = args.source_fps or (reported_fps if reported_fps > 0 else 25.0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if width <= 0 or height <= 0:
        cap.release()
        raise SystemExit(f"Could not read video dimensions: {video_input}")

    stream_desc = "live camera stream" if is_live else "paced video replay"
    loop_desc = " (loop enabled)" if args.loop and not is_live else ""
    print(
        f"Live ingest ({stream_desc}{loop_desc}): {source_fps:.3f} source FPS, "
        f"{args.sample_fps:.3f} inference FPS, imgsz={args.imgsz}, duration={args.seconds:.1f}s."
    )
    print(f"Loading model: {model_path}")
    model = YOLO(str(model_path), task="detect")

    lock = threading.Lock()
    stop_event = threading.Event()
    latest = {
        "frame": None,
        "frame_index": -1,
        "video_time_s": 0.0,
        "captured_at": 0.0,
        "frames_read": 0,
        "done": False,
        "capture_error": None,
    }
    rows = []
    inference_ms = []
    detection_counts = []
    thermal_pause_s = 0.0
    missed_sample_slots = 0
    source_frames_not_inferred = 0
    last_processed_index = -1
    writer = None
    interrupted = False
    start = time.monotonic()
    interval = 1.0 / args.sample_fps
    next_due = start
    capture_thread = threading.Thread(
        target=capture_frames,
        args=(
            cap,
            source_fps,
            args.seconds,
            start,
            latest,
            lock,
            stop_event,
            args.loop,
            is_live,
            str(video_path) if not is_live else None,
        ),
        name="paced-video-capture",
        daemon=True,
    )
    capture_thread.start()

    try:
        while not stop_event.is_set():
            wait_s = next_due - time.monotonic()
            if wait_s > 0 and stop_event.wait(wait_s):
                break

            with lock:
                snapshot = dict(latest)
            if snapshot["frame"] is None:
                if snapshot["done"]:
                    break
                next_due += interval
                continue
            if snapshot["frame_index"] == last_processed_index:
                if snapshot["done"]:
                    break
                next_due += interval
                continue

            thermal_pause_s += pause_for_cooling(args.max_temp, args.resume_temp)
            with lock:
                snapshot = dict(latest)
            if snapshot["frame"] is None:
                break

            frame_index = snapshot["frame_index"]
            if frame_index == last_processed_index:
                if snapshot["done"]:
                    break
                next_due += interval
                continue

            frame = snapshot["frame"].copy()
            video_time = snapshot["video_time_s"]
            capture_age_s = max(0.0, time.monotonic() - snapshot["captured_at"])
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

            boxes = result.boxes
            xyxy = (
                boxes.xyxy.cpu().numpy()
                if boxes is not None and len(boxes)
                else np.empty((0, 4))
            )
            zone_counts = [0, 0, 0]
            frame_width = frame.shape[1]
            for x1, _, x2, _ in xyxy:
                zone = max(0, min(2, int(((x1 + x2) / 2) / frame_width * 3)))
                zone_counts[zone] += 1

            wall_elapsed = time.monotonic() - start
            row = {
                "video_time_s": round(video_time, 3),
                "wall_elapsed_s": round(wall_elapsed, 3),
                "capture_age_s": round(capture_age_s, 3),
                "source_frame_index": frame_index,
                "inference_ms": round(elapsed_ms, 1),
                "detections": len(xyxy),
                "zone_1": zone_counts[0],
                "zone_2": zone_counts[1],
                "zone_3": zone_counts[2],
                "cpu_temp_c": cpu_temp_c(),
            }
            rows.append(row)
            inference_ms.append(elapsed_ms)
            detection_counts.append(len(xyxy))
            if last_processed_index >= 0:
                source_frames_not_inferred += max(0, frame_index - last_processed_index - 1)
            last_processed_index = frame_index

            if args.save_video:
                if writer is None:
                    frame_height, frame_width = frame.shape[:2]
                    annotated_path = out_dir / "annotated_latest_replay.mp4"
                    writer = cv2.VideoWriter(
                        str(annotated_path),
                        cv2.VideoWriter_fourcc(*"mp4v"),
                        args.sample_fps,
                        (frame_width, frame_height),
                    )
                    if not writer.isOpened():
                        raise RuntimeError(f"Could not create annotated video: {annotated_path}")
                annotated = result.plot()
                cv2.putText(
                    annotated,
                    f"t={video_time:.1f}s det={len(xyxy)} age={capture_age_s:.2f}s",
                    (16, 32),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 255),
                    2,
                )
                writer.write(annotated)

            print(
                f"t={video_time:7.2f}s frame={frame_index:6d} "
                f"detections={len(xyxy):4d} inference={elapsed_ms:7.1f}ms "
                f"age={capture_age_s:.2f}s temp={row['cpu_temp_c']}"
            )

            next_due += interval
            next_due, missed = advance_deadline(next_due, time.monotonic(), interval)
            missed_sample_slots += missed
    except KeyboardInterrupt:
        interrupted = True
        print("Replay interrupted; saving partial results.")
    finally:
        stop_event.set()
        capture_thread.join()
        cap.release()
        if writer is not None:
            writer.release()

    wall_s = time.monotonic() - start
    with lock:
        final_capture = dict(latest)
    fields = [
        "video_time_s",
        "wall_elapsed_s",
        "capture_age_s",
        "source_frame_index",
        "inference_ms",
        "detections",
        "zone_1",
        "zone_2",
        "zone_3",
        "cpu_temp_c",
    ]
    with (out_dir / "timeseries.csv").open("w", newline="", encoding="utf-8") as file:
        writer_csv = csv.DictWriter(file, fieldnames=fields)
        writer_csv.writeheader()
        writer_csv.writerows(rows)

    video_seconds = final_capture["video_time_s"]
    summary = {
        "mode": "paced_video_latest_frame" if not is_live else "live_camera_stream",
        "source_video": str(video_input),
        "is_live_stream": is_live,
        "loop_enabled": args.loop,
        "model": str(model_path),
        "source_fps": round(source_fps, 3),
        "requested_sample_fps": args.sample_fps,
        "imgsz": args.imgsz,
        "confidence": args.conf,
        "tracking_enabled": args.track,
        "source_video_seconds_reached": round(video_seconds, 3),
        "wall_seconds": round(wall_s, 3),
        "real_time_factor": round(wall_s / max(video_seconds, 1e-6), 3),
        "capture_frames_read": final_capture["frames_read"],
        "inference_frames_processed": len(rows),
        "sample_slots_missed": missed_sample_slots,
        "source_frames_not_inferred_between_samples": source_frames_not_inferred,
        "detections_median_per_frame": statistics.median(detection_counts)
        if detection_counts
        else None,
        "inference_ms_median": round(statistics.median(inference_ms), 1)
        if inference_ms
        else None,
        "inference_ms_p90": round(percentile(inference_ms, 0.9), 1)
        if inference_ms
        else None,
        "capture_age_s_p90": round(percentile([row["capture_age_s"] for row in rows], 0.9), 3)
        if rows
        else None,
        "thermal_pause_s": round(thermal_pause_s, 1),
        "throttled_flags": throttled_flags(),
        "capture_error": final_capture["capture_error"],
        "interrupted": interrupted,
        "accuracy_note": "Detection counts are not accuracy metrics; this replay has no ground-truth labels.",
    }
    with (out_dir / "summary.json").open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=2)
    print(json.dumps(summary, indent=2))

    if final_capture["capture_error"]:
        raise RuntimeError(f"Video capture failed: {final_capture['capture_error']}")


if __name__ == "__main__":
    main()
