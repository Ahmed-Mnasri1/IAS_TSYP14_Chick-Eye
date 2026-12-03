"""figure_detector.py + posture_watch.py on synthetic overhead frames of the jury demo: five pale-yellow
printed chickens on a dark pen floor. Spread -> huddle -> one taken away and laid on its side."""
import math
import statistics
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from figure_detector import CentroidTracker, FigureDetector  # noqa: E402
from posture_watch import PostureWatch  # noqa: E402

W, H = 1280, 960
FLOOR = (40, 55, 45)          # dark green mat, BGR
PRINT = (120, 215, 225)       # pale yellow PLA
SPREAD = [(300, 250), (980, 250), (640, 480), (300, 720), (980, 720)]
HUDDLE = [(600, 450), (680, 450), (560, 515), (640, 520), (720, 515)]
AWAY = (1080, 800)


def standing(img, c):
    x, y = c
    cv2.ellipse(img, c, (34, 22), 0, 0, 360, PRINT, -1)           # back
    cv2.circle(img, (x + 30, y - 6), 11, PRINT, -1)                # head


def flipped(img, c):
    """On its side: the profile, much deeper than the back, legs sticking out."""
    x, y = c
    cv2.ellipse(img, c, (38, 34), 0, 0, 360, PRINT, -1)
    cv2.circle(img, (x + 36, y - 26), 14, PRINT, -1)
    cv2.rectangle(img, (x - 12, y + 28), (x + 12, y + 52), PRINT, -1)


def scene(standing_at, flipped_at=(), hand=False, seed=0):
    rng = np.random.default_rng(seed)
    img = np.empty((H, W, 3), np.uint8)
    img[:] = FLOOR
    img = np.clip(img.astype(np.int16) + rng.integers(-6, 7, img.shape), 0, 255).astype(np.uint8)
    for c in standing_at:
        standing(img, c)
    for c in flipped_at:
        flipped(img, c)
    if hand:
        cv2.ellipse(img, (W - 60, 400), (260, 90), 10, 0, 360, (120, 150, 200), -1)
    return img


def run(det, trk, watch, frames, seconds, fps=4.0, t0=0.0):
    t, alerts, last = t0, [], []
    while t < t0 + seconds:
        t += 1 / fps
        img = frames(t)
        last = trk.update(det.detect(img))
        alerts += watch.update(last, img, t, image_ok=not det.occluded)
    return alerts, last, t


def huddling(dets):
    c = [(d["box"][0] + d["box"][2] / 2, d["box"][1] + d["box"][3] / 2) for d in dets]
    nn = [min(math.hypot(x - a, y - b) for j, (a, b) in enumerate(c) if j != i) for i, (x, y) in enumerate(c)]
    return 1 - statistics.median(nn) / (0.25 * math.hypot(W, H))


def make(tmp_path=None):
    det = FigureDetector(expected=5, calib_path=str(tmp_path / "calib.json") if tmp_path else None)
    watch = PostureWatch(expected_birds=5, sustain_s=4, isolation_ratio=3.0, combo_sustain_s=2,
                         isolation_sustain_s=6, cooldown_s=60)
    return det, CentroidTracker(), watch


def test_spread_figures_are_all_found_and_learned(tmp_path):
    det, trk, watch = make(tmp_path)
    alerts, dets, _ = run(det, trk, watch, lambda t: scene(SPREAD, seed=int(t * 4)), 3)
    assert len(dets) == 5 and alerts == []
    assert det.ref_area and det.ref_short and det.ref_color is not None
    assert huddling(dets) < 0.2
    assert (tmp_path / "calib.json").exists()


def test_huddle_still_gives_five_close_boxes_and_no_alert(tmp_path):
    det, trk, watch = make(tmp_path)
    _, _, t = run(det, trk, watch, lambda t: scene(SPREAD, seed=int(t * 4)), 3)
    alerts, dets, _ = run(det, trk, watch, lambda t: scene(HUDDLE, seed=int(t * 4)), 12, t0=t)
    assert len(dets) == 5
    assert huddling(dets) > 0.7
    assert alerts == [] and watch.flagged == {}


def test_learned_size_survives_a_restart_with_huddled_figures(tmp_path):
    det, trk, watch = make(tmp_path)
    run(det, trk, watch, lambda t: scene(SPREAD, seed=int(t * 4)), 3)
    det2 = FigureDetector(expected=5, calib_path=str(tmp_path / "calib.json"))
    assert len(det2.detect(scene(HUDDLE))) == 5


def test_one_taken_away_and_flipped_is_red_within_seconds(tmp_path):
    det, trk, watch = make(tmp_path)
    _, _, t = run(det, trk, watch, lambda t: scene(SPREAD, seed=int(t * 4)), 3)
    _, _, t = run(det, trk, watch, lambda t: scene(HUDDLE, seed=int(t * 4)), 6, t0=t)
    # the presenter's hand comes in: no alert while it is in view
    alerts, _, t = run(det, trk, watch, lambda t: scene(HUDDLE[:4], [AWAY], hand=True), 3, t0=t)
    assert alerts == [] and det.occluded
    t_hand_out, seen = t, []
    while t < t_hand_out + 6:
        t += 0.25
        img = scene(HUDDLE[:4], [AWAY], seed=int(t * 4))
        dets = trk.update(det.detect(img))
        seen += [(t, a) for a in watch.update(dets, img, t, image_ok=not det.occluded)]
    assert len(seen) == 1, seen                         # reported once, not at every frame
    when, a = seen[0]
    assert when - t_hand_out <= 3.0                     # 2 s sustain + a frame or two
    assert a["type"] == "fallen" and a["_signal"] == "isolated+shape"
    x, y, w, h = a["bird_box"]
    assert x < AWAY[0] < x + w and y < AWAY[1] < y + h
    assert len(watch.flagged) == 1


def test_one_standing_alone_is_reported_as_isolated(tmp_path):
    det, trk, watch = make(tmp_path)
    _, _, t = run(det, trk, watch, lambda t: scene(SPREAD, seed=int(t * 4)), 3)
    alerts, _, _ = run(det, trk, watch, lambda t: scene(HUDDLE[:4] + [AWAY], seed=int(t * 4)), 8, t0=t)
    assert [a["type"] for a in alerts] == ["isolated"]


def test_figures_spread_evenly_are_not_isolated(tmp_path):
    det, trk, watch = make(tmp_path)
    alerts, _, _ = run(det, trk, watch, lambda t: scene(SPREAD, seed=int(t * 4)), 15)
    assert alerts == []


def test_tracker_keeps_ids_while_figures_move_a_little():
    trk = CentroidTracker()
    a = trk.update([{"box": [100, 100, 40, 40]}, {"box": [400, 100, 40, 40]}])
    b = trk.update([{"box": [395, 110, 40, 40]}, {"box": [108, 96, 40, 40]}])
    assert {d["track_id"] for d in a} == {1, 2}
    assert b[0]["track_id"] == a[1]["track_id"] and b[1]["track_id"] == a[0]["track_id"]


def mat_scene(hand=False, seed=0):
    """The mat covers only part of the picture: a beige wall and a bright clip beside it."""
    rng = np.random.default_rng(seed)
    img = np.empty((H, W, 3), np.uint8)
    img[:] = (170, 200, 215)                                             # wall
    cv2.fillPoly(img, [np.array([[150, 120], [1100, 180], [1240, 330], [1270, 950], [10, 950], [40, 300]])],
                 FLOOR)
    img = np.clip(img.astype(np.int16) + rng.integers(-6, 7, img.shape), 0, 255).astype(np.uint8)
    cv2.rectangle(img, (1185, 20 + int(rng.integers(0, 30))), (1279, 230), (140, 190, 200), -1)   # clutter beside the mat
    for c in SPREAD:
        standing(img, c)
    if hand:
        cv2.ellipse(img, (1180, 620), (220, 80), 0, 0, 360, (120, 150, 200), -1)   # an arm reaching onto the mat
    return img


def test_things_beside_the_mat_are_not_a_hand():
    det = FigureDetector(expected=5)
    for seed in range(6):
        dets = det.detect(mat_scene(seed=seed))
        assert not det.occluded and len(dets) == 5
    assert det.mat is not None and 0.5 < det.mat.mean() / 255 < 0.95


def test_an_arm_reaching_onto_the_mat_is_still_a_hand():
    det = FigureDetector(expected=5)
    det.detect(mat_scene())
    det.detect(mat_scene(hand=True, seed=1))
    assert det.occluded


def test_the_outline_follows_the_mat_after_the_camera_moves():
    det = FigureDetector(expected=5, mat_every=4)
    det.detect(scene(SPREAD))                        # mat fills the picture
    for i in range(30):                              # camera moved: now the mat covers only part of it
        det.detect(mat_scene(seed=i))
    assert not det.occluded and len(det.detect(mat_scene(seed=99))) == 5
