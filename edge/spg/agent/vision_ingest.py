"""Vision contract v1 -> behaviour indices (docs/vision-contract.md).

Vision sends raw per-zone data. The indices are computed here, and suppressed when the data is
stale, the image is bad, or the bird count does not match the flock: the agent then runs on sensors only.
An index is None when it cannot be computed. None means "no evidence", never zero.
"""
from __future__ import annotations

import logging
import math
import statistics

from ..schemas import errors
from ..timeutil import parse_iso

log = logging.getLogger(__name__)

INDICES = ("huddling_index", "at_walls_ratio", "panting_score", "activity_index")


def _clip01(x: float) -> float:
    return max(0.0, min(1.0, x))


class VisionIngest:
    def __init__(self, vision_cfg: dict, stale_s: float, expected_birds: int | None):
        self.c, self.stale_s, self.expected = vision_cfg, float(stale_s), expected_birds
        self.latest: dict | None = None
        self.rejected = 0

    def update(self, msg: dict, now: float) -> bool:
        """Keeps a message that respects the contract. Returns False for one that does not."""
        problems = errors("vision", msg)
        if problems:
            self.rejected += 1
            log.warning("vision message rejected: %s", problems[0])
            return False
        self.latest = msg
        return True

    def _blank(self, status: str, **extra) -> dict:
        return {"status": status, **{k: None for k in INDICES}, **extra}

    def snapshot(self, now: float) -> dict:
        m = self.latest
        if m is None:
            return self._blank("no_data")
        ts = parse_iso(m["ts"])
        age = now - ts
        info = {"ts": m["ts"], "age_s": round(age, 1), "bird_count": m["bird_count"]}
        if abs(age) > self.stale_s:
            return self._blank("stale", **info)
        if not m["image_quality"]["ok"]:
            return self._blank("bad_quality", reason=m["image_quality"].get("reason"), **info)
        if self.expected is not None and abs(m["bird_count"] - self.expected) > self.c["count_tolerance"]:
            return self._blank("count_mismatch", **info)
        huddling, at_walls = self._spatial(m)
        activity = m.get("activity")
        return {"status": "ok", **info, "huddling_index": huddling, "at_walls_ratio": at_walls,
                "panting_score": m.get("panting_fraction"),
                "activity_index": None if activity is None else round(_clip01(activity / self.c["activity_full_scale"]), 3)}

    def _spatial(self, m: dict) -> tuple[float | None, float | None]:
        det, frame = m.get("detections"), m.get("frame_wh")
        if not det or not frame:
            return None, None
        w, h = frame
        points = [(d["box"][0] + d["box"][2] / 2, d["box"][1] + d["box"][3] / 2) for d in det]
        x0, y0, x1, y1 = (a * b for a, b in zip(self.c["pen_roi_frac"], (w, h, w, h)))
        margin = self.c["wall_margin_frac"] * w
        near = sum(1 for x, y in points if min(x - x0, x1 - x, y - y0, y1 - y) <= margin)
        at_walls = round(near / len(points), 3)
        if len(points) < 2:
            return None, at_walls
        nearest = [min(math.hypot(p[0] - q[0], p[1] - q[1]) for j, q in enumerate(points) if j != i)
                   for i, p in enumerate(points)]
        comfort = self.c["comfort_nn_frac"] * math.hypot(w, h)
        return round(_clip01(1.0 - statistics.median(nearest) / comfort), 3), at_walls
