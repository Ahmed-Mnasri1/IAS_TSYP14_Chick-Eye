"""Tests for cv-feasibility/scripts/pilot_twin.py (colour identity, zones, climate join, per-bird twin).
Need numpy and OpenCV: run with the vision venv."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from pilot_twin import (DEFAULT_PALETTE, PenTwin, assign_colours, climate_at, colour_scores,  # noqa: E402
                        load_climate, zone_of)


def bird_crop(mark_bgr=None, size=(60, 80)):
    """A white bird on its own box, optionally with a spray mark on its back."""
    h, w = size
    img = np.full((h, w, 3), (90, 120, 150), np.uint8)                 # litter
    cv2.ellipse(img, (w // 2, h // 2), (w // 2 - 4, h // 2 - 4), 0, 0, 360, (235, 240, 240), -1)
    if mark_bgr is not None:
        cv2.ellipse(img, (w // 2, h // 2), (w // 6, h // 6), 0, 0, 360, mark_bgr, -1)
    return img


@pytest.mark.parametrize("name,bgr", [("red", (30, 30, 210)), ("yellow", (30, 210, 230)), ("green", (60, 180, 50)),
                                      ("blue", (200, 100, 30)), ("purple", (170, 50, 150))])
def test_each_mark_colour_wins_on_its_own_bird(name, bgr):
    s = colour_scores(bird_crop(bgr), DEFAULT_PALETTE)
    assert max(s, key=s.get) == name
    assert s[name] > 0.05


def test_unmarked_white_bird_scores_no_colour():
    s = colour_scores(bird_crop(), DEFAULT_PALETTE)
    assert max(s.values()) < 0.01


def test_assignment_is_one_to_one_and_best_first():
    scores = [{"red": 0.30, "blue": 0.0}, {"red": 0.10, "blue": 0.20}]
    out = assign_colours(scores, [(0, 0), (100, 0)], {}, 0.0, min_score=0.03, max_speed_px_s=150)
    assert out == {"red": 0, "blue": 1}


def test_assignment_refuses_a_jump_too_far_for_a_chick():
    scores = [{"red": 0.30}]
    out = assign_colours(scores, [(1000, 0)], {"red": (0.0, 0.0, 9.0)}, 10.0, min_score=0.03, max_speed_px_s=150)
    assert out == {}


def test_faint_colour_is_not_an_identity():
    assert assign_colours([{"red": 0.01}], [(0, 0)], {}, 0.0, min_score=0.03, max_speed_px_s=150) == {}


def test_zone_and_climate(tmp_path):
    zones = {"feeder": [[0, 0, 10, 10]], "drinker": [[20, 0, 30, 10]]}
    assert zone_of((5, 5), zones) == "feeder"
    assert zone_of((25, 5), zones) == "drinker"
    assert zone_of((15, 5), zones) == "other"
    p = tmp_path / "c.csv"
    p.write_text("ts,t_c,rh_pct\n2026-12-02T08:00:00Z,24.0,60\n100000,1,1\n", encoding="utf-8")
    rows = load_climate(str(p))
    t0 = rows[-1][0]
    assert climate_at(rows, t0 + 30) == (24.0, 60.0)
    assert climate_at(rows, t0 + 1000) == (None, None)


def _det(x, y):
    return {"box": [x - 10, y - 10, 20, 20], "conf": 0.9, "centre": (x, y), "score": 0.5}


def test_twin_timeline_states_timers_and_identity_across_a_gap():
    zones = {"feeder": [[0, 0, 50, 50]], "drinker": [[400, 0, 450, 50]]}
    pen = PenTwin(["red", "blue", "green"], zones)
    rows = []
    for t in range(0, 200):
        assigned = {"blue": _det(200 + (t % 2) * 0.5, 200)}            # blue rests
        assigned["green"] = _det(100 + 5 * t, 300)                    # green walks, 5 px/s
        if t < 30:
            assigned["red"] = _det(25, 25)                            # red eats, then hides
        elif t >= 120:
            assigned["red"] = _det(425, 25)                           # and comes back at the drinker
        r, _ = pen.step(float(t), assigned, 1.0, (24.0, 60.0))
        rows.extend(r)
    last = {r["bird"]: r for r in rows[-3:]}
    assert last["blue"]["state"] == "resting"
    assert last["green"]["state"] == "moving"
    assert last["red"]["state"] == "drinking"
    assert last["red"]["since_fed_s"] == pytest.approx(199 - 29, abs=1)
    hidden = [r for r in rows if r["bird"] == "red" and 30 <= r["t"] < 120]
    assert hidden and all(not r["visible"] and r["state"] == "unseen" for r in hidden)
    s = pen.summary()
    assert s["red"]["fed_seen"] and s["red"]["drank_seen"]
    assert s["green"]["distance_px"] > s["blue"]["distance_px"]


def test_panting_crop_matches_training_shape_and_normalisation():
    from pilot_twin import panting_crop
    frame = np.full((480, 640, 3), 128, np.uint8)
    c = panting_crop(frame, [600, 440, 80, 60], 96)          # box partly outside the frame: padded
    assert c.shape == (3, 96, 96) and c.dtype == np.float32
    assert abs(float(c[0].mean()) - (128 / 255 - 0.485) / 0.229) < 0.05


def test_panting_scorer_picks_eight_frames_over_084_s():
    from pilot_twin import PantingScorer
    buf = [(10.0 + i / 25, i) for i in range(23)]            # 0.88 s at 25 fps, frame value = index
    picked = PantingScorer.pick_frames(buf, buf[-1][0])
    assert len(picked) == 8 and picked[-1] == 22 and picked[0] == 1
    assert PantingScorer.pick_frames(buf[-5:], buf[-1][0]) is None
