"""Build the panting dataset from Big Broiler: short per-bird crop windows, split by video.

Big Broiler (Cardoen et al., CV4Animals 2025, AGPL-3.0) labels every bird in every frame with one of 23
behaviours, panting among them: 107,079 panting frame labels on about 150 birds in 26 videos (counted in
heldout/bigbroiler/label_counts.json). The previous panting model (v2) used 4 of those videos.

A window is one bird over 0.84 s: 8 crops, one every 3 frames at 25 fps (8.3 Hz, enough to sample a
2-4 Hz panting breath). One window per bird per second.
  positive  >= 6 of the 8 frames labelled panting
  negative  none of the 8 frames panting, and the end frame has a known behaviour (out of sight,
            video problem, "other" and unlabelled frames give no negative)
  otherwise skipped (onset, offset, ambiguous)
Negatives are capped per video, favouring the behaviours a panting model confuses (inactive, sleeping,
resting, drinking, eating, preening). Positives are capped per video so one bird cannot dominate.

Split by VIDEO (never by frame): no bird, and no minute of a recording, is in two splits. The test set
holds two videos from camera setup 3 (087, 091), whose panting birds training never sees (setup 3 appears
in training only as one panting-free video).

Videos are read from the 34 GB archive by HTTP range requests, one member at a time, kept in
heldout/bigbroiler/videos (git-ignored). Output: heldout/bigbroiler/windows/<video>.npz

    cv-feasibility/.venv/Scripts/python cv-feasibility/scripts/panting_data.py [--only train|val|test]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BB = ROOT / "heldout" / "bigbroiler"
URL = "https://datasets.ilabt.imec.be/broilertracking/big-broiler_v1.zip"

# Chosen for panting labels per megabyte downloaded (the archive serves ~0.5-1 MB/s): 6 GB instead
# of 11 GB. Dropped: videos with fewer than ~5 panting labels per MB (029, 035, 054, 057, 060, 065, 066,
# 078, 079, 036) and one of the two panting-free videos (000).
SPLITS = {
    "train": ["049_2_35_1920_011_1_05", "050_2_31_1920_011_1_05", "051_2_29_1920_014_1_05",
              "056_2_40_2688_045_0_10", "061_2_30_2688_046_0_10", "063_2_34_2688_040_0_10",
              "064_2_34_2688_035_0_10", "067_2_39_2688_061_0_10", "070_2_29_2688_052_0_10",
              "086_3_32_1920_010_0_10"],          # panting-free: extra negatives from setup 3
    "val": ["073_2_30_1920_034_0_10", "075_2_38_1920_026_0_10"],
    "test": ["080_2_40_2688_024_0_10", "081_2_29_1920_027_0_10", "101_2_40_2688_011_1_01",
             "087_3_32_1920_010_0_10", "091_3_32_1920_008_0_10"],
}
OFFSETS = tuple(range(-21, 1, 3))          # 8 frames over 0.84 s
STRIDE = 25                                # one window per bird per second
CROP = 128                                 # stored size; training crops 112
NO_LABEL = {"", "out_of_sight", "video_problem", "other"}
HARD = {"inactive", "sleeping", "resting", "drink", "eat", "preening"}
NEG_CAP, POS_CAP = 1500, 2500


def fetch_video(stem: str) -> Path:
    vdir = BB / "videos"
    vdir.mkdir(parents=True, exist_ok=True)
    out = vdir / f"{stem}.mp4"
    if out.exists() and out.stat().st_size > 0:
        return out
    sys.path.insert(0, str(HERE))
    from bb_httpzip import open_zip
    z = open_zip(URL)
    tmp = out.with_suffix(".part")
    t0 = time.time()
    with z.open(f"big-broiler/videos/{stem}.mp4") as src, open(tmp, "wb") as dst:
        shutil.copyfileobj(src, dst, 1 << 22)
    tmp.rename(out)
    mb = out.stat().st_size / 1e6
    print(f"  downloaded {stem}: {mb:.0f} MB in {time.time() - t0:.0f} s", flush=True)
    return out


def read_labels(stem: str):
    """{track: {frame: (x1, y1, x2, y2, action)}} with normalised boxes, frames 1-based."""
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
            tracks[tr][fr] = (*box, (row[ix[6]] or "").strip().lower())
    return tracks


def plan_windows(tracks, rng: random.Random):
    pos, neg = [], []
    for tr, frames in tracks.items():
        if not frames:
            continue
        last = max(frames)
        for end in range(STRIDE, last + 1, STRIDE):
            fs = [end + o for o in OFFSETS]
            if any(f not in frames for f in fs):
                continue
            acts = [frames[f][4] for f in fs]
            n_pant = sum("pant" in a for a in acts)
            if n_pant >= 6:
                pos.append((tr, end, "panting"))
            elif n_pant == 0 and acts[-1] not in NO_LABEL:
                neg.append((tr, end, acts[-1]))
    rng.shuffle(pos)
    pos = pos[:POS_CAP]
    hard = [w for w in neg if w[2] in HARD]
    easy = [w for w in neg if w[2] not in HARD]
    rng.shuffle(hard)
    rng.shuffle(easy)
    n_hard = min(len(hard), int(NEG_CAP * 0.75))
    neg = hard[:n_hard] + easy[:NEG_CAP - n_hard]
    return pos + neg


def square_crop(img, boxes, w, h):
    x1 = min(b[0] for b in boxes) * w
    y1 = min(b[1] for b in boxes) * h
    x2 = max(b[2] for b in boxes) * w
    y2 = max(b[3] for b in boxes) * h
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    side = max(x2 - x1, y2 - y1) * 1.15
    a0, b0 = int(round(cx - side / 2)), int(round(cy - side / 2))
    a1, b1 = int(round(cx + side / 2)), int(round(cy + side / 2))
    pad = max(0, -a0, -b0, a1 - w, b1 - h)
    if pad:
        img = cv2.copyMakeBorder(img, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
        a0, b0, a1, b1 = a0 + pad, b0 + pad, a1 + pad, b1 + pad
    return cv2.resize(img[b0:b1, a0:a1], (CROP, CROP), interpolation=cv2.INTER_AREA)


def build(stem: str, split: str, seed: int = 24) -> dict:
    out = BB / "windows" / f"{stem}.npz"
    if out.exists():
        d = np.load(out, allow_pickle=True)
        return {"video": stem, "split": split, "windows": len(d["labels"]), "positives": int(d["labels"].sum()),
                "cached": True}
    tracks = read_labels(stem)
    wins = plan_windows(tracks, random.Random(f"{seed}-{stem}"))
    if not wins:
        return {"video": stem, "split": split, "windows": 0, "positives": 0}
    video = fetch_video(stem)
    need = defaultdict(list)                       # frame -> [(window index, slot)]
    for i, (tr, end, _) in enumerate(wins):
        for j, o in enumerate(OFFSETS):
            need[end + o].append((i, j))
    jpgs = np.empty((len(wins), len(OFFSETS)), dtype=object)
    cap = cv2.VideoCapture(str(video))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    last_needed = max(need)
    f = 0
    t0 = time.time()
    while f < last_needed:
        ok = cap.grab()
        if not ok:
            break
        f += 1                                     # annotation frames are 1-based
        if f not in need:
            continue
        ok, img = cap.retrieve()
        if not ok:
            continue
        for i, j in need[f]:
            tr, end, _ = wins[i]
            fs = [end + o for o in OFFSETS]
            boxes = [tracks[tr][x][:4] for x in fs]
            crop = square_crop(img, boxes, w, h)
            jpgs[i, j] = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()
    cap.release()
    keep = np.array([all(x is not None for x in row) for row in jpgs])
    labels = np.array([1 if a == "panting" else 0 for _, _, a in wins], np.uint8)[keep]
    actions = np.array([a for _, _, a in wins])[keep]
    meta = np.array([(tr, end) for tr, end, _ in wins], np.int32)[keep]
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out, jpgs=jpgs[keep], labels=labels, actions=actions, tracks=meta[:, 0], frames=meta[:, 1],
             offsets=np.array(OFFSETS))
    info = {"video": stem, "split": split, "windows": int(keep.sum()), "positives": int(labels.sum()),
            "decode_s": round(time.time() - t0)}
    print(f"  {stem} [{split}]: {info['windows']} windows, {info['positives']} panting", flush=True)
    return info


def download_all(stems, workers: int = 3) -> None:
    from concurrent.futures import ThreadPoolExecutor
    todo = [s for s in stems if not (BB / "windows" / f"{s}.npz").exists()]
    with ThreadPoolExecutor(workers) as ex:
        for _ in ex.map(fetch_video, todo):
            pass


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--download-only", action="store_true")
    ap.add_argument("--only", choices=list(SPLITS))
    ap.add_argument("--delete-videos", action="store_true", help="remove each video once its windows are built")
    a = ap.parse_args(argv)
    wanted = [x for sp, st in SPLITS.items() if not a.only or sp == a.only for x in st]
    download_all(wanted)
    if a.download_only:
        return 0
    report = []
    for split, stems in SPLITS.items():
        if a.only and split != a.only:
            continue
        for stem in stems:
            report.append(build(stem, split))
            if a.delete_videos:
                (BB / "videos" / f"{stem}.mp4").unlink(missing_ok=True)
    manifest = BB / "windows" / "manifest.json"
    old = json.loads(manifest.read_text()) if manifest.exists() else []
    merged = {r["video"]: r for r in old + report}
    manifest.write_text(json.dumps(list(merged.values()), indent=1))
    for s in SPLITS:
        rs = [r for r in merged.values() if r["split"] == s]
        print(s, "videos", len(rs), "windows", sum(r["windows"] for r in rs), "panting", sum(r["positives"] for r in rs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
