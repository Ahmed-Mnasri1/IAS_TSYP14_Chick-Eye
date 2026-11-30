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
