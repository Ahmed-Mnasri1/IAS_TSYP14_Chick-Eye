"""Detector for the jury exhibit: the 3D-printed chickens, found by their colour against the pen floor.

The YOLO models in cv-feasibility/model were trained on real broilers in barns. They do not see
plastic prints reliably, so the exhibit uses this detector instead. It needs no training, runs at
full frame rate on the Pi, and gives the rest of the chain (tracking, huddling index, fallen and
isolated watch, MQTT contract v1, app alerts) exactly what YOLO would give it.

How it works, per frame:

1. The pen floor is the dominant colour of the region of interest (ROI). Every pixel is scored by
   its distance to that colour in CIE Lab, with brightness down-weighted so shadows do not count.
   With `background=` (a photo of the empty pen) the distance is to that photo, pixel by pixel.
2. Otsu's threshold on that distance (never below `min_thresh`) gives a mask of the figures,
   cleaned by a morphological opening and closing.
3. Each blob is one figure or a group of touching figures. The area of one figure is learned while
   the figures stand apart (`ref_area`); a blob of about k times that area holds k figures, and the
   flock size (`expected`) settles the rounding. A blob holding several figures is split with
   k-means on its pixels, so a huddle of five still gives five boxes close together.
4. A blob touching the ROI border is ignored. When it is large and much of it lies on the mat (its
   outline is found in the frame: largest floor-coloured region), it is a hand or an arm and
   `occluded` is set; off the mat, it is the wall or boxes beside the pen.

Each detection carries `_shape` (long side, short side, area of the single figure's blob) and `_ref`
(the learned short side and area of one standing figure). posture_watch.py uses them: a figure laid
on its side shows a much deeper and larger silhouette than a standing one.

`CentroidTracker` gives each figure a stable id from frame to frame.

Rehearse with: python scripts/demo_calibrate.py figures 0 --save calib.jpg
This is a demo detector for printed figures on a contrasting floor, not a bird detector.
"""
from __future__ import annotations

import json
import math
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class FigureDetector:
    expected: int = 5
    roi: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)   # x0, y0, x1, y1 as frame fractions
    l_weight: float = 0.35          # brightness counts this much against colour (shadows are darker floor)
    min_thresh: float = 14.0        # Lab distance below this is always floor
    thresh: float | None = None     # fixed threshold instead of Otsu
    work_width: int = 640           # the mask is computed at this width
    min_area_frac: float = 0.0004   # blobs under this share of the ROI are noise (before a figure is learned)
    background: Any = None          # BGR photo of the empty pen (same camera and framing), optional
    calib_path: str | None = None   # where the learned figure size is kept between runs
    ref_area: float | None = None   # one standing figure, full-frame px^2
    ref_short: float | None = None  # its short side, full-frame px
    ref_color: Any = None           # the figures' mean Lab colour (brightness weighted), learned with the size
    color_tol: float = 30.0         # a blob further than this from ref_color is not a figure (a pen, a cable);
                                    # 22 rejected lit figures when the mat's lighting is uneven (2026-12-11)
    # perspective: a tilted camera sees near figures larger. sqrt(standing area) = a + b * y (frame px),
    # learned with the size; every area and short side is scaled to the ROI's middle row before use
    persp: Any = None               # (a, b) or None (camera straight down, or not learned yet)
    # the mat's outline, found in the frame itself (largest floor-coloured region, convex hull) and
    # refreshed every mat_every frames. It only decides what a large blob at the ROI border is: a hand
    # when much of it lies on the mat, a wall, boxes or a clip beside the mat otherwise. It never hides
    # pixels: lighting across the mat makes the outline cut corners, and a chicken there must stay seen
    mat_outline: bool = True
    mat_thresh: float = 10.0        # Lab distance to the floor colour still counted as mat
    mat_every: int = 100            # frames between refreshes of the outline (5x that while a hand is in)
    occluded: bool = False
    last_mask: Any = None
    mat: Any = None                 # work-size mask of the mat (255 inside), or None
    _mat_age: int = 0
    _bg_lab: Any = None
    _last_lab: Any = None
    _learn_n: int = 0
    _y_mid: float = 0.0

    def __post_init__(self) -> None:
        if self.calib_path and Path(self.calib_path).is_file():
            try:
                c = json.loads(Path(self.calib_path).read_text())
                self.ref_area, self.ref_short = float(c["ref_area"]), float(c["ref_short"])
                self.ref_color = c.get("ref_color")
                self.persp = c.get("persp")
                self._learn_n = 30            # trusted: adapt slowly
            except (ValueError, KeyError, TypeError):
                pass

    # ------------------------------------------------------------------ mask
    def _lab(self, bgr):
        import cv2
        import numpy as np

        lab = cv2.cvtColor(cv2.GaussianBlur(bgr, (5, 5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
        lab[..., 0] *= math.sqrt(self.l_weight)
        return lab

    def _roi_px(self, fw: int, fh: int) -> tuple[int, int, int, int]:
        x0, y0, x1, y1 = self.roi
        return int(x0 * fw), int(y0 * fh), max(int(x0 * fw) + 8, int(x1 * fw)), max(int(y0 * fh) + 8, int(y1 * fh))

    def mask(self, frame):
        """(mask at work size, scale work->frame, ROI x0, ROI y0)."""
        import cv2
        import numpy as np

        fh, fw = frame.shape[:2]
        x0, y0, x1, y1 = self._roi_px(fw, fh)
        crop = frame[y0:y1, x0:x1]
        scale = min(1.0, self.work_width / crop.shape[1])
        small = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else crop
        lab = self._lab(small)
        if self.background is not None:
            if self._bg_lab is None or self._bg_lab.shape != lab.shape:
                bg = self.background[y0:y1, x0:x1]
                bg = cv2.resize(bg, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_AREA)
                self._bg_lab = self._lab(bg)
            dist = np.linalg.norm(lab - self._bg_lab, axis=2)
        else:
            floor = np.median(lab[::4, ::4].reshape(-1, 3), axis=0)
            dist = np.linalg.norm(lab - floor, axis=2)
        d8 = np.clip(dist * 2.0, 0, 255).astype(np.uint8)       # 0.5 Lab unit per level
        if self.thresh is not None:
            t = self.thresh
        else:
            otsu, _ = cv2.threshold(d8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            t = max(self.min_thresh, otsu / 2.0)
        m = (dist > t).astype(np.uint8) * 255
        k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k3, iterations=1)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k5, iterations=2)
        if self.mat_outline:
            self._mat_age += 1
            # not while a hand is in, unless that lasts: after the camera moves, the old outline
            # could keep saying "hand" forever
            due = self._mat_age >= (5 * self.mat_every if self.occluded else self.mat_every)
            if self.mat is None or self.mat.shape != m.shape or due:
                self._find_mat(lab)
        self.last_mask, self._last_lab = m, lab
        return m, 1.0 / scale, x0, y0

    def _find_mat(self, lab) -> None:
        """The mat: the largest floor-coloured region, filled to its convex hull (the figures on it are
        holes) and pulled in a little from its fuzzy edge. None when no clear mat is seen."""
        import cv2
        import numpy as np

        self._mat_age = 0
        floor = np.median(lab[::4, ::4].reshape(-1, 3), axis=0)
        like = (np.linalg.norm(lab - floor, axis=2) < self.mat_thresh).astype(np.uint8) * 255
        like = cv2.morphologyEx(like, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        like = cv2.morphologyEx(like, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)),
                                iterations=1)   # light: a heavier close pulls thin strips of wall in
        n, lbl, st, _ = cv2.connectedComponentsWithStats(like)
        if n < 2:
            self.mat = None
            return
        big = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        if st[big, cv2.CC_STAT_AREA] < 0.2 * like.size:      # no dominant floor: keep the whole ROI
            self.mat = None
            return
        comp = (lbl == big).astype(np.uint8) * 255
        hull = cv2.convexHull(cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0][0])
        mat = np.zeros_like(like)
        cv2.fillPoly(mat, [hull], 255)
        k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        mat = cv2.erode(mat, k3, iterations=6)       # off the fuzzy edge, where a clip or wall can touch
        self.mat = mat

    def _on_mat(self, m, c, box) -> tuple[float, float]:
        """(mask pixels of blob c, those of them on the mat): its own connected pixels, not the figures
        inside a hole it surrounds. All of them count as on the mat when no mat is known."""
        import cv2
        import numpy as np

        x, y, w, h = box
        _, lbl = cv2.connectedComponents(m[y:y + h, x:x + w])
        px, py = c[0, 0]
        blob = lbl == lbl[py - y, px - x]
        own = float(np.count_nonzero(blob))
        if self.mat is None:
            return own, own
        return own, float(np.count_nonzero(blob & (self.mat[y:y + h, x:x + w] > 0)))

    def mat_polygon(self, inv: float, ox: int, oy: int):
        """The mat's outline in frame pixels (for drawing), or None."""
        import cv2
        import numpy as np

        if self.mat is None:
            return None
        cs, _ = cv2.findContours(self.mat, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cs:
            return None
        return (max(cs, key=cv2.contourArea).astype(np.float32) * inv + [ox, oy]).astype(np.int32)

    # ------------------------------------------------------------------ detect
    def detect(self, frame) -> list[dict[str, Any]]:
        import cv2
        import numpy as np

        m, inv, ox, oy = self.mask(frame)
        mh, mw = m.shape
        # outer outlines only, but also those inside another blob's hole (figures on a mat that the
        # wall or boxes surround in the picture)
        found, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        contours = [c for c, h in zip(found, hier[0]) if h[3] < 0] if hier is not None else []
        area_px = inv * inv                                    # one mask pixel, in frame px^2
        ref_work = self.ref_area / area_px if self.ref_area else None
        min_area = max(self.min_area_frac * mh * mw, 0.35 * ref_work if ref_work else 0.0, 12.0)
        blobs, self.occluded = [], False
        for c in contours:
            a = float(cv2.contourArea(c))
            if a < min_area:
                continue
            x, y, w, h = cv2.boundingRect(c)
            if x <= 1 or y <= 1 or x + w >= mw - 1 or y + h >= mh - 1:
                # crosses the ROI edge: a hand or an arm coming in (mostly over the mat), or something
                # beside the pen (a wall, boxes, a clip: mostly off it)
                big = 2.5 * ref_work if ref_work else 0.03 * mh * mw
                if not self.occluded and a > big:
                    self.occluded = self._on_mat(m, c, (x, y, w, h))[1] > big
                continue
            if self.ref_color is not None and self._color_dist(c) > self.color_tol:
                continue
            blobs.append((c, a))
        if not ref_work and len(blobs) > self.expected:
            # figure size not learned yet: specks of floor texture and shadow are much smaller than
            # the figures, which are the `expected` largest blobs
            top = sorted((a for _, a in blobs), reverse=True)[:self.expected]
            floor_specks = 0.3 * top[len(top) // 2]
            blobs = [(c, a) for c, a in blobs if a >= floor_specks]
        if not blobs:
            return []

        # perspective: scale each blob to the ROI's middle row (the learned model, or a tentative fit
        # on this frame until then; Theil-Sen shrugs off a merged pair or a figure lying down, and
        # without it a tilted camera never sees figures of similar size, so nothing is ever learned)
        self._y_mid = oy + mh * inv / 2
        ys = [oy + (cv2.boundingRect(c)[1] + cv2.boundingRect(c)[3] / 2) * inv for c, _ in blobs]
        persp = self.persp
        if persp is None and not self.occluded and len(blobs) >= 5:
            persp = self._fit_persp(ys, [math.sqrt(a * area_px) for _, a in blobs])
        fs = [self._factor(persp, y) for y in ys]
        blobs = [(c, a * f * f) for (c, a), f in zip(blobs, fs)]

        areas = [a for _, a in blobs]
        self._learn(blobs, area_px, inv, fs, persp)
        ref = self.ref_area / area_px if self.ref_area else sorted(areas)[len(areas) // 2]
        counts = self._allocate([a / max(ref, 1e-6) for a in areas])

        dets: list[dict[str, Any]] = []
        ref_info = [round(self.ref_short, 1), round(self.ref_area, 1)] if self.ref_area and self.ref_short else None
        for (c, a), k, f in zip(blobs, counts, fs):
            if k <= 1:
                x, y, w, h = cv2.boundingRect(c)
                (_, _), (s1, s2), _ = cv2.minAreaRect(c)
                d = {"box": [ox + x * inv, oy + y * inv, w * inv, h * inv], "confidence": 0.9,
                     "_shape": (max(s1, s2) * inv * f, min(s1, s2) * inv * f, a * area_px),
                     "_tilt": self._tilt(c), "_elong": self._elong(c)}
                if ref_info:
                    d["_ref"] = ref_info
                dets.append(d)
                continue
            blob = np.zeros((mh, mw), np.uint8)
            cv2.drawContours(blob, [c], -1, 255, -1)
            ys, xs = np.nonzero(blob)
            pts = np.stack([xs, ys], axis=1).astype(np.float32)
            step = max(1, len(pts) // 3000)
            sample = pts[::step]
            cv2.setRNGSeed(7)
            _, _, centres = cv2.kmeans(sample, k, None,
                                       (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5), 3,
                                       cv2.KMEANS_PP_CENTERS)
            lab = np.argmin(((pts[:, None, :] - centres[None, :, :]) ** 2).sum(axis=2), axis=1)
            for j in range(k):
                p = pts[lab == j]
                if len(p) < 4:
                    continue
                lo, hi = np.percentile(p, 3, axis=0), np.percentile(p, 97, axis=0)
                dets.append({"box": [ox + float(lo[0]) * inv, oy + float(lo[1]) * inv,
                                     float(hi[0] - lo[0] + 1) * inv, float(hi[1] - lo[1] + 1) * inv],
                             "confidence": 0.7})
        return [{**d, "box": [round(v, 1) for v in d["box"]]} for d in dets]

    def _blob_color(self, c):
        import cv2
        import numpy as np

        m = np.zeros(self._last_lab.shape[:2], np.uint8)
        cv2.drawContours(m, [c], -1, 255, -1)
        return np.array(cv2.mean(self._last_lab, mask=m)[:3])

    def _color_dist(self, c) -> float:
        import numpy as np

        return float(np.linalg.norm(self._blob_color(c) - np.asarray(self.ref_color)))

    @staticmethod
    def _elong(c) -> float:
        """Long / short axis of the blob (second moments). Measured on the Pi: a print on its back or
        upside down is compact, 1.21-1.38; standing it is 1.55-1.85 side-on and 1.98-2.43 facing."""
        import cv2

        mu = cv2.moments(c)
        a, b, c11 = mu["mu20"], mu["mu02"], mu["mu11"]
        root = math.sqrt(max(0.0, ((a - b) / 2) ** 2 + c11 ** 2))
        lo, hi = (a + b) / 2 - root, (a + b) / 2 + root
        return round(math.sqrt(hi / lo), 2) if lo > 0 else 99.0

    @staticmethod
    def _tilt(c) -> float | None:
        """Degrees between the blob's long axis and the image vertical (moments). Seen by a tilted
        camera a standing figure is upright in the image (measured 1-7 deg on the Pi); one on its
        side lies across it (50-60 deg). None for a round blob, whose axis means nothing."""
        import cv2

        mu = cv2.moments(c)
        a, b, c11 = mu["mu20"], mu["mu02"], mu["mu11"]
        root = math.sqrt(max(0.0, ((a - b) / 2) ** 2 + c11 ** 2))
        lo, hi = (a + b) / 2 - root, (a + b) / 2 + root
        if lo <= 0 or hi / lo < 1.3 ** 2:
            return None
        ang = 0.5 * math.degrees(math.atan2(2 * c11, a - b))      # long axis vs horizontal
        return round(90.0 - abs(ang), 1)

    @staticmethod
    def _fit_persp(ys: list[float], roots: list[float]) -> list[float] | None:
        """Theil-Sen line root(area) = a + b * y: robust to a figure or two lying down."""
        slopes = [(roots[j] - roots[i]) / (ys[j] - ys[i])
                  for i in range(len(ys)) for j in range(i + 1, len(ys)) if abs(ys[j] - ys[i]) > 20]
        if len(slopes) < 3:
            return None
        b = statistics.median(slopes)
        a = statistics.median(r - b * y for r, y in zip(roots, ys))
        return [a, b]

    def _factor(self, persp, y: float) -> float:
        """Linear scale that brings a figure at row y to the ROI's middle row."""
        if not persp:
            return 1.0
        a, b = persp
        mid, here = a + b * self._y_mid, a + b * y
        if mid <= 0 or here <= 0:
            return 1.0
        return min(2.5, max(0.4, mid / here))

    def _learn(self, blobs, area_px: float, inv: float, fs: list[float], persp) -> None:
        """One figure's size, from frames where every figure stands apart (as many blobs as figures,
        similar areas once scaled for perspective). Kept in calib_path so a restart with huddled
        figures still splits them."""
        import cv2
        import numpy as np

        if self.occluded or len(blobs) != self.expected:
            return
        areas = sorted(a for _, a in blobs)
        if areas[-1] > 2.2 * areas[0]:
            return
        med_area = areas[len(areas) // 2] * area_px
        shorts = sorted(min(cv2.minAreaRect(c)[1]) * inv * f for (c, _), f in zip(blobs, fs))
        med_short = shorts[len(shorts) // 2]
        colors = np.array([self._blob_color(c) for c, _ in blobs])
        far = np.linalg.norm(colors - np.median(colors, axis=0), axis=1) > self.color_tol
        if far.sum() > 1:
            return                                   # not all the same print: something else is in view
        # one odd blob is tolerated (seen on the Pi: a figure in the mat's shadow, lightness 102 vs 135)
        med_color = np.median(colors[~far], axis=0)
        alpha = 1.0 if self._learn_n == 0 else (0.3 if self._learn_n < 10 else 0.05)
        self.ref_area = med_area if self.ref_area is None else (1 - alpha) * self.ref_area + alpha * med_area
        self.ref_short = med_short if self.ref_short is None else (1 - alpha) * self.ref_short + alpha * med_short
        self.ref_color = (med_color if self.ref_color is None
                          else (1 - alpha) * np.asarray(self.ref_color) + alpha * med_color).tolist()
        if persp is not None and self.persp is None and self._learn_n >= 4:
            self.persp = list(persp)                 # fixed after a few agreeing frames
        self._learn_n += 1
        if self.calib_path and (self._learn_n in (5, 30) or self._learn_n % 300 == 0):
            Path(self.calib_path).write_text(json.dumps({
                "ref_area": round(self.ref_area, 1), "ref_short": round(self.ref_short, 1),
                "ref_color": [round(v, 1) for v in self.ref_color],
                "persp": None if self.persp is None else [round(v, 4) for v in self.persp]}))

    def _allocate(self, ratios: list[float]) -> list[int]:
        """Figures per blob: the nearest whole number of figure areas, adjusted so the total is the
        flock size when the areas allow it (a figure picked up is not invented again)."""
        k = [max(1, round(r)) for r in ratios]

        def cost(r: float, n: int) -> float:
            return (r - n) ** 2

        while sum(k) > self.expected and any(n > 1 for n in k):
            i = min((i for i, n in enumerate(k) if n > 1),
                    key=lambda i: cost(ratios[i], k[i] - 1) - cost(ratios[i], k[i]))
            k[i] -= 1
        while sum(k) < self.expected:
            # a lone figure is split only when clearly double: one lying down is up to ~1.5x a standing
            # one, and splitting it would hide its shape from the fallen-bird rule (the pile gets it)
            ok = [i for i, r in enumerate(ratios) if r / (k[i] + 1) >= 0.55 and (k[i] > 1 or r >= 1.6)]
            if not ok:
                break
            i = min(ok, key=lambda i: cost(ratios[i], k[i] + 1) - cost(ratios[i], k[i]))
            k[i] += 1
        return k


@dataclass
class CentroidTracker:
    """Stable ids for a handful of figures: each detection takes the nearest track of the previous
    frames (closest pairs first), within `max_jump` x the figure size."""
    max_jump: float = 1.5
    max_missing: int = 20
    _tracks: dict = field(default_factory=dict)     # id -> [cx, cy, missing]
    _next: int = 1

    def update(self, dets: list[dict]) -> list[dict]:
        sizes = sorted(math.sqrt(d["box"][2] * d["box"][3]) for d in dets) or [40.0]
        gate = self.max_jump * sizes[len(sizes) // 2]
        centres = [(d["box"][0] + d["box"][2] / 2, d["box"][1] + d["box"][3] / 2) for d in dets]
        pairs = sorted((math.hypot(cx - t[0], cy - t[1]), i, tid)
                       for i, (cx, cy) in enumerate(centres) for tid, t in self._tracks.items())
        used_d, used_t, ids = set(), set(), [None] * len(dets)
        for dist, i, tid in pairs:
            if dist > gate * (1 + 0.5 * self._tracks[tid][2]):   # a track missed for a while may have moved further
                continue
            if i in used_d or tid in used_t:
                continue
            ids[i] = tid
            used_d.add(i)
            used_t.add(tid)
        for i, (cx, cy) in enumerate(centres):
            if ids[i] is None:
                ids[i] = self._next
                self._next += 1
            self._tracks[ids[i]] = [cx, cy, 0]
        for tid in list(self._tracks):
            if tid not in ids:
                self._tracks[tid][2] += 1
                if self._tracks[tid][2] > self.max_missing:
                    del self._tracks[tid]
        return [{**d, "track_id": tid} for d, tid in zip(dets, ids)]
