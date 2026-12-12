import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from lens_watch import LensWatch  # noqa: E402

RNG = np.random.default_rng(7)


def pen(noise=True):
    """A sharp pen: a light mat with dark figures (edges) plus sensor noise, 640x480 grey."""
    img = np.full((480, 640), 170, np.uint8)
    for i in range(14):
        x, y = 60 + (i % 7) * 80, 120 + (i // 7) * 160
        img[y:y + 50, x:x + 35] = 60
    if noise:
        img = np.clip(img.astype(np.int16) + RNG.integers(-3, 4, img.shape), 0, 255).astype(np.uint8)
    return img


def dusty():
    import cv2

    return cv2.GaussianBlur(pen(), (0, 0), 9)


def run(w, frames, t0, seconds, fps=5):
    out = None
    for k in range(int(seconds * fps)):
        out = w.update(frames() if callable(frames) else frames, t0 + k / fps)
    return out, t0 + seconds


def test_clean_view_is_never_flagged():
    w = LensWatch()
    state, _ = run(w, pen, 0, 60)
    assert state is None and w.ref_sharp > 0


def test_covered_lens_after_8_s_and_cleared_after_3_s():
    w = LensWatch()
    _, t = run(w, pen, 0, 25)
    state, t2 = run(w, np.full((480, 640), 8, np.uint8) + RNG.integers(0, 3, (480, 640)).astype(np.uint8), t, 7)
    assert state is None                    # a hand passing over is not a blocked camera
    state, t3 = run(w, lambda: np.full((480, 640), 8, np.uint8) + RNG.integers(0, 3, (480, 640)).astype(np.uint8), t2, 3)
    assert state == "covered"
    state, t4 = run(w, pen, t3, 2)
    assert state == "covered"
    state, _ = run(w, pen, t4, 2)
    assert state is None


def test_dusty_lens_is_flagged():
    w = LensWatch()
    _, t = run(w, pen, 0, 25)
    state, _ = run(w, dusty, t, 10)
    assert state == "dusty"
    assert w.quality() == {"ok": False, "reason": "dusty"}


def test_frozen_stream_is_flagged_but_a_still_pen_is_not():
    w = LensWatch()
    _, t = run(w, pen, 0, 25)              # still pen, live sensor noise
    frozen = pen()
    state, _ = run(w, frozen, t, 10)       # the very same frame again and again
    assert state == "frozen"


def test_hand_flickering_covered_and_dusty_is_flagged_after_8_s():
    """A hand lets some light through: frames alternate dark and blurred. Seen 2026-12-11: ~15 s."""
    w = LensWatch()
    _, t = run(w, pen, 0, 25)                       # learn the clean view
    dark = np.full((480, 640), 10, np.uint8)
    flip = iter(range(10_000))
    state, t = run(w, lambda: dark if next(flip) % 3 == 0 else dusty(), t, 7.5)
    assert state is None
    state, t = run(w, lambda: dark if next(flip) % 3 == 0 else dusty(), t, 1.0)
    assert state in ("covered", "dusty")
    state, _ = run(w, pen, t, 4)
    assert state is None
