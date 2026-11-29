"""Score tracker identity against Big Broiler reference labels (same protocol as results/pi_identity_replay).

At each processed frame, tracker boxes are matched one-to-one to VISIBLE reference birds (not out of sight),
maximising the number of matches with IoU >= 0.5, then total IoU (Hungarian). Then:
  * matched observations / visible reference observations at processed frames
  * ID changes between adjacent matched observations of the same reference bird
  * follow-up checks: at each whole minute take the first processed frame; for each matched bird, look at
    the first processed frame at or after +30 s and +60 s (within 3 s). A trial counts only if the bird has a
    visible reference label there. Correct = it is matched to the same tracker ID. Also counted: the original
    ID now sitting on a different labelled bird.

    python cv-feasibility/scripts/eval_identity.py tracks DIR_WITH_tracks.csv.gz STEM
    python cv-feasibility/scripts/eval_identity.py old  results/pi_identity_replay/overhead-matches.csv.gz STEM
Frames are 0-based, as in the labels.
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ANN = ROOT / "heldout" / "bigbroiler" / "annotations"
W, H = 1920, 1080


def load_reference(stem):
    ref = defaultdict(dict)                          # frame -> {bird: box px}
    with open(ANN / f"{stem}.csv", newline="", encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            if "out_of_sight" in (r.get("actions_ground") or "").lower():
                continue
            try:
                box = [float(r["x1"]) * W, float(r["y1"]) * H, float(r["x2"]) * W, float(r["y2"]) * H]
            except ValueError:
                continue
            if box[2] > box[0] and box[3] > box[1]:
                ref[int(r["frame"])][r["track"]] = box
    return ref


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i + 1e-9)


def match_tracks(tracks_csv, ref):
    from scipy.optimize import linear_sum_assignment
    summ = json.loads((Path(tracks_csv).parent / "summary.json").read_text())
    sx, sy = W / summ.get("frame_w", W), H / summ.get("frame_h", H)   # boxes from a substream -> label pixels
    per_frame = defaultdict(list)
    with gzip.open(tracks_csv, "rt") as f:
        for r in csv.DictReader(f):
            x1, y1, x2, y2 = (float(r[k]) for k in ("x1", "y1", "x2", "y2"))
            per_frame[int(r["frame"])].append((int(r["track_id"]), [x1 * sx, y1 * sy, x2 * sx, y2 * sy]))
    processed = sorted(per_frame)                    # frames with at least one box (empty updates are rare)
    matches = {}                                     # frame -> {bird: track_id}
    for fr in processed:
        birds = list(ref.get(fr, {}).items())
        dets = per_frame[fr]
        m = {}
        if birds and dets:
            M = np.array([[iou(bb, db) for _, db in dets] for _, bb in birds])
            cost = np.where(M >= 0.5, -(1000 + M), 0.0)   # maximise the number of matches, then IoU
            ri, ci = linear_sum_assignment(cost)
            for i, j in zip(ri, ci):
                if M[i, j] >= 0.5:
                    m[birds[i][0]] = dets[j][0]
        matches[fr] = m
    return processed, matches, summ


def load_old(matches_csv):
    matches = defaultdict(dict)
    with gzip.open(matches_csv, "rt") as f:
        for r in csv.DictReader(f):
            fr = int(r["source_frame"])
            if r["matched_tracker_id"]:                  # empty = a visible reference bird with no match
                matches[fr][r["reference_id"]] = int(r["matched_tracker_id"])
            else:
                matches[fr]                              # still a processed frame
    return sorted(matches), matches


def score(processed, matches, ref, fps=25.0):
    vis = sum(len(ref.get(fr, {})) for fr in processed)
    matched = sum(len(m) for m in matches.values())
    hist = defaultdict(list)
    for fr in processed:
        for bird, tid in matches.get(fr, {}).items():
            hist[bird].append(tid)
    # two definitions: across ANY two successive matches of a bird (includes changes after it was lost),
    # and only between consecutive processed frames where it is matched in both (the original report's)
    changes = sum(sum(1 for a, b in zip(h, h[1:]) if a != b) for h in hist.values())
    adj = sum(max(0, len(h) - 1) for h in hist.values())
    c_cons = a_cons = 0
    for f0, f1 in zip(processed, processed[1:]):
        m0, m1 = matches.get(f0, {}), matches.get(f1, {})
        for bird in set(m0) & set(m1):
            a_cons += 1
            c_cons += m0[bird] != m1[bird]
    arr = np.array(processed)
    trials = {30: [0, 0, 0], 60: [0, 0, 0]}          # eligible, correct, original id on another labelled bird
    last = processed[-1]
    for minute in range(0, int(last / fps / 60) + 1):
        k = np.searchsorted(arr, minute * 60 * fps)
        if k >= len(arr):
            break
        f0 = int(arr[k])
        for bird, tid in matches.get(f0, {}).items():
            for dt in (30, 60):
                k2 = np.searchsorted(arr, f0 + dt * fps)
                if k2 >= len(arr) or arr[k2] > f0 + (dt + 3) * fps:
                    continue
                f1 = int(arr[k2])
                if bird not in ref.get(f1, {}):
                    continue
                trials[dt][0] += 1
                m1 = matches.get(f1, {})
                if m1.get(bird) == tid:
                    trials[dt][1] += 1
                elif tid in {t for b, t in m1.items() if b != bird}:
                    trials[dt][2] += 1
    return {"processed_frames": len(processed),
            "matched_over_visible": f"{matched} / {vis}",
            "id_changes_successive_matches": f"{changes} / {adj}",
            "id_changes_consecutive_frames": f"{c_cons} / {a_cons}",
            "correct_at_30s": f"{trials[30][1]} / {trials[30][0]}",
            "correct_at_60s": f"{trials[60][1]} / {trials[60][0]}",
            "original_id_on_other_bird_60s": trials[60][2],
            "distinct_tracker_ids_matched": len({t for m in matches.values() for t in m.values()})}


def main(argv=None) -> int:
    argv = argv or sys.argv[1:]
    mode, path, stem = argv[0], Path(argv[1]), argv[2]
    ref = load_reference(stem)
    if mode == "old":
        processed, matches = load_old(path)
        res = score(processed, matches, ref)
        res["source"] = str(path)
    else:
        processed, matches, summ = match_tracks(path / "tracks.csv.gz", ref)
        res = {**summ, **score(processed, matches, ref)}
        (path / "identity_scores.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
