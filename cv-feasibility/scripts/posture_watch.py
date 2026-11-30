"""Fallen-bird watch for the jury demo: one printed chicken knocked over among standing ones.

All the figures in the exhibit are the same print, so a standing figure is the reference for the
others: no per-bird history is needed, and a figure that the tracker gives a new id after a hand
tips it over is still judged. Two signals, each held for `sustain_s` before an alert:

1. **Odd shape**: the bird is still detected, but its silhouette is not that of the others. The
   silhouette is measured inside the detection box (Otsu threshold, largest blob, minimum-area
   rectangle), which does not change when a standing figure only turns on the spot. Without a
   usable silhouette the box itself is used. Flagged when its short side or area differs from the
   flock's median by `shape_ratio` / `area_ratio` or more.
2. **Lost where it stood**: fewer birds than expected are detected, and a track vanished at a spot
   where no other bird is now (a bird merged into a cluster is next to another box, so huddling does
   not count). The model was trained on real broilers standing or sitting; a figure on its side is
   often simply not detected, and this signal covers that case.

The alert type is "fallen" in both cases (`signal` says which). This is a demo rule calibrated on
printed figures, not a validated detector of sick or dead birds.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from typing import Any


@dataclass
class _Track:
    box: list[float]
    last_seen: float


@dataclass
class PostureWatch:
    expected_birds: int
    sustain_s: float = 8.0
    shape_ratio: float = 1.45
    area_ratio: float = 1.6
    lost_sustain_s: float = 10.0
    lost_memory_s: float = 60.0
    cooldown_s: float = 60.0
    min_reference: int = 2
    _odd_since: dict = field(default_factory=dict)       # key -> first time seen odd
    _tracks: dict = field(default_factory=dict)          # track id -> _Track
    _short_since: float | None = None
    _last_alert: dict = field(default_factory=dict)      # key -> time

    # ------------------------------------------------------------------ silhouette
    @staticmethod
    def silhouette(frame, box: list[float]) -> tuple[float, float, float] | None:
        """(long side, short side, area) of the figure inside `box` ([x, y, w, h] px), or None."""
        if frame is None:
            return None
        import cv2
        import numpy as np

        x, y, w, h = box
        fh, fw = frame.shape[:2]
        pad = 0.1 * max(w, h)
        x0, y0 = max(0, int(x - pad)), max(0, int(y - pad))
        x1, y1 = min(fw, int(x + w + pad)), min(fh, int(y + h + pad))
        if x1 - x0 < 8 or y1 - y0 < 8:
            return None
        crop = frame[y0:y1, x0:x1]
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        border = np.concatenate([mask[0], mask[-1], mask[:, 0], mask[:, -1]])
        if border.mean() > 127:            # the background is the bright class: the figure is dark
            mask = 255 - mask
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None
        c = max(contours, key=cv2.contourArea)
        area = float(cv2.contourArea(c))
        if not 0.15 * w * h <= area <= 0.98 * (x1 - x0) * (y1 - y0):
            return None
        (_, _), (a, b), _ = cv2.minAreaRect(c)
        return max(a, b), min(a, b), area

    # ------------------------------------------------------------------ one update
    def update(self, detections: list[dict[str, Any]], frame=None, now: float = 0.0,
               image_ok: bool = True) -> list[dict[str, Any]]:
        alerts: list[dict[str, Any]] = []
        if not image_ok:
            self._odd_since.clear()
            self._short_since = None
            return alerts
        shapes = []
        for d in detections:
            s = self.silhouette(frame, d["box"])
            if s is None:
                w, h = d["box"][2], d["box"][3]
                s = (max(w, h), min(w, h), w * h)
            shapes.append(s)
        alerts += self._odd_shapes(detections, shapes, now)
        alerts += self._lost(detections, frame, now)
        return alerts

    @staticmethod
    def occupied(frame, box: list[float], min_share: float = 0.25) -> bool:
        """Something unlike the floor still lies in `box`: at least `min_share` of its pixels differ
        from the frame's median colour (the floor, since the figures cover a small part of it)."""
        import numpy as np

        fh, fw = frame.shape[:2]
        x, y, w, h = (int(round(v)) for v in box)
        crop = frame[max(0, y):min(fh, y + h), max(0, x):min(fw, x + w)]
        if crop.size == 0:
            return False
        floor = np.median(frame[::8, ::8].reshape(-1, frame.shape[2] if frame.ndim == 3 else 1), axis=0)
        diff = np.abs(crop.astype(np.int16) - floor.astype(np.int16))
        diff = diff.max(axis=2) if diff.ndim == 3 else diff
        return float((diff > 40).mean()) >= min_share

    def _key(self, d: dict) -> str:
        if d.get("track_id") is not None:
            return f"t{d['track_id']}"
        x, y, w, h = d["box"]
        return f"p{int((x + w / 2) // 80)}_{int((y + h / 2) // 80)}"

    def _odd_shapes(self, dets: list[dict], shapes: list[tuple], now: float) -> list[dict]:
        out, odd_now = [], set()
        if len(dets) >= self.min_reference + 1:
            for i, (d, (_, short, area)) in enumerate(zip(dets, shapes)):
                others = [s for j, s in enumerate(shapes) if j != i]
                ref_short = statistics.median(s[1] for s in others)
                ref_area = statistics.median(s[2] for s in others)
                r_short = short / max(1e-6, ref_short)
                r_area = area / max(1e-6, ref_area)
                odd = (r_short >= self.shape_ratio or r_short <= 1 / self.shape_ratio
                       or r_area >= self.area_ratio or r_area <= 1 / self.area_ratio)
                if not odd or self._touching(d, dets):
                    continue                # two touching figures can make one odd box: huddling, not a fall
                k = self._key(d)
                odd_now.add(k)
                since = self._odd_since.setdefault(k, now)
                if now - since >= self.sustain_s and self._can_alert(k, now):
                    dev = max(abs(math.log(r_short)), abs(math.log(r_area)))
                    out.append(self._alert(d, "shape", min(0.95, 0.6 + 0.3 * dev),
                                           {"short_ratio": round(r_short, 2), "area_ratio": round(r_area, 2)}))
        for k in list(self._odd_since):
            if k not in odd_now:
                del self._odd_since[k]
        return out

    def _lost(self, dets: list[dict], frame, now: float) -> list[dict]:
        visible = {d["track_id"] for d in dets if d.get("track_id") is not None}
        for d in dets:
            if d.get("track_id") is not None:
                self._tracks[d["track_id"]] = _Track(list(d["box"]), now)
        for tid in [t for t, tr in self._tracks.items() if now - tr.last_seen > self.lost_memory_s]:
            del self._tracks[tid]
        if len(dets) >= self.expected_birds:
            self._short_since = None
            return []
        if self._short_since is None:
            self._short_since = now
        if now - self._short_since < self.lost_sustain_s:
            return []
        centres = [(d["box"][0] + d["box"][2] / 2, d["box"][1] + d["box"][3] / 2) for d in dets]
        out = []
        for tid, tr in self._tracks.items():
            if tid in visible:
                continue
            x, y, w, h = tr.box
            cx, cy = x + w / 2, y + h / 2
            if any(math.hypot(cx - ox, cy - oy) < math.hypot(w, h) for ox, oy in centres):
                continue                    # another bird stands there now: merged or moved, not down
            if frame is None or not self.occupied(frame, tr.box):
                continue                    # the spot is empty floor: the figure was picked up, not knocked over
            k = f"t{tid}"
            if self._can_alert(k, now):
                out.append(self._alert({"box": tr.box, "track_id": tid}, "lost", 0.6,
                                       {"missing_s": round(now - tr.last_seen, 1)}))
        return out

    @staticmethod
    def _touching(d: dict, dets: list[dict]) -> bool:
        """True when another box's centre is within 0.6 x (sum of the two box diagonals)."""
        x, y, w, h = d["box"]
        cx, cy, diag = x + w / 2, y + h / 2, math.hypot(w, h)
        for o in dets:
            if o is d:
                continue
            ox, oy, ow, oh = o["box"]
            if math.hypot(cx - ox - ow / 2, cy - oy - oh / 2) < 0.6 * (diag + math.hypot(ow, oh)):
                return True
        return False

    def _can_alert(self, key: str, now: float) -> bool:
        if now - self._last_alert.get(key, -1e18) < self.cooldown_s:
            return False
        self._last_alert[key] = now
        return True

    @staticmethod
    def _alert(d: dict, signal: str, confidence: float, evidence: dict) -> dict:
        return {"track_id": d.get("track_id"), "bird_box": [round(float(v), 1) for v in d["box"]],
                "type": "fallen", "confidence": round(confidence, 3), "clip_url": None,
                "snapshot_url": None, "_signal": signal, "_evidence": evidence}
