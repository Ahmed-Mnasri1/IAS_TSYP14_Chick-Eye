"""Evaluate recovery of a seeded target box on a Pi replay with matched reference labels."""

import argparse
import bisect
import csv
import gzip
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np


def appearance(image, box):
    height, width = image.shape[:2]
    x, y, right, bottom = np.rint(box).astype(int)
    crop = image[max(0, y):min(height, bottom), max(0, x):min(width, right)]
    if not crop.size:
        return None
    patch = cv2.resize(crop, (32, 32))
    mask = np.zeros((32, 32), np.uint8)
    cv2.ellipse(mask, (16, 16), (11, 12), 0, 0, 360, 255, -1)
    lab = cv2.cvtColor(patch, cv2.COLOR_BGR2LAB)
    hist = cv2.calcHist([lab], [0, 1, 2], mask, [8, 8, 8], [0, 256] * 3)
    return cv2.normalize(hist, None, alpha=1, norm_type=cv2.NORM_L1)


def read_samples(video, tracks):
    rows = [json.loads(line) for line in tracks.read_text().splitlines()]
    capture = cv2.VideoCapture(str(video))
    position = -1
    try:
        for row in rows:
            while position < row["frame"]:
                if not capture.grab():
                    raise ValueError(f"Missing source frame {row['frame']}")
                position += 1
            ok, image = capture.retrieve()
            if not ok:
                raise ValueError(f"Could not decode frame {position}")
            birds = {}
            for box in row["boxes"]:
                if len(box) == 7:
                    rect = np.array(box[:4])
                    birds[int(box[4])] = (rect, appearance(image, rect))
            row["birds"] = birds
    finally:
        capture.release()
    return rows


def recover(seed, birds, use_appearance):
    rect, hist = seed
    wh = rect[2:] - rect[:2]
    center = rect[:2] + wh / 2
    ranked = []
    for track, (candidate, other_hist) in birds.items():
        size = candidate[2:] - candidate[:2]
        if min(size) <= 0 or min(wh) <= 0:
            continue
        distance = np.linalg.norm(candidate[:2] + size / 2 - center) / np.linalg.norm(wh)
        scale = abs(math.log(size.prod() / wh.prod()))
        if distance > 1.25 or scale > math.log(2):
            continue
        score = distance + 0.35 * scale
        if use_appearance:
            if hist is None or other_hist is None:
                continue
            difference = cv2.compareHist(hist, other_hist, cv2.HISTCMP_BHATTACHARYYA)
            if difference > 0.55:
                continue
            score += difference
        ranked.append((score, track))
    ranked.sort()
    if not ranked or ranked[0][0] > 0.85:
        return None
    if len(ranked) > 1 and ranked[1][0] - ranked[0][0] < 0.20:
        return None
    return ranked[0][1]


def evaluate(rows, annotations):
    truth = defaultdict(dict)
    with gzip.open(annotations, "rt") as file:
        for entry in csv.DictReader(file):
            value = entry["matched_tracker_id"]
            truth[int(entry["source_frame"])][int(entry["reference_id"])] = int(value) if value else None
    counts = defaultdict(lambda: defaultdict(Counter))
    examples = []

    def trial(group, first, last, bird):
        before, after = rows[first], rows[last]
        old = truth[before["frame"]][bird]
        target = truth[after["frame"]][bird]
        birds = after["birds"]
        known = set(truth[after["frame"]].values())
        seed = before["birds"][old]
        results = {"original_id": old if old in birds else None,
                   "geometry": recover(seed, birds, False),
                   "geometry_and_appearance": recover(seed, birds, True)}
        for method, choice in results.items():
            if choice is None:
                status = "no_box"
            elif choice == target:
                status = "correct"
            elif choice in known:
                status = "wrong_labelled_bird"
            else:
                status = "unverified_box"
            counts[group][method][status] += 1
        if group == "observed_id_change":
            examples.append(dict(reference=bird, start=before["seconds"], end=after["seconds"],
                                 old_id=old, true_new_id=target, selected=results["geometry_and_appearance"]))

    previous = {}
    for i, row in enumerate(rows):
        for bird, track in truth[row["frame"]].items():
            if track is None:
                continue
            if bird in previous:
                k, old = previous[bird]
                if track != old and row["seconds"] - rows[k]["seconds"] <= 10:
                    trial("observed_id_change", k, i, bird)
            previous[bird] = (i, track)
    times = [r["seconds"] for r in rows]
    for start in range(0, int(times[-1]), 30):
        i = bisect.bisect_left(times, start)
        for gap in (3, 10):
            j = bisect.bisect_left(times, times[i] + gap)
            if j >= len(rows) or times[j] - times[i] > gap + 2:
                continue
            for bird, track in truth[rows[i]["frame"]].items():
                if track is not None and bird in truth[rows[j]["frame"]]:
                    trial(f"hidden_{gap}s", i, j, bird)
    return dict(samples=len(rows), outcomes=counts, natural_changes=examples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("video", "tracks", "annotations", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = evaluate(read_samples(args.video, args.tracks), args.annotations)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
