"""Replay two synchronized, constant-frame-rate recordings as live cameras."""

import argparse
import json
import math
import threading
import time
from pathlib import Path

from pi_live_latest_replay import advance_deadline, cpu_temp_c, percentile, throttled_flags


def publish_frames(captures, fps, frame_count, rewind, start, latest, condition, stop):
    """Publish only complete, timestamp-matched pairs into a one-pair buffer."""
    try:
        for index in range(frame_count):
            if rewind is not None:
                rewind(index)
            media_time = index / fps
            if stop.wait(max(0, start + media_time - time.monotonic())):
                break
            reads = [capture.read() for capture in captures]
            if not all(ok for ok, _ in reads):
                raise RuntimeError(f"Camera input ended early at frame {index}")
            with condition:
                latest["pair"] = (index, time.monotonic(), [frame for _, frame in reads])
                condition.notify_all()
        stop.wait(max(0, start + frame_count / fps - time.monotonic()))
    except Exception as error:
        with condition:
            latest["error"] = str(error)
    finally:
        with condition:
            latest["done"] = True
            condition.notify_all()


def replay(args, captures, model, cv2):
    rates = [capture.get(cv2.CAP_PROP_FPS) for capture in captures]
    if not all(rate > 0 and math.isfinite(rate) for rate in rates) or not math.isclose(*rates, rel_tol=1e-4):
        raise ValueError(f"Expected matching constant frame rates, got {rates}")
    fps = rates[0]
    clip_lengths = [int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) for capture in captures]
    clip_length = min(clip_lengths)
    if clip_length < 1:
        raise ValueError("No synchronized frames available")
    if args.loop and clip_lengths[0] != clip_lengths[1]:
        raise ValueError(f"Looping requires identical clip lengths, got {clip_lengths}")

    frame_count = clip_length
    if args.seconds is not None:
        requested_frames = round(args.seconds * fps)
        frame_count = requested_frames if args.loop else min(frame_count, requested_frames)
    if frame_count < 1:
        raise ValueError("No synchronized frames available")

    def rewind(index):
        if index and index % clip_length == 0:
            for capture in captures:
                if not capture.set(cv2.CAP_PROP_POS_FRAMES, 0):
                    raise RuntimeError(f"Could not rewind a camera at replay frame {index}")

    # Warm the shared model before starting the replay clock.
    import numpy as np

    predict = dict(imgsz=args.imgsz, conf=args.conf, device="cpu", verbose=False)
    model.predict(np.zeros((args.imgsz, args.imgsz, 3), dtype=np.uint8), **predict)
    flags_before = throttled_flags()
    temperatures = [cpu_temp_c()]
    condition = threading.Condition()
    stop = threading.Event()
    latest = {"pair": None, "done": False, "error": None}
    interval = 1 / args.sample_fps
    start = time.monotonic()
    next_due = start
    previous_index = -1
    stop_reason = None
    rows = []
    last_results = []
    reader = threading.Thread(
        target=publish_frames,
        args=(captures, fps, frame_count, rewind if args.loop else None,
              start, latest, condition, stop),
    )
    reader.start()
    try:
        while True:
            with condition:
                while not latest["done"]:
                    delay = next_due - time.monotonic()
                    pair = latest["pair"]
                    if delay <= 0 and pair is not None and pair[0] != previous_index:
                        break
                    condition.wait(timeout=max(0, delay) or None)
                if latest["error"]:
                    raise RuntimeError(latest["error"])
                if latest["done"]:
                    break

            index, captured_at, frames = pair
            previous_index = index
            temperature = cpu_temp_c()
            temperatures.append(temperature)
            if temperature is not None and temperature >= args.max_temp:
                stop_reason = f"Thermal cutoff at {temperature:.1f} °C"
                break
            row = {
                "source_frame": index,
                "source_seconds": round(index / fps, 3),
                "clip_frame": index % clip_length,
                "cpu_temp_c": temperature,
                "publish_lag_ms": round(1000 * (captured_at - start - index / fps), 1),
                "views": [],
            }
            last_results = []
            for name, frame in zip(args.videos, frames):
                inference_start = time.monotonic()
                result = model.predict(frame, **predict)[0]
                last_results.append(result)
                row["views"].append({
                    "camera": name.stem,
                    "chickens": len(result.boxes),
                    "inference_ms": round((time.monotonic() - inference_start) * 1000, 1),
                    "frame_age_ms": round((inference_start - captured_at) * 1000, 1),
                })
            rows.append(row)
            print(json.dumps(row), flush=True)
            next_due, _ = advance_deadline(next_due + interval, time.monotonic(), interval)
    finally:
        stop.set()
        reader.join()

    elapsed = time.monotonic() - start
    temperatures.append(cpu_temp_c())
    if not rows and stop_reason is None:
        raise RuntimeError("The clips ended before the detector processed a pair")
    args.output.mkdir(parents=True, exist_ok=True)
    for index, result in enumerate(last_results, start=1):
        if not cv2.imwrite(str(args.output / f"view-{index}.jpg"), result.plot()):
            raise OSError(f"Could not write preview for view {index}")
    frames_read = latest["pair"][0] + 1
    expected_pairs = math.ceil(frames_read * args.sample_fps / fps)
    summary = {
        "views": [str(path) for path in args.videos],
        "source_fps_per_view": fps,
        "clip_frames_per_view": clip_length,
        "loop": args.loop,
        "frames_per_view": frames_read,
        "target_replay_seconds": frame_count / fps,
        "replay_seconds": round(elapsed, 2),
        "target_sample_fps_per_view": args.sample_fps,
        "sampled_pairs": len(rows),
        "missed_pair_slots": max(0, expected_pairs - len(rows)),
        "publish_lag_p95_ms": percentile([row["publish_lag_ms"] for row in rows], 0.95),
        "start_temp_c": temperatures[0],
        "end_temp_c": temperatures[-1],
        "peak_temp_c": max((temp for temp in temperatures if temp is not None), default=None),
        "stop_reason": stop_reason,
        "throttling_before": flags_before,
        "throttling_after": throttled_flags(),
        "samples": rows,
    }
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in summary.items() if key != "samples"}))
    if stop_reason:
        raise SystemExit(stop_reason)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("videos", type=Path, nargs=2, help="Two clips aligned at frame zero")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float)
    parser.add_argument("--loop", action="store_true", help="Loop both clips together for --seconds")
    parser.add_argument("--sample-fps", type=float, default=0.2)
    parser.add_argument("--imgsz", type=int, default=480)
    parser.add_argument("--conf", type=float, default=0.35)
    parser.add_argument("--max-temp", type=float, default=72)
    args = parser.parse_args()
    if args.loop and args.seconds is None:
        parser.error("--loop requires --seconds")
    if any(not math.isfinite(value) or value <= 0 for value in
           (args.sample_fps, args.imgsz, args.max_temp)) or (
        args.seconds is not None and (not math.isfinite(args.seconds) or args.seconds <= 0)
    ) or not 0 <= args.conf <= 1:
        parser.error("Rates, sizes and limits must be positive and confidence must be between 0 and 1")

    import cv2
    from ultralytics import YOLO

    cv2.setNumThreads(1)
    captures = [cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
                for path in args.videos]
    try:
        if not all(capture.isOpened() for capture in captures):
            parser.error("Both camera clips must open successfully")
        replay(args, captures, YOLO(str(args.model), task="detect"), cv2)
    finally:
        for capture in captures:
            capture.release()


if __name__ == "__main__":
    main()
