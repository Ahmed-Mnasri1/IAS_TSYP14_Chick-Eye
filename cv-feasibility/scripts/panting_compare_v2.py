"""Score the previous panting model (v2) on the SAME held-out windows as v3, for a fair comparison.

v2 (results/panting_v2/chickeye_panting_v2_model.zip): frozen ImageNet MobileNetV3-small features of 3
crops over 0.32 s (frames -8, -4, 0 at 25 fps, the box resized to 160 px), then a logistic classifier.
Our windows hold frames -21..0 every 3 frames, so v2 gets frames -9, -3, 0 (closest available), and its
box crop is approximated by the centre of our square crop (our crop is the box, squared, x1.15).
Both approximations are small, but they make this a near-replica of v2, not v2 exactly.

Fairness: v2 TRAINED on video 087 and chose its threshold on 080, both in the v3 test set. Results are
reported on all test videos and on the three that v2 never saw (081, 091, 101).

    cv-feasibility/.venv/Scripts/python cv-feasibility/scripts/panting_compare_v2.py
"""
from __future__ import annotations

import io
import json
import sys
import zipfile
from pathlib import Path

import cv2
import joblib
import numpy as np
import torch
from sklearn.metrics import average_precision_score

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from panting_train import load_split  # noqa: E402

ZIP = ROOT / "results" / "panting_v2" / "chickeye_panting_v2_model.zip"
OUT = ROOT / "results" / "panting_v3"
SLOTS = (4, 6, 7)                       # offsets -9, -3, 0 among -21..0 step 3
UNSEEN_BY_V2 = {"081_2_29_1920_027_0_10", "091_3_32_1920_008_0_10", "101_2_40_2688_011_1_01"}


def main() -> int:
    from torchvision.models import mobilenet_v3_small
    z = zipfile.ZipFile(ZIP)
    recipe = json.loads(z.read("recipe.json"))
    enc = mobilenet_v3_small().features
    state = torch.load(io.BytesIO(z.read("mobilenet_features.pt")), map_location="cpu")
    enc.load_state_dict(state if not hasattr(state, "state_dict") else state.state_dict())
    enc.eval()
    clf = joblib.load(io.BytesIO(z.read("panting_classifier.joblib")))
    mean = torch.tensor([.485, .456, .406])[None, :, None, None]
    std = torch.tensor([.229, .224, .225])[None, :, None, None]
    te = load_split("test")
    scores = np.zeros(len(te["y"]))
    bs = 64
    for i in range(0, len(scores), bs):
        crops = []
        for row in te["jpgs"][i:i + bs]:
            for s in SLOTS:
                im = cv2.imdecode(np.frombuffer(row[s], np.uint8), cv2.IMREAD_COLOR)
                h = im.shape[0]
                m = int(round(h * (1 - 1 / 1.15) / 2))
                crops.append(cv2.resize(im[m:h - m, m:h - m], (160, 160), interpolation=cv2.INTER_LINEAR))
        x = torch.from_numpy(np.stack(crops)[:, :, :, ::-1].copy()).permute(0, 3, 1, 2).float() / 255
        with torch.inference_mode():
            e = enc((x - mean) / std).mean((2, 3)).numpy().reshape(-1, 3, 576)
        a, b, c = e[:, 0], e[:, 1], e[:, 2]
        feats = np.concatenate([c, (a + b + c) / 3, (np.abs(b - a) + np.abs(c - b)) / 2], axis=1)
        scores[i:i + bs] = clf.predict_proba(feats)[:, 1]
    thr = recipe["threshold"]
    y = te["y"]

    def summ(mask):
        yy, pp = y[mask], scores[mask]
        pred = pp >= thr
        tp, fp = int((pred & (yy == 1)).sum()), int((pred & (yy == 0)).sum())
        return {"windows": int(mask.sum()), "positives": int(yy.sum()),
                "average_precision": round(float(average_precision_score(yy, pp)), 4),
                "precision_at_v2_threshold": round(tp / max(1, tp + fp), 4),
                "recall_at_v2_threshold": round(tp / max(1, int(yy.sum())), 4)}
    unseen = np.isin(te["video"], list(UNSEEN_BY_V2))
    res = {"model": "v2 (near-replica preprocessing, see docstring)", "v2_threshold": thr,
           "all_test_videos": summ(np.ones(len(y), bool)), "videos_unseen_by_v2": summ(unseen)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "v2_on_v3_test.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    np.save(OUT / "v2_test_scores.npy", scores)
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
