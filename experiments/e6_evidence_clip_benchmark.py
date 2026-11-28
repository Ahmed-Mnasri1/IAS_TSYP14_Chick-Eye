"""E6 - The 5-second evidence clip: RAM, CPU and bandwidth on real farm footage.

newideas.md idea 2. REAL VIDEO: MVBroTrack camera 10 (a commercial broiler pen, 30 s).
The buffer (cv-feasibility/scripts/incident_ring_buffer.py) is fed at 5 frames/s, as on the Pi,
in two storage modes (raw frames / JPEG q80 in RAM) and two resolutions (native / 640 px wide).
For each: RAM held, time per push, time to export the clip + snapshot, file sizes. A clip is
then exported around a real bird (ground-truth box of the bird that moved least) and compared
with streaming the same video all day.

Laptop CPU timings; the Pi 4 is ~4-6x slower per frame (results/pi4_benchmark). Rerun on the Pi
with --video for the deployment numbers.

    cv-feasibility/.venv/Scripts/python experiments/e6_evidence_clip_benchmark.py
"""
from __future__ import annotations

import argparse
import shutil
import time
from pathlib import Path

import cv2
import numpy as np

from common import ROOT, RESULTS, save_json
from incident_ring_buffer import IncidentRingBuffer

OUT = RESULTS / "e6_evidence_clip"
MV = ROOT / "cv-feasibility" / "heldout" / "mvbrotrack" / "Multi-View-Tracking" / "sample_1"
VIDEO = MV / "videos" / "3_10_2023-04-22_15_05_00_15_05_30.mp4"
GT_IMG = MV / "image_tracks" / "gt_df_sample_1_cam_10.txt"
FPS_IN = 5.0


def frames(video: Path, width: int | None, n_max: int):
    cap = cv2.VideoCapture(str(video))
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    step = max(1, int(round(src_fps / FPS_IN)))
    i = k = 0
    while k < n_max:
        ok, f = cap.read()
        if not ok:
            break
        if i % step == 0:
            if width and f.shape[1] != width:
                f = cv2.resize(f, (width, int(f.shape[0] * width / f.shape[1])), interpolation=cv2.INTER_AREA)
            yield k / FPS_IN, f, i
            k += 1
        i += 1
    cap.release()


def still_bird_box(frame_idx_end: int) -> list[float]:
    d = np.loadtxt(GT_IMG, delimiter=",")
    best, box = 1e9, None
    for tid in np.unique(d[:, 1]):
        b = d[(d[:, 1] == tid) & (d[:, 0] <= frame_idx_end)]
        if len(b) < 100:
            continue
        mv = float(np.hypot(*np.diff(b[:, 2:4], axis=0).T).sum())
        if mv < best:
            best, box = mv, b[-1, 2:6].tolist()
    return box


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default=str(VIDEO))
    a = ap.parse_args(argv)
    video = Path(a.video)
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for width in (None, 640):
        for q in (None, 80):
            buf = IncidentRingBuffer(buffer_seconds=5.0, max_fps=FPS_IN, jpeg_quality=q)
            push_ms, last_src = [], 0
            shape = None
            for ts, f, src_i in frames(video, width, 60):
                shape = f.shape
                t0 = time.perf_counter()
                buf.push(f, ts)
                push_ms.append(1000 * (time.perf_counter() - t0))
                last_src = src_i
            box = still_bird_box(last_src) if width is None else None
            if width is not None:
                sx = width / 1920.0
                b = still_bird_box(last_src)
                box = [v * sx for v in b]
            tmp = OUT / "tmp"
            t0 = time.perf_counter()
            res = buf.export_incident(track_id=38, bird_box=box, alert_type="inactive", score=0.86, out_dir=tmp,
                                      prefix="bench", target_fps=FPS_IN)
            export_s = time.perf_counter() - t0
            clip = Path(res["clip_path"]) if res["clip_path"] else None
            snap = Path(res["snapshot_path"])
            row = {"resolution": f"{shape[1]}x{shape[0]}", "storage": "raw" if q is None else f"jpeg q{q}",
                   "frames_in_buffer": len(buf.frames), "ram_mb": round(buf.memory_bytes() / 1e6, 2),
                   "push_ms_median": round(float(np.median(push_ms)), 2), "export_s": round(export_s, 3),
                   "clip_kb": round(clip.stat().st_size / 1024, 1) if clip else None,
                   "snapshot_kb": round(snap.stat().st_size / 1024, 1)}
            rows.append(row)
            print(row, flush=True)
            if width == 640 and q == 80:
                shutil.copy(clip, OUT / "example_incident_clip.mp4")
                shutil.copy(snap, OUT / "example_incident_snapshot.jpg")
            shutil.rmtree(tmp, ignore_errors=True)

    # bandwidth: one alert clip vs streaming the same picture all day at the same quality
    clip640 = next(r for r in rows if r["resolution"].startswith("640") and r["storage"] == "jpeg q80")
    per_alert_mb = (clip640["clip_kb"] + clip640["snapshot_kb"]) / 1024
    stream_mb_day = clip640["clip_kb"] / 1024 / 5.0 * 86400
    bw = {"per_alert_mb": round(per_alert_mb, 2), "stream_24h_same_quality_mb": round(stream_mb_day, 0)}
    for n in (5, 20):
        bw[f"alerts_{n}_per_day_mb"] = round(n * per_alert_mb, 1)
        bw[f"reduction_factor_{n}_alerts"] = round(stream_mb_day / (n * per_alert_mb), 0)
    out = {"label": "REAL VIDEO (MVBroTrack cam 10), laptop CPU", "experiment": "E6 evidence clip buffer",
           "input_fps": FPS_IN, "buffer_s": 5.0, "rows": rows, "bandwidth": bw,
           "example": {"clip": "example_incident_clip.mp4", "snapshot": "example_incident_snapshot.jpg",
                       "bird": "ground-truth box of the bird that moved least in the clip (a real, healthy bird; "
                               "the red box shows the format, not a diagnosis)"}}
    save_json(out, OUT / "e6_results.json")
    print(bw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
