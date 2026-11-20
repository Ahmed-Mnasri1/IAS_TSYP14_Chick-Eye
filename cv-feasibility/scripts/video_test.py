"""Real-time video test: detection + multi-object tracking + zone activity + online immobility flags.

Reads a CCTV stream (file or rtsp://...), samples it at SAMPLE_FPS, tracks birds with ByteTrack and
flags birds whose centre has barely moved for IMMOBILE_S seconds. Writes a time series, a summary,
a plot and a short annotated clip.

Usage: python video_test.py <weights> <video_or_rtsp> <out_dir> [seconds=180] [sample_fps=5]
"""

import argparse
import csv
import json
import os
import statistics
import sys
import time
from collections import defaultdict, deque

import cv2
import numpy as np
from ultralytics import YOLO

IMMOBILE_S = 30  # window for the immobility flag (seconds)
MOVE_FRAC = (
    0.25  # "barely moved" = centre displacement < 25 % of the bird's box diagonal
)
CLIP_START, CLIP_S = 60, 30  # annotated demo clip: start and length (seconds of video)
ZONES = 3  # vertical zones for zone-level indices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights")
    parser.add_argument("video_or_rtsp")
    parser.add_argument("out_dir")
    parser.add_argument("seconds", nargs="?", type=float, default=180)
    parser.add_argument("sample_fps", nargs="?", type=float, default=5)
    parser.add_argument("--device", default="0", help="Ultralytics device: 0, cpu, or cuda")
    args = parser.parse_args()

    weights, src, out_dir = args.weights, args.video_or_rtsp, args.out_dir
    seconds = args.seconds
    sample_fps = args.sample_fps
    os.makedirs(out_dir, exist_ok=True)

    cap = cv2.VideoCapture(src, cv2.CAP_FFMPEG)
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30
    step = max(1, round(src_fps / sample_fps))
    model = YOLO(weights)

    hist = defaultdict(lambda: deque())  # track id -> (t, cx, cy, diag)
    first_seen, last_seen = {}, {}
    rows, proc_ms = [], []
    prev_small = None
    writer = None
    frame_idx, t_wall0 = 0, time.perf_counter()

    while True:
        ok, frame = cap.read()
        if not ok or frame_idx / src_fps > seconds:
            break
        if frame_idx % step:
            frame_idx += 1
            continue
        t = frame_idx / src_fps
        t0 = time.perf_counter()

        r = model.track(
            frame,
            persist=True,
            tracker="bytetrack.yaml",
            imgsz=640,
            conf=0.25,
            max_det=1500,
            half=True,
            device=args.device,
            verbose=False,
        )[0]

        # zone activity: optical flow magnitude between consecutive sampled frames at 480 px
        small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (480, 270))
        if prev_small is not None:
            flow = cv2.calcOpticalFlowFarneback(
                prev_small, small, None, 0.5, 3, 15, 3, 5, 1.2, 0
            )
            mag = np.linalg.norm(flow, axis=2)
            act = [float(z.mean()) for z in np.array_split(mag, ZONES, axis=1)]
        else:
            act = [0.0] * ZONES
        prev_small = small

        # update tracks and online immobility flags
        immobile_ids = set()
        boxes = r.boxes
        ids = boxes.id.int().tolist() if boxes.id is not None else []
        xyxy = boxes.xyxy.cpu().numpy() if len(boxes) else np.zeros((0, 4))
        for tid, (x1, y1, x2, y2) in zip(ids, xyxy[: len(ids)]):
            h = hist[tid]
            h.append(
                (t, (x1 + x2) / 2, (y1 + y2) / 2, float(np.hypot(x2 - x1, y2 - y1)))
            )
            while h and t - h[0][0] > IMMOBILE_S:
                h.popleft()
            first_seen.setdefault(tid, t)
            last_seen[tid] = t
            if (
                t - first_seen[tid] >= IMMOBILE_S
                and h[-1][0] - h[0][0] >= 0.9 * IMMOBILE_S
            ):
                pts = np.array([(p[1], p[2]) for p in h])
                disp = np.linalg.norm(pts - pts.mean(0), axis=1).max()
                if disp < MOVE_FRAC * statistics.median(p[3] for p in h):
                    immobile_ids.add(tid)

        proc_ms.append((time.perf_counter() - t0) * 1000)
        zone_counts = [0] * ZONES
        w = frame.shape[1]
        for x1, y1, x2, y2 in xyxy:
            zone_counts[min(ZONES - 1, int(((x1 + x2) / 2) / w * ZONES))] += 1
        rows.append(
            [round(t, 2), len(boxes), len(ids), len(immobile_ids)]
            + zone_counts
            + [round(a, 3) for a in act]
        )

        # annotated demo clip (first CLIP_S seconds), immobile birds in red
        if CLIP_START <= t <= CLIP_START + CLIP_S:
            vis = frame.copy()
            for tid, (x1, y1, x2, y2) in zip(ids, xyxy[: len(ids)]):
                col = (0, 0, 255) if tid in immobile_ids else (255, 128, 0)
                cv2.rectangle(vis, (int(x1), int(y1)), (int(x2), int(y2)), col, 2)
            cv2.putText(
                vis,
                f"t={t:5.1f}s birds={len(boxes)} immobile={len(immobile_ids)}",
                (20, 50),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.3,
                (0, 255, 255),
                3,
            )
            vis = cv2.resize(vis, (960, 540))
            if writer is None:
                writer = cv2.VideoWriter(
                    os.path.join(out_dir, "demo_tracking.mp4"),
                    cv2.VideoWriter_fourcc(*"mp4v"),
                    sample_fps,
                    (960, 540),
                )
            writer.write(vis)
        frame_idx += 1

    wall = time.perf_counter() - t_wall0
    if writer:
        writer.release()
    cap.release()

    video_s = rows[-1][0] if rows else 0
    life = [last_seen[k] - first_seen[k] for k in first_seen]
    summary = {
        "source_fps": src_fps,
        "sample_fps": sample_fps,
        "video_seconds_processed": round(video_s, 1),
        "wall_seconds": round(wall, 1),
        "real_time_factor": round(wall / max(video_s, 1e-6), 2),
        "per_sampled_frame_ms_median": round(statistics.median(proc_ms), 1),
        "max_sustainable_sample_fps": round(1000 / statistics.median(proc_ms), 1),
        "birds_per_frame_median": statistics.median(r[1] for r in rows),
        "track_ids_created": len(first_seen),
        "track_lifetime_s_median": round(statistics.median(life), 1),
        "tracks_lasting_over_60s_pct": round(
            100 * sum(l > 60 for l in life) / max(len(life), 1), 1
        ),
        "immobile_flags_median_per_frame_after_30s": statistics.median(
            [r[3] for r in rows if r[0] > IMMOBILE_S] or [0]
        ),
    }
    with open(os.path.join(out_dir, "timeseries.csv"), "w", newline="") as f:
        cw = csv.writer(f)
        cw.writerow(
            ["t_s", "detections", "tracked", "immobile_flags"]
            + [f"count_z{i+1}" for i in range(ZONES)]
            + [f"activity_z{i+1}" for i in range(ZONES)]
        )
        cw.writerows(rows)
    json.dump(summary, open(os.path.join(out_dir, "summary.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))

    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        a = np.array(rows, dtype=float)
        fig, ax = plt.subplots(3, 1, figsize=(10, 7), sharex=True)
        ax[0].plot(a[:, 0], a[:, 1], label="detections")
        ax[0].plot(a[:, 0], a[:, 2], label="tracked")
        ax[0].set_ylabel("birds")
        ax[0].legend()
        for i in range(ZONES):
            ax[1].plot(a[:, 0], a[:, 4 + ZONES + i], label=f"zone {i+1}")
        ax[1].set_ylabel("activity (flow px)")
        ax[1].legend()
        ax[2].plot(a[:, 0], a[:, 3], color="red")
        ax[2].set_ylabel("immobile flags")
        ax[2].set_xlabel("video time (s)")
        fig.suptitle(
            "PIO CCTV stream: detection + tracking + zone activity + immobility (YOLO11n + ByteTrack)"
        )
        fig.tight_layout()
        fig.savefig(os.path.join(out_dir, "timeseries.png"), dpi=110)
    except Exception as e:  # plotting is optional
        print("plot skipped:", e)


if __name__ == "__main__":
    main()
