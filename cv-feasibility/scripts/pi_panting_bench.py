"""Time the panting student on the Pi: float vs INT8 ONNX, 1 and 5 birds per call, 1-4 threads.

    venv/bin/python scripts/pi_panting_bench.py model/panting_student_mnv3s_96.onnx model/panting_student_mnv3s_96_int8.onnx
Writes results/pi_panting_bench/bench.json (median ms per call and per bird, CPU temperature).
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np


def temp_c():
    try:
        return float(subprocess.check_output(["vcgencmd", "measure_temp"], text=True).split("=")[1].split("'")[0])
    except Exception:
        return None


def main() -> int:
    import onnxruntime as ort
    models = sys.argv[1:] or ["model/panting_student_mnv3s_96.onnx"]
    out = Path("results/pi_panting_bench")
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for m in models:
        for threads in (1, 2, 4):
            so = ort.SessionOptions()
            so.intra_op_num_threads = threads
            s = ort.InferenceSession(m, so, providers=["CPUExecutionProvider"])
            for birds in (1, 5):
                x = np.random.default_rng(0).standard_normal((birds, 8, 3, 96, 96)).astype(np.float32)
                for _ in range(3):
                    s.run(None, {"crops": x})
                t = []
                for _ in range(20):
                    t0 = time.perf_counter()
                    s.run(None, {"crops": x})
                    t.append(1000 * (time.perf_counter() - t0))
                r = {"model": Path(m).name, "threads": threads, "birds": birds,
                     "ms_per_call": round(float(np.median(t)), 1), "ms_per_bird": round(float(np.median(t)) / birds, 1),
                     "temp_c": temp_c()}
                rows.append(r)
                print(r, flush=True)
    (out / "bench.json").write_text(json.dumps({"rows": rows}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
