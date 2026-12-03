import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from huddle_watch import HuddleWatch, huddling_index  # noqa: E402

W, H = 1280, 960          # diagonal 1600 px: comfort distance 192 px at 0.12


def grid(n, step, x0=200, y0=200):
    return [{"box": [x0 + (i % 5) * step - 20, y0 + (i // 5) * step - 20, 40, 40]} for i in range(n)]


def test_index_matches_the_edge_formula():
    assert huddling_index(grid(14, 192), W, H, 0.12) == 0.0
    assert huddling_index(grid(14, 96), W, H, 0.12) == 0.5
    assert huddling_index(grid(1, 50), W, H, 0.12) is None


def test_huddle_must_last_before_it_counts_and_spreading_too():
    w = HuddleWatch(expected=14, sustain_s=10)
    for t in range(0, 9):
        w.update(grid(14, 50), W, H, float(t))
    assert not w.huddled and "huddling?" in w.label(8.0)
    w.update(grid(14, 50), W, H, 10.0)
    assert w.huddled and w.label(10.0).startswith("HUDDLE")
    w.update(grid(14, 180), W, H, 11.0)
    assert w.huddled                                  # one spread frame is not enough
    w.update(grid(14, 180), W, H, 21.0)
    assert not w.huddled


def test_hand_or_wrong_count_changes_nothing():
    w = HuddleWatch(expected=14, sustain_s=2)
    w.update(grid(14, 50), W, H, 0.0)
    w.update(grid(14, 50), W, H, 1.0, image_ok=False)   # hand: the timer restarts
    w.update(grid(14, 50), W, H, 2.5)
    assert not w.huddled
    w.update(grid(9, 50), W, H, 5.0)                      # 9 of 14: the edge ignores this report
    assert not w.huddled
