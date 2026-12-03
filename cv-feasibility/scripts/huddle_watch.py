"""Huddle check on the camera side, for the live view: the same index the edge computes.

The edge (edge/spg/agent/vision_ingest.py) turns each vision report into a huddling index:
1 - median(distance from each chicken to its nearest neighbour) / (comfort_nn_frac * frame diagonal),
clipped to 0..1. Its behaviour layer (l3.py) calls the flock huddled once the index stays at or above
`huddling_on` for `huddling_sustain_s`, and only when the bird count is within `count_tolerance` of the
flock. This class repeats that here, with the demo values of config/demo.yaml, so the jury sees on the
camera picture what the edge decides on.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass


def huddling_index(dets: list[dict], fw: int, fh: int, comfort_nn_frac: float) -> float | None:
    """The edge's huddling index for these detections (None with fewer than 2)."""
    pts = [(d["box"][0] + d["box"][2] / 2, d["box"][1] + d["box"][3] / 2) for d in dets]
    if len(pts) < 2:
        return None
    nearest = [min(math.hypot(p[0] - q[0], p[1] - q[1]) for j, q in enumerate(pts) if j != i)
               for i, p in enumerate(pts)]
    comfort = comfort_nn_frac * math.hypot(fw, fh)
    return round(max(0.0, min(1.0, 1.0 - statistics.median(nearest) / comfort)), 3)


@dataclass
class HuddleWatch:
    expected: int = 14
    comfort_nn_frac: float = 0.12   # config/demo.yaml agent.vision.comfort_nn_frac
    on: float = 0.48                # agent.l3.huddling_on
    sustain_s: float = 10.0         # agent.l3.huddling_sustain_s (on), agent.l3.sustain_s (off)
    count_tolerance: int = 2        # agent.vision.count_tolerance
    index: float | None = None
    huddled: bool = False
    _since: float | None = None     # when the index last crossed to the other side

    def update(self, dets: list[dict], fw: int, fh: int, now: float, image_ok: bool = True) -> None:
        """While a hand is in view or the count is off, nothing changes (the edge ignores that report)."""
        if not image_ok or abs(len(dets) - self.expected) > self.count_tolerance:
            self._since = None
            return
        self.index = huddling_index(dets, fw, fh, self.comfort_nn_frac)
        above = self.index is not None and self.index >= self.on
        if above == self.huddled:
            self._since = None
        elif self._since is None:
            self._since = now
        elif now - self._since >= self.sustain_s:
            self.huddled, self._since = above, None

    def pending_s(self, now: float) -> float | None:
        """Seconds the index has been on the other side, while the state has not switched yet."""
        return None if self._since is None else now - self._since

    def label(self, now: float) -> str:
        if self.index is None:
            return ""
        p = self.pending_s(now)
        if p is not None:
            word = "huddling" if not self.huddled else "spreading"
            return f"{word}? {p:.0f}/{self.sustain_s:.0f}s {self.index:.2f}"
        return f"{'HUDDLE' if self.huddled else 'spread'} {self.index:.2f}"
