"""Is the camera still seeing the pen? Covered, dusty (blurred) or frozen lens, from the picture alone.

    lens = LensWatch()
    state = lens.update(gray_frame, now)      # None while the view is fine, else "covered" | "dusty" | "frozen"

* covered: the picture is nearly black (a hand, a cap, a bag, lights off): mean brightness < dark_level.
* dusty:   the picture lost its detail: sharpness (variance of the Laplacian) below `blur_ratio` of the
           sharpness learned in the first `learn_s` seconds of a good view. Dust, a smear, a steamed-up
           lens or tape all look like this. The pen, its edges and the printed figures are sharp, so a
           clean lens stays well above the threshold.
* frozen:  the frames stopped changing at all (the camera stream is stuck): mean absolute difference
           below `frozen_diff` for the whole window. A still pen still has sensor noise, a frozen stream none.

A state must last `after_s` before it is reported, and the view must be good for `clear_s` before it is
cleared: a hand placing a chick never trips it. Calibrated for the printed-figures demo box (2026-12-10);
on a real farm the thresholds come from the first day of footage.
"""
from __future__ import annotations

REASONS = {"covered": "camera covered or no light", "dusty": "lens dusty or blurred", "frozen": "camera picture frozen"}


class LensWatch:
    def __init__(self, after_s: float = 8.0, clear_s: float = 3.0, dark_level: float = 25.0,
                 blur_ratio: float = 0.3, frozen_diff: float = 0.05, learn_s: float = 20.0, width: int = 320):
        self.after_s, self.clear_s = after_s, clear_s
        self.dark_level, self.blur_ratio, self.frozen_diff = dark_level, blur_ratio, frozen_diff
        self.learn_s, self.width = learn_s, width
        self.ref_sharp: float | None = None
        self._learn: list[float] = []
        self._learn_t0: float | None = None
        self._prev = None
        self._bad: str | None = None             # what the current frames look like
        self._bad_since: float | None = None
        self._good_since: float | None = None
        self.state: str | None = None            # what is reported
        self.sharpness = self.brightness = 0.0

    def _measure(self, gray):
        import cv2

        h, w = gray.shape[:2]
        if w > self.width:
            gray = cv2.resize(gray, (self.width, int(h * self.width / w)), interpolation=cv2.INTER_AREA)
        self.brightness = float(gray.mean())
        self.sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        diff = None if self._prev is None or self._prev.shape != gray.shape else float(cv2.absdiff(self._prev, gray).mean())
        self._prev = gray
        return diff

    def classify(self, gray, now: float) -> str | None:
        """What this frame looks like, before the time rules."""
        diff = self._measure(gray)
        if self.brightness < self.dark_level:
            return "covered"
        if self.ref_sharp is None:                       # learning the clean view
            self._learn_t0 = self._learn_t0 if self._learn_t0 is not None else now
            self._learn.append(self.sharpness)
            if now - self._learn_t0 >= self.learn_s and len(self._learn) >= 5:
                s = sorted(self._learn)
                self.ref_sharp = s[len(s) // 2]
        elif self.sharpness < self.blur_ratio * self.ref_sharp:
            return "dusty"
        if diff is not None and diff < self.frozen_diff:
            return "frozen"
        return None

    def update(self, gray, now: float) -> str | None:
        bad = self.classify(gray, now)
        if bad:
            self._good_since = None
            # timed from the first bad frame of any kind: a hand over the lens sits near the dark
            # level and flickers covered/dusty, which restarted the clock and took ~15 s, not 8
            if self._bad_since is None:
                self._bad_since = now
            self._bad = bad
            if self.state is None and now - self._bad_since >= self.after_s:
                self.state = bad              # kept until the view is good again (no covered/dusty flapping)
        else:
            self._bad = self._bad_since = None
            self._good_since = self._good_since if self._good_since is not None else now
            if self.state and now - self._good_since >= self.clear_s:
                self.state = None
        return self.state

    def quality(self) -> dict:
        """The vision message's image_quality while the lens state is bad (else None: use the usual check)."""
        return {"ok": False, "reason": self.state} if self.state else None
