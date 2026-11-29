"""Check pilot_twin.py's colour identity on REAL farm video before the pilot chicks are marked.

MVBroTrack sample 1, camera 10 (a real commercial broiler pen, 30 s, 130 birds). Five real birds get a
synthetic livestock-marker patch painted on their back in every frame, using the dataset's ground-truth
boxes: a blotchy, partly transparent patch with pixel noise, not a flat disc. The real detector then
runs, pilot_twin assigns colours, and the ground truth scores each assignment:

  correct     the colour went to the painted bird (IoU >= 0.3 with its ground-truth box)
  wrong bird  the colour went to another bird
  missed      the painted bird is in the frame but got no colour
  ghost       on the same frames WITHOUT paint, a colour was assigned at all (false identity)

This tests the colour pipeline on real feathers, litter and lighting. It does not test real spray
paint, which fades and smears: redo the check on the first pilot recording (urgent.md plan A).

    cv-feasibility/.venv/Scripts/python cv-feasibility/scripts/pilot_twin_markcheck.py
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pilot_twin import DEFAULT_PALETTE, PenTwin, assign_colours, colour_scores, detect, white_balance  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MV = ROOT / "heldout" / "mvbrotrack" / "Multi-View-Tracking" / "sample_1"
VIDEO = MV / "videos" / "3_10_2023-04-22_15_05_00_15_05_30.mp4"
GT = MV / "image_tracks" / "gt_df_sample_1_cam_10.txt"
PAINT_BGR = {"red": (35, 30, 200), "yellow": (30, 200, 225), "green": (60, 170, 50), "blue": (190, 100, 30),
             "purple": (160, 50, 140)}


def iou(a, b):
    ax0, ay0, aw, ah = a
    bx0, by0, bw, bh = b
    ix = max(0.0, min(ax0 + aw, bx0 + bw) - max(ax0, bx0))
    iy = max(0.0, min(ay0 + ah, by0 + bh) - max(ay0, by0))
    inter = ix * iy
    return inter / (aw * ah + bw * bh - inter + 1e-9)


def paint(frame, box, bgr, rng):
    """Blotchy, partly transparent mark with pixel noise, drawn only inside the bird's box."""
    x, y, w, h = (int(round(v)) for v in box)
    H, W = frame.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return
    roi = frame[y0:y1, x0:x1]
    overlay = roi.copy()
    cx, cy = x + w / 2 - x0, y + h / 2 - y0
    rx, ry = max(3, w * 0.22), max(3, h * 0.22)
    for _ in range(4):                       # a blotch of overlapping ellipses, like a spray mark
        ox, oy = rng.normal(0, rx * 0.3), rng.normal(0, ry * 0.3)
        cv2.ellipse(overlay, (int(cx + ox), int(cy + oy)), (int(rx * rng.uniform(0.6, 1.0)),
                    int(ry * rng.uniform(0.6, 1.0))), rng.uniform(0, 180), 0, 360, bgr, -1)
    mask = np.any(overlay != roi, axis=2)
    mixed = (0.75 * overlay.astype(np.float32) + 0.25 * roi.astype(np.float32)
             + rng.normal(0, 18, roi.shape).astype(np.float32))
    roi[mask] = np.clip(mixed, 0, 255).astype(np.uint8)[mask]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample-fps", type=float, default=5.0)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--out", help="default: results/pilot_twin/markcheck_default or markcheck_robust")
    ap.add_argument("--robust", action="store_true",
                    help="white balance + back-minus-rim scoring (tested: worse on this footage)")
    a = ap.parse_args(argv)
    from ultralytics import YOLO

    out = Path(a.out or ROOT / "results" / "pilot_twin" / ("markcheck_robust" if a.robust else "markcheck_default"))
    out.mkdir(parents=True, exist_ok=True)
    gt = np.loadtxt(GT, delimiter=",")
    by_frame = {}
    for f, tid, x, y, w, h, *_ in gt:
        by_frame.setdefault(int(f), {})[int(tid)] = (x, y, w, h)
    ids, counts = np.unique(gt[:, 1], return_counts=True)
    full = ids[counts >= counts.max() * 0.95]
    rng = np.random.default_rng(7)
    # five birds spread over the image: pick by x position quintiles of their first box
    first = sorted(full, key=lambda i: by_frame[0].get(int(i), (0, 0, 0, 0))[0])
    chosen = [int(first[int(k * (len(first) - 1) / 4)]) for k in range(5)]
    colours = list(DEFAULT_PALETTE)
    mark = dict(zip(colours, chosen))
    model = YOLO(str(ROOT / "model" / "yolo11n_multisource.pt"))
    cap = cv2.VideoCapture(str(VIDEO))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    step = max(1, int(round(fps / a.sample_fps)))
    twin = PenTwin(colours, {})
    tally = {"correct": 0, "wrong_bird": 0, "missed": 0, "not_detected": 0, "ghost": 0, "samples": 0}
    per_colour = {c: {"correct": 0, "wrong_bird": 0, "missed": 0} for c in colours}
    last_pos: dict = {}
    last_pos_clean: dict = {}
    writer = None
    i = 0
    t0 = time.time()
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % step:
            i += 1
            continue
        now = i / fps
        boxes = by_frame.get(i, {})
        clean = frame.copy()
        for c, tid in mark.items():
            if tid in boxes:
                paint(frame, boxes[tid], PAINT_BGR[c], rng)
        for img, lp, painted in ((frame, last_pos, True), (clean, last_pos_clean, False)):
            dets = detect(model, img, a.imgsz, 0.25)
            src = white_balance(img) if a.robust else img
            for d in dets:
                x, y, w, h = (int(max(0, v)) for v in d["box"])
                d["scores"] = colour_scores(src[y:y + h, x:x + w], DEFAULT_PALETTE, contrast=a.robust)
            pick = assign_colours([d["scores"] for d in dets], [d["centre"] for d in dets], lp, now,
                                  min_score=0.03, max_speed_px_s=150.0)
            for c, j in pick.items():
                lp[c] = (*dets[j]["centre"], now)
            if not painted:
                tally["ghost"] += len(pick)
                continue
            assigned = {c: {**dets[j], "score": dets[j]["scores"][c]} for c, j in pick.items()}
            twin.step(now, assigned, None, (None, None))
            for c, tid in mark.items():
                g = boxes.get(tid)
                if g is None:
                    continue
                if not any(iou(d["box"], g) >= 0.3 for d in dets):
                    tally["not_detected"] += 1
                    continue
                if c not in pick:
                    tally["missed"] += 1
                    per_colour[c]["missed"] += 1
                elif iou(dets[pick[c]]["box"], g) >= 0.3:
                    tally["correct"] += 1
                    per_colour[c]["correct"] += 1
                else:
                    tally["wrong_bird"] += 1
                    per_colour[c]["wrong_bird"] += 1
            if writer is None:
                writer = cv2.VideoWriter(str(out / "markcheck.mp4"), cv2.VideoWriter_fourcc(*"mp4v"),
                                         a.sample_fps, (frame.shape[1] // 2, frame.shape[0] // 2))
            vis = frame.copy()
            for c, d in assigned.items():
                x, y, w, h = (int(v) for v in d["box"])
                cv2.rectangle(vis, (x, y), (x + w, y + h), PAINT_BGR[c], 3)
                cv2.putText(vis, c, (x, max(16, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, PAINT_BGR[c], 2)
            writer.write(cv2.resize(vis, (vis.shape[1] // 2, vis.shape[0] // 2)))
            if tally["samples"] == 60:
                cv2.imwrite(str(out / "markcheck_frame.jpg"), vis)
        tally["samples"] += 1
        i += 1
    cap.release()
    if writer is not None:
        writer.release()
    judged = tally["correct"] + tally["wrong_bird"] + tally["missed"]
    res = {"label": "REAL VIDEO (MVBroTrack cam 10) + synthetic paint marks",
           "scoring": "white balance + back-minus-rim" if a.robust else "default (whole back, no white balance)",
           "marked_gt_ids": mark,
           "sample_fps": a.sample_fps, "imgsz": a.imgsz, "tally": tally, "per_colour": per_colour,
           "id_accuracy_when_detected": round(tally["correct"] / judged, 3) if judged else None,
           "wrong_bird_rate": round(tally["wrong_bird"] / judged, 3) if judged else None,
           # on frames without our paint; the farm's own birds already carry real pink and blue spray
           # marks, so part of these are real marks, not invented colour
           "assignments_per_frame_without_our_paint": round(tally["ghost"] / max(1, tally["samples"]), 3),
           "detector_miss_rate_on_marked_birds": round(tally["not_detected"] / max(1, judged + tally["not_detected"]), 3),
           "twin_summary": twin.summary(), "wall_s": round(time.time() - t0, 1)}
    (out / "markcheck.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "twin_summary"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
