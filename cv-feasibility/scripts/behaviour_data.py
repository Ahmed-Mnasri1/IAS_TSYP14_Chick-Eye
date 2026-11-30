"""Build the per-bird BEHAVIOUR dataset from Big Broiler: 8-crop windows of one bird, 10 classes, split by video.

Same windows as the panting model (panting_data.py), so the behaviour model drops in where the panting model
runs on the Pi: one bird, 8 crops over 0.84 s (every 3rd frame at 25 fps), one window per bird per second.

Big Broiler (Cardoen et al., CV4Animals 2025, AGPL-3.0) labels every bird in every frame with one behaviour.
They are grouped into 10 classes:
    eat      Eat                              drink   Drink
    rest     Inactive, Sleeping, Resting      walk    Locomotion, Short_Leg_Move
    preen    Preening                         forage  Explor_Forag, Scratching
    pant     Panting                          peck    Feather_Pecking (abnormal: injurious pecking)
    dust     Dust_Bathing                     other   any other labelled behaviour
Out_Of_Sight, Video_Problem and unlabelled frames give no window. A window is kept when at least 6 of its 8
frames, including the last, have the same class. Windows are capped per class per video (CAP), so resting
(half of all labels) cannot swamp the rare behaviours; rare classes keep every window.

Split by VIDEO (never by frame), with videos from all three camera setups in each split, chosen for labels
per megabyte (the archive serves slowly): about 6.9 GB to download. The test holds 7 videos never used for
training (two of them, 087 and 091, are also the panting test videos). For a NEW-camera-setup test, train with
`behaviour_train.py --holdout-setup 3`, which removes setup 3 from training and validation.

Output: heldout/bigbroiler/behaviour_windows/<video>.npz (jpgs [N, 8], labels [N], actions [N], tracks, frames)

    cv-feasibility/.venv/Scripts/python cv-feasibility/scripts/behaviour_data.py [--only train|val|test] [--delete-videos]
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import panting_data as pdat                       # noqa: E402  (fetch_video, square_crop, OFFSETS, STRIDE)

BB = pdat.BB
OUT = BB / "behaviour_windows"
CLASSES = ["eat", "drink", "rest", "walk", "preen", "forage", "pant", "peck", "dust", "other"]
MAP = {"eat": "eat", "drink": "drink", "inactive": "rest", "sleeping": "rest", "resting": "rest",
       "locomotion": "walk", "short_leg_move": "walk", "preening": "preen", "explor_forag": "forage",
       "scratching": "forage", "panting": "pant", "feather_pecking": "peck", "dust_bathing": "dust"}
NO_LABEL = {"", "out_of_sight", "video_problem"}
CAP = 300                                          # windows per class per video
CROP = 112                                         # stored size (teacher 112 px, student 96 px)

SPLITS = {
    "train": [
        # setup 1
        "030_1_17_1920_195_0_01", "031_1_10_1920_255_0_01", "038_1_24_1920_141_0_05", "029_1_10_1920_299_0_01",
        "032_1_24_1920_162_0_05", "028_1_17_1920_093_0_01", "033_1_24_1920_149_0_05", "047_1_17_1920_128_0_01",
        "041_1_26_2688_001_0_01", "027_1_26_2688_004_0_05",
        # setup 2
        "049_2_35_1920_011_1_05", "050_2_31_1920_011_1_05", "051_2_29_1920_014_1_05", "052_2_15_1920_014_1_05",
        "093_2_22_2688_011_1_01", "098_2_33_2688_011_1_01", "092_2_20_1920_011_1_01", "095_2_27_1920_011_1_01",
        "071_2_18_1920_025_0_10", "077_2_20_1920_038_0_10", "070_2_29_2688_052_0_10",
        # setup 3
        "088_3_32_1920_010_0_10", "089_3_32_1920_010_0_10", "090_3_32_1920_010_0_10"],
    "val": ["039_1_17_1920_176_0_01", "036_1_24_1920_209_0_05",
            "073_2_30_1920_034_0_10", "100_2_38_2688_010_1_01",
            "086_3_32_1920_010_0_10"],
    "test": ["035_1_10_1920_203_0_01", "037_1_10_1920_157_0_01",
             "081_2_29_1920_027_0_10", "053_2_26_1910_012_1_05", "101_2_40_2688_011_1_01",
             "087_3_32_1920_010_0_10", "091_3_32_1920_008_0_10"],
}


def setup_of(stem: str) -> str:
    return stem.split("_")[1]


def map_action(a: str) -> str | None:
    a = (a or "").strip().lower()
    if a in NO_LABEL:
        return None
    return MAP.get(a, "other")


def read_labels(stem: str):
    """{track: {frame: (x1, y1, x2, y2, class, raw action)}}, normalised boxes, frames as in the file."""
    tracks: dict[int, dict[int, tuple]] = defaultdict(dict)
    with open(BB / "annotations" / f"{stem}.csv", newline="", encoding="utf-8", errors="replace") as f:
        r = csv.reader(f)
        h = next(r)
        ix = [h.index(k) for k in ("frame", "track", "x1", "y1", "x2", "y2", "actions_ground")]
        for row in r:
            try:
                fr, tr = int(row[ix[0]]), int(row[ix[1]])
                box = tuple(float(row[i]) for i in ix[2:6])
            except (ValueError, IndexError):
                continue
            if not all(np.isfinite(box)) or box[2] <= box[0] or box[3] <= box[1]:
                continue
            raw = (row[ix[6]] or "").strip().lower()
            tracks[tr][fr] = (*box, map_action(raw), raw)
    return tracks


def plan_windows(tracks, rng: random.Random):
    by_class = defaultdict(list)
    for tr, frames in tracks.items():
        if not frames:
            continue
        for end in range(pdat.STRIDE, max(frames) + 1, pdat.STRIDE):
            fs = [end + o for o in pdat.OFFSETS]
            if any(f not in frames for f in fs):
                continue
            cls = [frames[f][4] for f in fs]
            last = cls[-1]
            if last is None or sum(c == last for c in cls) < 6:
                continue
            by_class[last].append((tr, end, last, frames[fs[-1]][5]))
    wins = []
    for c, ws in by_class.items():
        rng.shuffle(ws)
        wins += ws[:CAP]
    return wins


def build(stem: str, split: str, seed: int = 24) -> dict:
    out = OUT / f"{stem}.npz"
    if out.exists():
        d = np.load(out, allow_pickle=True)
        return {"video": stem, "split": split, "windows": int(len(d["labels"])),
                "per_class": {CLASSES[k]: int(v) for k, v in Counter(d["labels"].tolist()).items()}, "cached": True}
    tracks = read_labels(stem)
    wins = plan_windows(tracks, random.Random(f"{seed}-{stem}"))
    if not wins:
        return {"video": stem, "split": split, "windows": 0, "per_class": {}}
    video = pdat.fetch_video(stem)
    need = defaultdict(list)
    for i, (tr, end, _, _) in enumerate(wins):
        for j, o in enumerate(pdat.OFFSETS):
            need[end + o].append((i, j))
    jpgs = np.empty((len(wins), len(pdat.OFFSETS)), dtype=object)
    cap = cv2.VideoCapture(str(video))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    f, t0, last_needed = 0, time.time(), max(need)
    while f < last_needed:
        if not cap.grab():
            break
        f += 1                                     # annotation frames are 1-based (as panting_data.py)
        if f not in need:
            continue
        ok, img = cap.retrieve()
        if not ok:
            continue
        for i, j in need[f]:
            tr, end, _, _ = wins[i]
            boxes = [tracks[tr][end + o][:4] for o in pdat.OFFSETS]
            crop = cv2.resize(pdat.square_crop(img, boxes, w, h), (CROP, CROP), interpolation=cv2.INTER_AREA)
            jpgs[i, j] = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()
    cap.release()
    keep = np.array([all(x is not None for x in row) for row in jpgs])
    labels = np.array([CLASSES.index(c) for _, _, c, _ in wins], np.uint8)[keep]
    meta = np.array([(tr, end) for tr, end, _, _ in wins], np.int32)[keep]
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(out, jpgs=jpgs[keep], labels=labels, actions=np.array([a for *_, a in wins])[keep],
             tracks=meta[:, 0], frames=meta[:, 1], offsets=np.array(pdat.OFFSETS), classes=np.array(CLASSES))
    per = {CLASSES[k]: int(v) for k, v in sorted(Counter(labels.tolist()).items())}
    print(f"  {stem} [{split}]: {int(keep.sum())} windows {per} ({time.time() - t0:.0f} s)", flush=True)
    return {"video": stem, "split": split, "windows": int(keep.sum()), "per_class": per}


def fetch_annotations(stems) -> None:
    ann = BB / "annotations"
    ann.mkdir(parents=True, exist_ok=True)
    missing = [s for s in stems if not (ann / f"{s}.csv").exists()]
    if not missing:
        return
    sys.path.insert(0, str(HERE))
    from bb_httpzip import open_zip
    z = open_zip(pdat.URL)
    for s in missing:
        (ann / f"{s}.csv").write_bytes(z.read(f"big-broiler/annotations/{s}.csv"))
    print(f"downloaded {len(missing)} annotation files")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=list(SPLITS))
    ap.add_argument("--delete-videos", action="store_true", help="remove each video once its windows are built")
    ap.add_argument("--workers", type=int, default=3, help="parallel video downloads")
    a = ap.parse_args(argv)
    wanted = [(sp, s) for sp, st in SPLITS.items() if not a.only or sp == a.only for s in st]
    fetch_annotations([s for _, s in wanted])
    todo = [s for _, s in wanted if not (OUT / f"{s}.npz").exists()]
    had = {s for s in todo if (BB / "videos" / f"{s}.mp4").exists()}     # never delete videos that were already here
    # download ahead in background threads while windows are built from the videos already here
    from concurrent.futures import ThreadPoolExecutor
    ex = ThreadPoolExecutor(a.workers)
    futs = {s: ex.submit(pdat.fetch_video, s) for s in todo}
    report = []
    for split, stem in wanted:
        if stem in futs:
            futs[stem].result()
        report.append(build(stem, split))
        if a.delete_videos and stem in futs and stem not in had:
            (BB / "videos" / f"{stem}.mp4").unlink(missing_ok=True)
    ex.shutdown()
    manifest = OUT / "manifest.json"
    old = json.loads(manifest.read_text()) if manifest.exists() else []
    merged = {r["video"]: r for r in old + report}
    manifest.write_text(json.dumps(list(merged.values()), indent=1))
    for s in SPLITS:
        tot = Counter()
        for r in merged.values():
            if r["split"] == s:
                tot.update(r["per_class"])
        print(s, sum(tot.values()), "windows", dict(tot))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
