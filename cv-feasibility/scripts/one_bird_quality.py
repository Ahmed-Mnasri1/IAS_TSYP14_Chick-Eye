"""One chicken, four frame qualities: what the Raspberry Pi actually tracked.

Reads the Pi's own tracker output (results/pi_identity_cooled, results/pi_substream) on held-out
Big Broiler clip 091 and follows one reference-labelled bird through a 60-second window in each
configuration: 1080p stream or 360p substream, detector input 480 or 320 px.

Outputs (results/one_bird_quality/):
  summary.json  per configuration: tracking fps, share of the bird's sampled frames where the Pi had a box
                on it (IoU >= 0.5), distinct tracker IDs it used, median confidence
  strip.png     the same bird at the same moment in each configuration, with the Pi's box, ID and confidence

Nothing here is re-detected: boxes, IDs and confidences are the Pi's logged outputs. Only the crops are
cut from the source videos for display.

Run: .venv/Scripts/python scripts/one_bird_quality.py [--bird 3556] [--start 120]
"""
import argparse, csv, gzip, json, statistics
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CLIP = "091_3_32_1920_008_0_10"
ANN = ROOT / "heldout/bigbroiler/annotations" / f"{CLIP}.csv"
VIDEOS = {"1080p": ROOT / "heldout/bigbroiler/videos" / f"{CLIP}.mp4",
          "360p": ROOT / "heldout/substream" / f"{CLIP}_360p.mp4"}
CONFIGS = [  # label, stream, detector input, tracks folder
    ("1080p stream · 480 px", "1080p", 480, ROOT / "results/pi_identity_cooled/overhead_480"),
    ("1080p stream · 320 px", "1080p", 320, ROOT / "results/pi_identity_cooled/overhead_320"),
    ("360p substream · 480 px", "360p", 480, ROOT / "results/pi_substream/identity_overhead_480"),
    ("360p substream · 320 px", "360p", 320, ROOT / "results/pi_substream/identity_overhead_320"),
]
W, H, FPS = 1920, 1080, 25.0


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / u if u else 0.0


def load_ann(bird):
    out = {}
    for r in csv.DictReader(open(ANN)):
        if r["track"] == str(bird):
            out[int(r["frame"])] = (float(r["x1"]) * W, float(r["y1"]) * H, float(r["x2"]) * W, float(r["y2"]) * H)
    return out


def load_tracks(folder, stream):
    s = 3.0 if stream == "360p" else 1.0  # substream boxes are in 640x360 pixels
    by_frame = {}
    with gzip.open(folder / "tracks.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            box = tuple(float(r[k]) * s for k in ("x1", "y1", "x2", "y2"))
            by_frame.setdefault(int(r["frame"]), []).append((int(r["track_id"]), box, float(r["conf"])))
    return by_frame


def nearest_ann(ann, fr, tol=2):
    for d in range(tol + 1):
        for f in (fr - d, fr + d):
            if f in ann:
                return ann[f]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bird", type=int, default=3556)
    ap.add_argument("--start", type=float, default=None, help="window start, seconds")
    ap.add_argument("--length", type=float, default=60.0)
    a = ap.parse_args()
    ann = load_ann(a.bird)
    tracks = {c[0]: load_tracks(c[3], c[1]) for c in CONFIGS}
    scores = {c[0]: json.load(open(c[3] / "identity_scores.json")) for c in CONFIGS}

    def window_stats(t0):
        f0, f1 = int(t0 * FPS), int((t0 + a.length) * FPS)
        res = {}
        for label, *_ in CONFIGS:
            fr = [f for f in tracks[label] if f0 <= f < f1]
            seen, hit, ids, confs, per = 0, 0, [], [], {}
            for f in sorted(fr):
                ref = nearest_ann(ann, f)
                if ref is None:
                    continue
                seen += 1
                best = max(tracks[label][f], key=lambda t: iou(t[1], ref), default=None)
                if best and iou(best[1], ref) >= 0.5:
                    hit += 1; ids.append(best[0]); confs.append(best[2]); per[f] = best
            res[label] = dict(updates=len(fr), visible=seen, matched=hit, per=per, ids=ids, confs=confs)
        return res

    if a.start is None:  # pick the window where every configuration sees the bird most often
        best_t, best_v = 0, -1
        for t0 in range(0, 540, 10):
            r = window_stats(t0)
            v = min(x["matched"] / x["visible"] if x["visible"] else 0 for x in r.values())
            if v > best_v:
                best_t, best_v = t0, v
        a.start = best_t
    r = window_stats(a.start)

    # One moment shown for every configuration: a 1080p-stream update the substream runs also sampled closely.
    common = None
    for f in sorted(r[CONFIGS[1][0]]["per"]):
        if all(any(abs(g - f) <= 3 for g in r[c[0]]["per"]) for c in CONFIGS):
            if f > int((a.start + 20) * FPS):
                common = f; break
    common = common or sorted(r[CONFIGS[1][0]]["per"])[0]

    out_dir = ROOT / "results/one_bird_quality"; out_dir.mkdir(parents=True, exist_ok=True)
    shown = {}
    tiles, summary = [], {"clip": CLIP, "bird": a.bird, "window_s": [a.start, a.start + a.length],
                          "shown_frame": common, "shown_s": round(common / FPS, 2), "configs": []}
    ref = nearest_ann(ann, common)
    cx, cy = (ref[0] + ref[2]) / 2, (ref[1] + ref[3]) / 2
    half = 230  # crop half-size in 1080p pixels
    for label, stream, imgsz, folder in CONFIGS:
        x = r[label]
        f = min(x["per"], key=lambda g: abs(g - common))
        tid, box, conf = x["per"][f]
        cap = cv2.VideoCapture(str(VIDEOS[stream])); cap.set(cv2.CAP_PROP_POS_FRAMES, f); ok, img = cap.read(); cap.release()
        s = 3.0 if stream == "360p" else 1.0
        x0, y0 = int(max(0, cx - half) / s), int(max(0, cy - half) / s)
        x1, y1 = int(min(W, cx + half) / s), int(min(H, cy + half) / s)
        crop = img[y0:y1, x0:x1]
        # Show what the detector receives: shrink the whole frame to the detector input, then blow back up.
        k = imgsz / max(img.shape[1], img.shape[0])
        if k < 1:
            small = cv2.resize(crop, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
            crop = cv2.resize(small, (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_NEAREST)
        tile = cv2.resize(crop, (420, 420), interpolation=cv2.INTER_NEAREST)
        sx, sy = 420 / ((x1 - x0) * s), 420 / ((y1 - y0) * s)
        bx = [int((box[0] - x0 * s) * sx), int((box[1] - y0 * s) * sy), int((box[2] - x0 * s) * sx), int((box[3] - y0 * s) * sy)]
        cv2.rectangle(tile, (bx[0], bx[1]), (bx[2], bx[3]), (143, 224, 62), 3)
        tag = f"ID {tid}  {conf:.2f}"
        (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
        ty = max(th + 8, bx[1] - 6)
        cv2.rectangle(tile, (bx[0], ty - th - 8), (bx[0] + tw + 10, ty + 4), (143, 224, 62), -1)
        cv2.putText(tile, tag, (bx[0] + 5, ty - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (6, 7, 4), 2, cv2.LINE_AA)
        tiles.append(tile)
        shown[label] = (f, tid, box, conf, stream, imgsz)
        cv2.imwrite(str(out_dir / f"tile_{stream}_{imgsz}.png"), tile)
        sc = scores[label]
        summary["configs"].append({
            "label": label, "stream": stream, "imgsz": imgsz,
            "pi_tracking_fps_10min": sc["achieved_tracking_fps"],
            "pi_update_ms_median": sc["update_ms_median"],
            "bird_window_updates_with_bird_visible": x["visible"],
            "bird_window_matched": x["matched"],
            "bird_window_coverage": round(x["matched"] / x["visible"], 3) if x["visible"] else None,
            "bird_window_distinct_ids": sorted(set(x["ids"])),
            "bird_window_conf_median": round(statistics.median(x["confs"]), 3) if x["confs"] else None,
            "bird_window_conf_min": round(min(x["confs"]), 3) if x["confs"] else None,
            "shown_id": tid, "shown_conf": round(conf, 3),
            "clip_all_birds_matched_over_visible": sc["matched_over_visible"],
            "clip_correct_at_30s": sc["correct_at_30s"], "clip_correct_at_60s": sc["correct_at_60s"],
        })
    cv2.imwrite(str(out_dir / "strip.png"), np.hstack(tiles))
    summary["zoom"] = zoom_tiles(out_dir, ref, shown)
    json.dump(summary, open(out_dir / "summary.json", "w"), indent=2)
    print(json.dumps(summary, indent=2))


def frame_at(stream, f):
    cap = cv2.VideoCapture(str(VIDEOS[stream])); cap.set(cv2.CAP_PROP_POS_FRAMES, f); ok, img = cap.read(); cap.release()
    return img


def zoom_tiles(out_dir, ref, shown, half=120, size=480):
    """Close-ups for the pitch (zoom_*.png): the bird in the camera's own 1080p frame, then exactly the pixels the
    Pi's detector received in three runs (whole frame shrunk to the detector input, nearest-neighbour blow-up),
    with the Pi's logged box, ID and confidence. 1080p and 360p runs at the same input size look alike to the
    detector, so the 360p · 480 run is left out of the close-ups."""
    cx, cy = (ref[0] + ref[2]) / 2, (ref[1] + ref[3]) / 2
    x0 = int(min(max(cx - half, 0), W - 2 * half)); y0 = int(min(max(cy - half, 0), H - 2 * half))
    bw, bh = ref[2] - ref[0], ref[3] - ref[1]
    out = []
    f0 = shown["1080p stream · 480 px"][0]
    img = frame_at("1080p", f0)[y0:y0 + 2 * half, x0:x0 + 2 * half]
    cv2.imwrite(str(out_dir / "zoom_camera.png"), cv2.resize(img, (size, size), interpolation=cv2.INTER_CUBIC))
    out.append({"tile": "zoom_camera.png", "what": "camera frame, 1080p", "bird_px": [round(bw), round(bh)]})
    for label, name in (("1080p stream · 480 px", "zoom_1080p_480.png"), ("1080p stream · 320 px", "zoom_1080p_320.png"),
                        ("360p substream · 320 px", "zoom_360p_320.png")):
        f, tid, box, conf, stream, imgsz = shown[label]
        full = frame_at(stream, f)
        k = imgsz / full.shape[1]
        kk = imgsz / W  # 1080p pixel -> detector pixel, for both streams
        small = cv2.resize(full, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        sx0, sy0, n = int(round(x0 * kk)), int(round(y0 * kk)), int(round(2 * half * kk))
        crop = small[sy0:sy0 + n, sx0:sx0 + n]
        tile = cv2.resize(crop, (size, size), interpolation=cv2.INTER_NEAREST)
        m = size / n
        b = [int((box[0] * kk - sx0) * m), int((box[1] * kk - sy0) * m), int((box[2] * kk - sx0) * m), int((box[3] * kk - sy0) * m)]
        cv2.rectangle(tile, (b[0], b[1]), (b[2], b[3]), (143, 224, 62), 4)
        tag = f"ID {tid}  {conf:.2f}"
        (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)
        ty = max(th + 10, b[1] - 6)
        cv2.rectangle(tile, (b[0] - 2, ty - th - 10), (b[0] + tw + 12, ty + 4), (143, 224, 62), -1)
        cv2.putText(tile, tag, (b[0] + 5, ty - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (6, 7, 4), 2, cv2.LINE_AA)
        cv2.imwrite(str(out_dir / name), tile)
        out.append({"tile": name, "what": label, "frame": f, "bird_px": [round(bw * kk), round(bh * kk)], "id": tid, "conf": round(conf, 3)})
    return out


if __name__ == "__main__":
    main()
