"""INT8 version of the panting student, checked for accuracy before it is timed on the Pi.

Static post-training quantization (ONNX Runtime, QDQ, per-channel weights), calibrated on TRAINING windows
only (balanced panting / not panting), then both models are scored on the same held-out TEST windows:
the INT8 model is only worth using if its average precision stays close to the float model's.

    cv-feasibility/.venv/Scripts/python cv-feasibility/scripts/panting_quantize.py
Then time both on the Pi with pi_panting_bench.py.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import panting_train as T  # noqa: E402

FLOAT = ROOT / "model" / "panting_student_mnv3s_96.onnx"
INT8 = ROOT / "model" / "panting_student_mnv3s_96_int8.onnx"
OUT = ROOT / "results" / "panting_v3" / "int8_check.json"


def windows_to_input(d, idx):
    rng = random.Random(0)
    return np.stack([T.decode(d["jpgs"][k], 96, False, rng) for k in idx]).astype(np.float32)


def main() -> int:
    import onnxruntime as ort
    from onnxruntime.quantization import (CalibrationDataReader, CalibrationMethod, QuantFormat, QuantType,
                                          quantize_static)
    import onnx
    from onnxruntime.quantization.shape_inference import quant_pre_process
    from sklearn.metrics import average_precision_score

    tr = T.load_split("train")
    r = np.random.default_rng(0)
    calib = np.concatenate([r.choice(np.where(tr["y"] == c)[0], 80, replace=False) for c in (0, 1)])
    x_cal = windows_to_input(tr, calib)

    class Reader(CalibrationDataReader):
        def __init__(self):
            self.it = iter([{"crops": x_cal[i:i + 1]} for i in range(len(x_cal))])

        def get_next(self):
            return next(self.it, None)

    pre = FLOAT.with_name("panting_student_mnv3s_96_pre.onnx")
    quant_pre_process(str(FLOAT), str(pre))
    # Only the backbone's convolutions are quantized: the first convolution, the squeeze-excitation blocks
    # (GlobalAveragePool -> small convs) and the temporal head stay in float; a first try that quantized
    # everything with min-max calibration halved the test AP (0.295 -> 0.159).
    g = onnx.load(str(pre)).graph
    convs = [n.name for n in g.node if n.op_type == "Conv" and "/backbone/" in n.name]
    se = [n.name for n in g.node if n.op_type == "Conv" and ("fc1" in n.name or "fc2" in n.name)]
    keep = [c for c in convs if c not in se][1:]
    quantize_static(str(pre), str(INT8), Reader(), quant_format=QuantFormat.QDQ, per_channel=True,
                    activation_type=QuantType.QUInt8, weight_type=QuantType.QInt8, op_types_to_quantize=["Conv"],
                    nodes_to_quantize=keep, calibrate_method=CalibrationMethod.Percentile)
    pre.unlink(missing_ok=True)

    te = T.load_split("test")
    sf = ort.InferenceSession(str(FLOAT), providers=["CPUExecutionProvider"])
    sq = ort.InferenceSession(str(INT8), providers=["CPUExecutionProvider"])
    pf, pq = [], []
    for i in range(0, len(te["y"]), 64):
        x = windows_to_input(te, np.arange(i, min(i + 64, len(te["y"]))))
        pf.append(sf.run(None, {"crops": x})[0].reshape(-1))
        pq.append(sq.run(None, {"crops": x})[0].reshape(-1))
    pf, pq = np.concatenate(pf), np.concatenate(pq)
    y, v = te["y"], te["video"]
    same = np.isin(v, ["080_2_40_2688_024_0_10", "081_2_29_1920_027_0_10", "101_2_40_2688_011_1_01"])
    res = {"calibration": "160 training windows (80 panting, 80 not), percentile",
           "quantized": f"{len(keep)} backbone convolutions (first conv, squeeze-excitation and temporal head in float)", "test_windows": int(len(y)),
           "size_mb": {"float": round(FLOAT.stat().st_size / 1e6, 2), "int8": round(INT8.stat().st_size / 1e6, 2)},
           "ap_all": {"float": round(float(average_precision_score(y, pf)), 4),
                      "int8": round(float(average_precision_score(y, pq)), 4)},
           "ap_same_setup": {"float": round(float(average_precision_score(y[same], pf[same])), 4),
                             "int8": round(float(average_precision_score(y[same], pq[same])), 4)},
           "logit_correlation": round(float(np.corrcoef(pf, pq)[0, 1]), 4)}
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
