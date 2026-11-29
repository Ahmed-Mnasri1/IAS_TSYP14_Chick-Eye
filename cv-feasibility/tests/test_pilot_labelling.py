"""Tests for the pilot labelling loop: pilot_twin window saving, label_windows export/import/agree,
and panting_train's pilot split (no GPU, no video needed)."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from label_windows import agree, export, import_labels  # noqa: E402
from pilot_twin import WindowWriter, window_crop128  # noqa: E402


def make_windows(tmp_path, n=12):
    w = WindowWriter("day1")
    frame = np.full((240, 320, 3), 120, np.uint8)
    for i in range(n):
        frames = [frame] * 8
        assigned = {"blue": {"box": [100, 80, 40, 30]}, "green": {"box": [200, 150, 40, 30]}}
        w.add(frames, assigned, 1_796_198_400.0 + i, {"blue": i / n, "green": 0.1})
    p = tmp_path / "windows.npz"
    assert w.save(p) == 2 * n
    return p


def test_window_crop_is_128_square_even_at_the_edge():
    c = window_crop128(np.zeros((100, 100, 3), np.uint8), [80, 80, 40, 40])
    assert c.shape == (128, 128, 3)


def test_saved_windows_have_training_format(tmp_path):
    d = np.load(make_windows(tmp_path), allow_pickle=True)
    assert d["jpgs"].shape == (24, 8)
    assert set(d["labels"]) == {255}                       # nothing labelled yet
    assert sorted(set(d["birds"])) == ["blue", "green"]
    assert np.all(np.diff(d["frames"][d["birds"] == "blue"]) == 25)   # 1 s apart, 25 per second


def test_export_is_blind_and_self_contained(tmp_path):
    p = make_windows(tmp_path)
    folder = export(str(p), str(tmp_path / "session"), n=10, seed=0)
    html = (folder / "index.html").read_text(encoding="utf-8")
    assert "data:image/jpeg;base64," in html                # images embedded
    assert '"score"' not in html                            # scores never shown to the labeller


def test_import_writes_labels_and_episodes(tmp_path):
    p = make_windows(tmp_path)
    lab = tmp_path / "labels.csv"
    with open(lab, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["window_id", "label"])
        blue = [k for k in range(24) if k % 2 == 0]          # blue windows are the even ones
        for k in blue[:4]:
            w.writerow([k, "P"])
        for k in blue[4:6]:
            w.writerow([k, "N"])
        w.writerow([1, "U"])
    out = import_labels(str(p), str(lab))
    d = np.load(out, allow_pickle=True)
    assert (d["labels"] == 1).sum() == 4 and (d["labels"] == 0).sum() == 2
    assert d["labels"][1] == 255 and d["actions"][1] == "unclear"
    eps = list(csv.DictReader(open(p.with_name("episodes.csv"))))
    assert len(eps) == 1 and eps[0]["bird"] == "blue"


def test_agreement_kappa(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    for path, labels in ((a, "PPNNU"), (b, "PPNNN")):
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["window_id", "label"])
            for k, l in enumerate(labels):
                w.writerow([k, l])
    r = agree(str(a), str(b))
    assert r["windows_both"] == 5 and r["agreement"] == 0.8


def test_pilot_split_by_time_blocks_keeps_a_gap():
    torch = pytest.importorskip("torch")  # noqa: F841  (panting_train imports torch)
    from panting_train import split_pilot
    t = 1_796_198_400.0 + np.arange(1000.0)
    d = {"t": t, "y": np.zeros(1000), "jpgs": np.zeros(1000), "act": np.zeros(1000), "video": np.zeros(1000),
         "track": np.zeros(1000), "frame": np.zeros(1000)}
    (tr, va, te), how = split_pilot(d)
    assert tr["t"].max() < va["t"].min() - 10 and va["t"].max() < te["t"].min() - 10
    assert "time blocks" in how
