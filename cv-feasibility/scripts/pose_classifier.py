"""Printed-chicken pose classifier on the Pi: normal (on its base, any direction) or flipped (on its back).

A MobileNetV3-small trained by train_pose_classifier.py on crops from this camera, run with OpenCV's
DNN module (no PyTorch needed). Every chicken the colour detector found is cropped the same way as the
training photos, all of them in one batch, at most every `period_s`. Each track keeps a smoothed
probability, so one odd frame (a hand passing, motion blur) does not flag a chicken.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

CROP_PAD = 0.25          # context around the box, as a fraction of its size (same as the training crops)


def crop_box(frame, box, pad: float = CROP_PAD):
    """The chicken's box widened by `pad` on each side, clipped to the frame (BGR array)."""
    fh, fw = frame.shape[:2]
    x, y, w, h = box
    x0, y0 = int(max(0, x - pad * w)), int(max(0, y - pad * h))
    x1, y1 = int(min(fw, x + w * (1 + pad))), int(min(fh, y + h * (1 + pad)))
    return frame[y0:y1, x0:x1]


class PoseClassifier:
    def __init__(self, onnx_path: str | Path, period_s: float = 0.5, smooth: float = 0.5):
        onnx_path = Path(onnx_path)
        meta = json.loads(onnx_path.with_suffix(".json").read_text())
        self.size = int(meta["size"])
        f = meta["final"]
        self.mean = np.array(f["mean"], np.float32).reshape(1, 3, 1, 1)
        self.std = np.array(f["std"], np.float32).reshape(1, 3, 1, 1)
        self.pad_rgb = tuple(int(v) for v in f["pad_rgb"])
        self.flipped_index = list(meta["classes"]).index("flipped")
        self.net = cv2.dnn.readNetFromONNX(str(onnx_path))
        self.period_s, self.smooth = period_s, smooth
        self.p: dict = {}             # track id -> smoothed probability of "flipped"
        self._next = 0.0

    def _blob(self, crops: list) -> np.ndarray:
        out = np.empty((len(crops), 3, self.size, self.size), np.float32)
        for i, c in enumerate(crops):
            rgb = cv2.cvtColor(c, cv2.COLOR_BGR2RGB)
            h, w = rgb.shape[:2]
            s = max(h, w)
            sq = np.empty((s, s, 3), np.uint8)
            sq[:] = self.pad_rgb
            sq[(s - h) // 2:(s - h) // 2 + h, (s - w) // 2:(s - w) // 2 + w] = rgb
            sq = cv2.resize(sq, (self.size, self.size), interpolation=cv2.INTER_CUBIC)
            out[i] = sq.transpose(2, 0, 1)
        return (out / 255.0 - self.mean) / self.std

    def probabilities(self, frame, boxes: list) -> list[float]:
        """Raw probability of "flipped" for each box (no smoothing)."""
        crops = [crop_box(frame, b) for b in boxes]
        keep = [i for i, c in enumerate(crops) if c.size and min(c.shape[:2]) >= 8]
        probs = [0.0] * len(boxes)
        if keep:
            self.net.setInput(self._blob([crops[i] for i in keep]))
            logits = self.net.forward()
            e = np.exp(logits - logits.max(1, keepdims=True))
            sm = e / e.sum(1, keepdims=True)
            for j, i in enumerate(keep):
                probs[i] = float(sm[j, self.flipped_index])
        return probs

    def update(self, frame, dets: list[dict], now: float) -> None:
        """Set d["_flip_p"] (smoothed) on every detection; classify again at most every period_s."""
        if now >= self._next and dets:
            self._next = now + self.period_s
            for d, p in zip(dets, self.probabilities(frame, [d["box"] for d in dets])):
                tid = d.get("track_id")
                old = self.p.get(tid)
                self.p[tid] = p if old is None else self.smooth * old + (1 - self.smooth) * p
            alive = {d.get("track_id") for d in dets}
            self.p = {t: v for t, v in self.p.items() if t in alive}
        for d in dets:
            if d.get("track_id") in self.p:
                d["_flip_p"] = self.p[d.get("track_id")]
