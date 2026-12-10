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

3. **Isolated** (on when `isolation_ratio` is set): the bird stands far from all the others while
   they keep close together: its nearest neighbour is `isolation_ratio` times further than the
   others' and at least `isolation_min_gap` figure sizes away. A bird that keeps apart is a classic
   sign of sickness. Alone, it is reported as "isolated" after `isolation_sustain_s`. Together with
   even a mild change of silhouette (`combo_ratio`), it is reported as "fallen" after only
   `combo_sustain_s`: the demo's "one chicken taken away and flipped".

The alert type is "fallen" for 1 and 2 (`signal` says which). This is a demo rule calibrated on
printed figures, not a validated detector of sick or dead birds. `flagged` holds what is red now.

A detection may carry `_shape` (long, short, area of its own silhouette) and `_ref` (short side and
area of one standing figure), as figure_detector.py gives them; they replace the measurement below
and the flock median.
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
    isolation_ratio: float | None = None   # None: no isolation signal
    isolation_min_gap: float = 2.5         # figure sizes
    isolation_sustain_s: float = 6.0
    combo_ratio: float = 1.2
    combo_sustain_s: float = 2.0
    tilt_deg: float | None = None          # figures detector on a tilted camera: lying across the image
    # A print standing side-on to an angled camera looks as wide and as tilted as one lying down
    # (measured on the Pi: x1.47 / 72 deg vs x1.78 lying). With this on, an odd shape is "fallen" only
    # away from the flock, which is how the demo shows it: take one out, lay it down.
    shape_needs_isolation: bool = False
    isolation_alone_ratio: float | None = None   # stricter ratio for the "isolated" alert alone; None = same
    # Figures detector: a print on its back is a compact, wide blob from above (elongation 1.21-1.38,
    # short side x1.48-1.78), unlike any standing print (>= 1.55, facing or side-on). That is "fallen"
    # wherever it lies, in the flock or touching another figure. (max elongation, min short ratio)
    flip_compact: tuple[float, float] | None = None
    # Pose classifier (pose_classifier.py): when set, a detection's "_flip_p" (its smoothed probability of
    # lying on its back) is the only odd-shape signal. Every pose on the base, side-on or turned, is
    # normal; the shape, tilt and isolation rules above are off. Flagged at or above this probability.
    flip_p_threshold: float | None = None
    flip_sustain_s: float | None = None                 # pose classifier: hold before red (None = combo_sustain_s)
    rearm_s: float = 5.0                                 # pose classifier: normal this long before a new alert
    # Pose classifier: a single-figure blob this much bigger than the median single figure of the same
    # frame is two touching figures the detector could not split (stale size reference after the camera
    # moved): the classifier sees an odd crop there, so no "flipped" verdict for it.
    merged_area_ratio: float = 1.8      # on its back a print is up to ~1.6x wider; two merged ~2x
    flagged: dict = field(default_factory=dict)          # key -> alert, sustained now (for drawing)
    _episode_sent: set = field(default_factory=set)      # keys whose current flip was already sent
    _normal_since: dict = field(default_factory=dict)
    _iso_since: dict = field(default_factory=dict)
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
            self._iso_since.clear()
            self.flagged.clear()
            self._short_since = None
            return alerts
        shapes = []
        for d in detections:
            s = d.get("_shape") or self.silhouette(frame, d["box"])
            if s is None:
                w, h = d["box"][2], d["box"][3]
                s = (max(w, h), min(w, h), w * h)
            shapes.append(tuple(s))
        self.flagged = {}
        alerts += self._odd_shapes(detections, shapes, now)
        alerts += self._lost(detections, frame, now)
        return alerts

    def isolated(self, dets: list[dict], ratio: float | None = None) -> set[int]:
        """Indexes of the birds standing apart from a flock that keeps together."""
        ratio = ratio or self.isolation_ratio
        if not ratio or len(dets) < 3:
            return set()
        centres = [(d["box"][0] + d["box"][2] / 2, d["box"][1] + d["box"][3] / 2) for d in dets]
        size = statistics.median(math.sqrt(max(1.0, d["box"][2] * d["box"][3])) for d in dets)
        nn = [min(math.hypot(cx - ox, cy - oy) for j, (ox, oy) in enumerate(centres) if j != i)
              for i, (cx, cy) in enumerate(centres)]
        out = set()
        for i, d in enumerate(nn):
            others = statistics.median(x for j, x in enumerate(nn) if j != i)
            if d >= self.isolation_min_gap * size and d >= ratio * max(others, 0.5 * size):
                out.add(i)
        return out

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

    def _flipped_by_model(self, dets: list[dict], now: float) -> list[dict]:
        """The pose classifier's verdict, held `combo_sustain_s`: on its back = "fallen", wherever it is.
        One alert per episode: a chicken that stays flipped is not re-sent every `cooldown_s`; it can
        alert again once it has looked normal for `rearm_s` (stood back up, then flipped again)."""
        out, odd_now = [], set()
        # figures detector: a figure standing on its own has conf 0.9; a box cut out of a huddle (several
        # touching figures split by k-means) has 0.7 and crops parts of its neighbours, which the
        # classifier reads as flipped (seen on the Pi, 2026-12-04). Only figures on their own are judged.
        def piece(d: dict) -> bool:
            return d.get("conf", d.get("confidence", 1.0)) < 0.85

        singles = sorted(d["_shape"][2] for d in dets if d.get("_shape") and not piece(d))
        median = singles[len(singles) // 2] if len(singles) >= 3 else None
        for d in dets:
            p = d.get("_flip_p")
            if p is None or p < self.flip_p_threshold or piece(d):
                continue
            if median and d.get("_shape") and d["_shape"][2] > self.merged_area_ratio * median:
                continue                                 # two figures in one box, not one on its back
            k = self._key(d)
            odd_now.add(k)
            self._normal_since.pop(k, None)
            since = self._odd_since.setdefault(k, now)
            hold = self.combo_sustain_s if self.flip_sustain_s is None else self.flip_sustain_s
            if now - since >= hold:
                a = self._alert(d, "flipped", round(min(0.99, p), 2), {"flip_p": round(p, 2)})
                self.flagged[k] = a
                if k not in self._episode_sent:
                    self._episode_sent.add(k)
                    out.append(a)
        for k in list(self._odd_since):
            if k not in odd_now:
                del self._odd_since[k]
        for k in list(self._episode_sent):
            if k not in odd_now and now - self._normal_since.setdefault(k, now) >= self.rearm_s:
                self._episode_sent.discard(k)
                del self._normal_since[k]
        return out

    def _odd_shapes(self, dets: list[dict], shapes: list[tuple], now: float) -> list[dict]:
        if self.flip_p_threshold is not None:
            return self._flipped_by_model(dets, now)
        out, odd_now, iso_now = [], set(), set()
        apart = self.isolated(dets)
        # "isolated" on its own (a standing bird apart) asks for a clearer gap than "isolated and
        # fallen": a spread flock has a figure or two a little apart, which is not news
        alone = self.isolated(dets, self.isolation_alone_ratio) if self.isolation_alone_ratio else apart
        for i, (d, (_, short, area)) in enumerate(zip(dets, shapes)):
            k = self._key(d)
            r_short = r_area = None
            if d.get("_ref"):
                ref_short, ref_area = d["_ref"]
            elif len(dets) >= self.min_reference + 1:
                others = [s for j, s in enumerate(shapes) if j != i]
                ref_short = statistics.median(s[1] for s in others)
                ref_area = statistics.median(s[2] for s in others)
            else:
                ref_short = ref_area = None
            if ref_short and ref_area:
                r_short = max(1e-6, short) / max(1e-6, ref_short)
                r_area = max(1e-6, area) / max(1e-6, ref_area)
            dev = max(abs(math.log(r_short)), abs(math.log(r_area))) if r_short else 0.0
            odd = r_short is not None and (r_short >= self.shape_ratio or r_short <= 1 / self.shape_ratio
                                           or r_area >= self.area_ratio or r_area <= 1 / self.area_ratio)
            tilted = bool(self.tilt_deg) and (d.get("_tilt") or 0.0) >= self.tilt_deg
            odd = (odd or tilted) and not self._touching(d, dets)   # touching figures make odd blobs: huddling
            if self.shape_needs_isolation:
                odd = odd and i in apart
            compact = (self.flip_compact is not None and r_short is not None and d.get("_elong") is not None
                       and d["_elong"] < self.flip_compact[0] and r_short >= self.flip_compact[1])
            odd = odd or compact
            soft = i in apart and dev >= math.log(self.combo_ratio)
            evidence = {"short_ratio": None if r_short is None else round(r_short, 2),
                        "area_ratio": None if r_area is None else round(r_area, 2), "isolated": i in apart,
                        "tilt": d.get("_tilt"), "elong": d.get("_elong")}
            if odd or soft:
                odd_now.add(k)
                since = self._odd_since.setdefault(k, now)
                need = self.combo_sustain_s if (soft or compact) else self.sustain_s
                if now - since >= need:
                    a = self._alert(d, "isolated+shape" if soft else ("flipped" if compact else "shape"),
                                    min(0.95, 0.6 + 0.3 * dev + (0.1 if soft else 0.0)), evidence)
                    self.flagged[k] = a
                    if self._can_alert(k, now):
                        out.append(a)
            elif i in alone:
                iso_now.add(k)
                since = self._iso_since.setdefault(k, now)
                if now - since >= self.isolation_sustain_s:
                    a = self._alert(d, "isolated", 0.7, evidence, kind="isolated")
                    self.flagged[k] = a
                    if self._can_alert(k, now):
                        out.append(a)
        for k in list(self._odd_since):
            if k not in odd_now:
                del self._odd_since[k]
        for k in list(self._iso_since):
            if k not in iso_now:
                del self._iso_since[k]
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
        """True when another box's centre is within 0.6 x (sum of the two box diagonals). The figures
        detector's boxes are tight silhouettes, so for them it means the boxes meet (a gap under 15 %
        of the smaller figure): on a spread-out pen the old rule excused a fallen figure 1.5 figures
        away from its neighbour."""
        x, y, w, h = d["box"]
        cx, cy, diag = x + w / 2, y + h / 2, math.hypot(w, h)
        tight = "_shape" in d
        for o in dets:
            if o is d:
                continue
            ox, oy, ow, oh = o["box"]
            if tight:
                gap = max(ox - (x + w), x - (ox + ow), oy - (y + h), y - (oy + oh))
                if gap < 0.15 * min(math.sqrt(w * h), math.sqrt(ow * oh)):
                    return True
            elif math.hypot(cx - ox - ow / 2, cy - oy - oh / 2) < 0.6 * (diag + math.hypot(ow, oh)):
                return True
        return False

    def _can_alert(self, key: str, now: float) -> bool:
        if now - self._last_alert.get(key, -1e18) < self.cooldown_s:
            return False
        self._last_alert[key] = now
        return True

    @staticmethod
    def _alert(d: dict, signal: str, confidence: float, evidence: dict, kind: str = "fallen") -> dict:
        return {"track_id": d.get("track_id"), "bird_box": [round(float(v), 1) for v in d["box"]],
                "type": kind, "confidence": round(confidence, 3), "clip_url": None,
                "snapshot_url": None, "_signal": signal, "_evidence": evidence}
