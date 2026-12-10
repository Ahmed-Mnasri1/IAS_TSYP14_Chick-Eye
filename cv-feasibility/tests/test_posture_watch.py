"""posture_watch.py on synthetic top-down frames of five identical printed chickens."""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from posture_watch import PostureWatch  # noqa: E402

W, H = 1280, 720
SPREAD = [(250, 180), (1030, 180), (640, 360), (250, 540), (1030, 540)]


def standing(img, c, angle):
    """Top view of a standing figure: a 64 x 34 px body ellipse, any heading."""
    cv2.ellipse(img, c, (32, 17), angle, 0, 360, (40, 60, 160), -1)


def fallen(img, c):
    """The same figure on its side: the profile, much deeper than the back (body, legs, head)."""
    x, y = c
    cv2.ellipse(img, c, (34, 26), 0, 0, 360, (40, 60, 160), -1)
    cv2.rectangle(img, (x - 10, y + 20), (x + 10, y + 40), (40, 60, 160), -1)
    cv2.circle(img, (x + 34, y - 18), 12, (40, 60, 160), -1)


def scene(centres, angles=None, down=None):
    img = np.full((H, W, 3), 215, np.uint8)
    for i, c in enumerate(centres):
        if i == down:
            fallen(img, c)
        else:
            standing(img, c, (angles or [0] * len(centres))[i])
    return img


def detections(img, centres, ids=None):
    """Boxes from the drawn blobs, as the detector would give them."""
    mask = (cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) < 150).astype(np.uint8)
    n, _, stats, cents = cv2.connectedComponentsWithStats(mask)
    out = []
    for k in range(1, n):
        x, y, w, h, _ = stats[k]
        cx, cy = cents[k]
        i = min(range(len(centres)), key=lambda j: (centres[j][0] - cx) ** 2 + (centres[j][1] - cy) ** 2)
        out.append({"box": [float(x), float(y), float(w), float(h)],
                    "track_id": (ids or list(range(1, len(centres) + 1)))[i], "confidence": 0.8})
    return out


def run(watch, frames, seconds, step=2.0, t0=0.0):
    alerts, t = [], t0
    while t < t0 + seconds:
        t += step
        img, dets = frames(t)
        alerts += watch.update(dets, img, t)
    return alerts, t


def test_standing_figures_turned_any_way_raise_nothing():
    angles = [0, 45, 90, 135, 20]
    img = scene(SPREAD, angles)
    dets = detections(img, SPREAD)
    alerts, _ = run(PostureWatch(5), lambda t: (img, dets), 60)
    assert alerts == []


def test_a_figure_knocked_over_is_reported_once_after_the_sustain():
    img = scene(SPREAD, [0, 45, 90, 135, 20], down=2)
    dets = detections(img, SPREAD)
    w = PostureWatch(5)
    early, t = run(w, lambda t: (img, dets), 6)
    assert early == []
    alerts, _ = run(w, lambda t: (img, dets), 40, t0=t)
    assert len(alerts) == 1
    a = alerts[0]
    assert a["type"] == "fallen" and a["track_id"] == 3 and a["_signal"] == "shape"
    assert 0.5 <= a["confidence"] <= 0.95 and len(a["bird_box"]) == 4


def test_a_figure_that_is_no_longer_detected_is_reported_where_it_lies():
    img = scene(SPREAD)
    all_dets = detections(img, SPREAD)
    w = PostureWatch(5)
    _, t = run(w, lambda t: (img, all_dets), 10)
    down = scene(SPREAD, down=3)                           # knocked over, and the model misses it
    gone = [d for d in all_dets if d["track_id"] != 4]
    early, t2 = run(w, lambda t: (down, gone), 8, t0=t)
    assert early == []
    alerts, _ = run(w, lambda t: (down, gone), 10, t0=t2)
    assert [(a["track_id"], a["_signal"]) for a in alerts] == [(4, "lost")]
    assert alerts[0]["bird_box"] == next(d["box"] for d in all_dets if d["track_id"] == 4)


def test_a_figure_picked_up_and_taken_away_is_not_a_fall():
    img = scene(SPREAD)
    all_dets = detections(img, SPREAD)
    w = PostureWatch(5)
    _, t = run(w, lambda t: (img, all_dets), 10)
    four = SPREAD[:3] + SPREAD[4:]
    empty_spot = scene(four)
    alerts, _ = run(w, lambda t: (empty_spot, [d for d in all_dets if d["track_id"] != 4]), 30, t0=t)
    assert alerts == []


def test_huddled_figures_do_not_look_fallen_even_when_two_merge_into_one_box():
    cluster = [(600, 340), (650, 340), (700, 340), (625, 380), (675, 380)]
    img = scene(cluster, [0, 0, 0, 90, 90])
    dets = detections(img, cluster)
    assert len(dets) < 5                                   # touching blobs merge, like a detector can
    w = PostureWatch(5)
    _, t = run(w, lambda t: (scene(SPREAD), detections(scene(SPREAD), SPREAD)), 10)
    alerts, _ = run(w, lambda t: (img, dets), 60, t0=t)
    assert alerts == []


def test_a_bad_image_clears_the_evidence():
    img = scene(SPREAD, down=1)
    dets = detections(img, SPREAD)
    w = PostureWatch(5)
    alerts = []
    for k in range(30):                                    # every third frame is dark: 4 s < 8 s sustain
        alerts += w.update(dets, img, 2.0 * k, image_ok=(k % 3 != 0))
    assert alerts == []


def test_without_a_frame_the_box_shape_is_used():
    img = scene(SPREAD, down=0)
    dets = detections(img, SPREAD)
    alerts, _ = run(PostureWatch(5), lambda t: (None, dets), 20)
    assert [a["track_id"] for a in alerts] == [1]


# ---------------------------------------------------------------- pose classifier mode (flip_p_threshold)
def _flip_dets(ps):
    """Detections far apart, each with a classifier probability of lying on its back."""
    return [{"box": [100 + 200 * i, 100, 50, 50], "track_id": i + 1, "_flip_p": p} for i, p in enumerate(ps)]


def test_classifier_mode_flags_only_the_flipped_bird_after_the_sustain():
    w = PostureWatch(3, flip_p_threshold=0.7, combo_sustain_s=2.0)
    assert w.update(_flip_dets([0.9, 0.1, 0.2]), None, 0.0) == []
    alerts = w.update(_flip_dets([0.9, 0.1, 0.2]), None, 2.1)
    assert [(a["track_id"], a["_signal"], a["type"]) for a in alerts] == [(1, "flipped", "fallen")]
    assert list(w.flagged) == ["t1"]


def test_a_short_flip_hold_turns_the_box_red_sooner():
    """flip_sustain_s (pi_live_watch --flip-hold) replaces combo_sustain_s for the pose classifier only."""
    w = PostureWatch(3, flip_p_threshold=0.7, combo_sustain_s=2.0, flip_sustain_s=0.5)
    assert w.update(_flip_dets([0.9, 0.1, 0.2]), None, 0.0) == []
    assert w.update(_flip_dets([0.9, 0.1, 0.2]), None, 0.4) == []
    alerts = w.update(_flip_dets([0.9, 0.1, 0.2]), None, 0.6)
    assert [(a["track_id"], a["_signal"]) for a in alerts] == [(1, "flipped")]


def test_classifier_mode_ignores_shape_tilt_and_isolation():
    """A normal bird far from the others, wide and tilted, stays green: only the classifier decides."""
    w = PostureWatch(3, flip_p_threshold=0.7, isolation_ratio=2.0, tilt_deg=30.0, combo_sustain_s=2.0)
    dets = _flip_dets([0.05, 0.05, 0.05])
    dets[2].update(box=[1200, 600, 120, 50], _tilt=80.0, _shape=(120, 50, 6000))
    for t in range(0, 30, 2):
        assert w.update(dets, None, float(t)) == []
    assert w.flagged == {}


def test_classifier_mode_sends_one_alert_per_flip_episode():
    w = PostureWatch(1, flip_p_threshold=0.7, combo_sustain_s=2.0, cooldown_s=60.0)
    n = lambda t, p: len(w.update(_flip_dets([p]), None, t))  # noqa: E731
    assert [n(0, .9), n(2.1, .9), n(70, .9), n(130, .9)] == [0, 1, 0, 0]   # left flipped: sent once
    assert [n(131, .1), n(134, .9), n(136.5, .9)] == [0, 0, 0]             # up for 3 s only: same episode
    assert [n(140, .1), n(146, .1), n(147, .9), n(149.5, .9)] == [0, 0, 0, 1]  # up 6 s, flipped again: new alert


def test_classifier_mode_ignores_two_figures_merged_into_one_box():
    """Seen on the Pi (2026-12-04): two touching standing prints counted as one blob of 2.2x the
    median figure; the classifier called that crop flipped. No alert for such a box; a real flip,
    up to ~1.6x wider than a standing print, still alerts."""
    w = PostureWatch(5, flip_p_threshold=0.7, combo_sustain_s=2.0)
    dets = _flip_dets([0.05, 0.05, 0.05, 0.9, 0.9])
    for d, a in zip(dets, [4400, 4500, 4700, 9600, 7000]):
        d["_shape"] = (90, 55, a)
    w.update(dets, None, 0.0)
    alerts = w.update(dets, None, 2.1)
    assert [a["track_id"] for a in alerts] == [5]          # 7000 = 1.5x: a real flip; 9600: merged


def test_classifier_mode_ignores_boxes_cut_out_of_a_huddle():
    """Figures detector: pieces of a huddle split by k-means (conf 0.7) crop parts of neighbours and
    must not raise "flipped". A figure on its own (conf 0.9) still does."""
    w = PostureWatch(5, flip_p_threshold=0.7, combo_sustain_s=2.0)
    dets = _flip_dets([0.05, 0.05, 0.05, 0.9, 0.9])
    for d in dets:
        d["_shape"], d["conf"] = (90, 55, 4600), 0.9
    dets[3]["conf"] = 0.7
    w.update(dets, None, 0.0)
    alerts = w.update(dets, None, 2.1)
    assert [a["track_id"] for a in alerts] == [5]          # #4 is a huddle piece, #5 stands alone
