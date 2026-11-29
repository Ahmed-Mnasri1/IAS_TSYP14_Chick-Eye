"""5-second evidence clip on the Pi: RAM, time per pushed frame, export time, file sizes.
Same measurements as experiments/e6_evidence_clip_benchmark.py (laptop), without its laptop-only imports.

    venv/bin/python scripts/pi_clip_bench.py heldout/mvbrotrack_sample1/3_12_2023-04-22_15_05_00_15_05_30.mp4
Writes results/pi_clip_bench/bench.json.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from incident_ring_buffer import IncidentRingBuffer  # noqa: E402

FPS_IN = 5.0


def frames(video, width, n_max):
    cap = cv2.VideoCapture(str(video))
    step = max(1, int(round((cap.get(cv2.CAP_PROP_FPS) or 25.0) / FPS_IN)))
    i = k = 0
    while k < n_max:
        ok, f = cap.read()
        if not ok:
            break
        if i % step == 0:
            if width and f.shape[1] != width:
                f = cv2.resize(f, (width, int(f.shape[0] * width / f.shape[1])), interpolation=cv2.INTER_AREA)
            yield k / FPS_IN, f
            k += 1
        i += 1
    cap.release()


def main() -> int:
    video = sys.argv[1]
    out = Path("results/pi_clip_bench")
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for width in (None, 640):
        for q in (None, 80):
            buf = IncidentRingBuffer(buffer_seconds=5.0, max_fps=FPS_IN, jpeg_quality=q)
            push = []
            shape = None
            for ts, f in frames(video, width, 60):
                shape = f.shape
                t0 = time.perf_counter()
                buf.push(f, ts)
                push.append(1000 * (time.perf_counter() - t0))
            box = [shape[1] * 0.45, shape[0] * 0.45, shape[1] * 0.06, shape[0] * 0.08]
            tmp = out / "tmp"
            t0 = time.perf_counter()
            res = buf.export_incident(track_id=1, bird_box=box, alert_type="inactive", score=0.8, out_dir=tmp,
                                      target_fps=FPS_IN)
            exp = time.perf_counter() - t0
            clip = Path(res["clip_path"]) if res["clip_path"] else None
            r = {"resolution": f"{shape[1]}x{shape[0]}", "storage": "raw" if q is None else f"jpeg q{q}",
                 "ram_mb": round(buf.memory_bytes() / 1e6, 2), "push_ms_median": round(float(np.median(push)), 2),
                 "export_s": round(exp, 3), "clip_kb": round(clip.stat().st_size / 1024, 1) if clip else None,
                 "snapshot_kb": round(Path(res["snapshot_path"]).stat().st_size / 1024, 1)}
            rows.append(r)
            print(r, flush=True)
            shutil.rmtree(tmp, ignore_errors=True)
    (out / "bench.json").write_text(json.dumps({"device": "Raspberry Pi 4B", "input_fps": FPS_IN, "rows": rows}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
