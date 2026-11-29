"""Track birds on the Pi as if the video were a live camera, and record every tracker update.

A reader thread plays the file at its own frame rate (25 fps) and keeps only the newest frame, like a
camera; the tracker (YOLO11n NCNN + ByteTrack, persistent) takes the newest frame each time it is free.
So the achieved tracking rate is what the Pi can really sustain. Output, for eval_identity.py:
tracks.csv.gz (frame, video_s, track_id, x1, y1, x2, y2, conf) and summary.json.

    venv/bin/python scripts/pi_identity_track.py model/yolo11n_multisource_480_ncnn_model heldout/091_3_32_1920_008_0_10.mp4 results/pi_identity_cooled/overhead_480 --imgsz 480
"""
from __future__ import annotations

import argparse
import gzip
import json
import subprocess
import threading
import time
from pathlib import Path

import cv2


def temp_c():
    try:
        return int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
    except Exception:
        return None


def throttled():
    try:
        return subprocess.check_output(["vcgencmd", "get_throttled"], text=True).strip()
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("video")
    ap.add_argument("out")
    ap.add_argument("--imgsz", type=int, default=480)
    ap.add_argument("--conf", type=float, default=0.35)
    ap.add_argument("--tracker", default="bytetrack.yaml")
    a = ap.parse_args()
    from ultralytics import YOLO

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(a.video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frame_w, frame_h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    latest = {"frame": None, "idx": -1, "done": False}
    lock = threading.Lock()

    def reader():
        t0 = time.perf_counter()
        i = 0
        while True:
            ok, f = cap.read()
            if not ok:
                break
            with lock:
                latest["frame"], latest["idx"] = f, i
            i += 1
            wait = t0 + i / fps - time.perf_counter()        # play at the video's own speed
            if wait > 0:
                time.sleep(wait)
        with lock:
            latest["done"] = True

    model = YOLO(a.model, task="detect")
    th = threading.Thread(target=reader, daemon=True)
    th.start()
    rows, upd_ms, temps = [], [], []
    last_idx = -1
    t_start = time.perf_counter()
    while True:
        with lock:
            f, idx, done = latest["frame"], latest["idx"], latest["done"]
        if done and idx == last_idx:
            break
        if f is None or idx == last_idx:
            time.sleep(0.002)
            continue
        last_idx = idx
        t0 = time.perf_counter()
        r = model.track(f, persist=True, imgsz=a.imgsz, conf=a.conf, tracker=a.tracker, verbose=False)[0]
        upd_ms.append(1000 * (time.perf_counter() - t0))
        b = r.boxes
        if b is not None and b.id is not None:
            for (x1, y1, x2, y2), tid, c in zip(b.xyxy.tolist(), b.id.int().tolist(), b.conf.tolist()):
                rows.append((idx, round(idx / fps, 3), tid, round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1), round(c, 3)))
        if len(upd_ms) % 25 == 0:
            temps.append(temp_c())
    wall = time.perf_counter() - t_start
    with gzip.open(out / "tracks.csv.gz", "wt") as g:
        g.write("frame,video_s,track_id,x1,y1,x2,y2,conf\n")
        for r in rows:
            g.write(",".join(map(str, r)) + "\n")
    upd_ms.sort()
    s = {"video": a.video, "model": a.model, "imgsz": a.imgsz, "tracker": a.tracker, "conf": a.conf,
         "video_frames": n_frames, "frame_w": frame_w, "frame_h": frame_h, "video_s": round(n_frames / fps, 2), "wall_s": round(wall, 1),
         "updates": len(upd_ms), "achieved_tracking_fps": round(len(upd_ms) / wall, 2),
         "update_ms_median": round(upd_ms[len(upd_ms) // 2], 1), "update_ms_p90": round(upd_ms[int(len(upd_ms) * 0.9)], 1),
         "distinct_track_ids": len({r[2] for r in rows}), "peak_temp_c": max(t for t in temps if t) if temps else None,
         "throttled": throttled()}
    (out / "summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
