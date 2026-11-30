"""Time the behaviour student (and the panting student, for comparison) on this machine's CPU.

Input is [birds, 8, 3, 96, 96]: one 8-crop window per bird. Reports ms per call and per bird window for
1, 5 and 10 birds, after a warm-up, over --reps calls each. Crop preparation is timed separately (the
same panting_crop as pilot_twin.py, on a 1280x720 frame).

    venv/bin/python scripts/pi_behaviour_bench.py --out results/pi_behaviour/bench.json
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent


def temp_c():
    try:
        return int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000
    except OSError:
        return None


def bench(path: Path, reps: int, threads: int | None) -> dict:
    import onnxruntime as ort
    so = ort.SessionOptions()
    if threads:
        so.intra_op_num_threads = threads
    s = ort.InferenceSession(str(path), so, providers=["CPUExecutionProvider"])
    name = s.get_inputs()[0].name
    out = {}
    for n in (1, 5, 10):
        x = np.random.default_rng(0).standard_normal((n, 8, 3, 96, 96)).astype(np.float32)
        for _ in range(5):
            s.run(None, {name: x})
        ts = []
        for _ in range(reps):
            t0 = time.perf_counter()
            s.run(None, {name: x})
            ts.append(1000 * (time.perf_counter() - t0))
        out[f"{n}_birds"] = {"ms_per_call_median": round(float(np.median(ts)), 1),
                             "ms_per_call_p95": round(float(np.percentile(ts, 95)), 1),
                             "ms_per_bird": round(float(np.median(ts)) / n, 1)}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--behaviour", default=str(ROOT / "model" / "behaviour_student_mnv3s_96_v1.onnx"))
    ap.add_argument("--panting", default=str(ROOT / "model" / "panting_student_mnv3s_96.onnx"))
    ap.add_argument("--reps", type=int, default=50)
    ap.add_argument("--threads", type=int, default=0, help="onnxruntime intra-op threads (0 = default)")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    from pilot_twin import panting_crop
    frame = np.random.default_rng(1).integers(0, 255, (720, 1280, 3), np.uint8)
    ts = []
    for _ in range(200):
        t0 = time.perf_counter()
        for _ in range(8):
            panting_crop(frame, [600, 300, 90, 80], 96)
        ts.append(1000 * (time.perf_counter() - t0))
    res = {"machine": platform.machine(), "node": platform.node(), "temp_c_start": temp_c(),
           "crop_ms_per_bird_window": round(float(np.median(ts)), 2),
           "behaviour": bench(Path(a.behaviour), a.reps, a.threads or None)}
    if Path(a.panting).exists():
        res["panting"] = bench(Path(a.panting), a.reps, a.threads or None)
    res["temp_c_end"] = temp_c()
    print(json.dumps(res, indent=1))
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
