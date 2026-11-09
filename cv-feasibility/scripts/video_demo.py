"""Run the detector + tracker on a real video and save what it sees.

Same pipeline as video_test.py (YOLO + ByteTrack + 3-zone optical-flow activity + 30-s immobility flag),
but it annotates the WHOLE processed span, runs on CPU or GPU, and can overlay ground-truth boxes
from a Big Broiler annotation CSV so the model can be compared with the truth frame by frame.

Usage:
  python video_demo.py <weights> <video> <out_dir> [--seconds 180] [--fps 5] [--device cpu]
                       [--gt big_broiler.csv] [--conf 0.25]

Outputs in <out_dir>: annotated.mp4, timeseries.csv, timeseries.png, summary.json
Colours: blue = tracked bird, red = flagged immobile, thin green = ground truth (if --gt).
"""

import argparse, os, csv, json, time, statistics, shutil, subprocess
from collections import defaultdict, deque
import cv2
import numpy as np
from ultralytics import YOLO

IMMOBILE_S, MOVE_FRAC, ZONES = 30, 0.25, 3


def load_gt(path):
    gt = defaultdict(list)  # frame (1-based) -> [(x1,y1,x2,y2) normalised]
    for r in csv.DictReader(open(path)):
        if "out_of_sight" in (r.get("actions_ground") or "").lower():
            continue
        gt[int(r["frame"])].append(tuple(float(r[k]) for k in ("x1", "y1", "x2", "y2")))
    return gt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("weights"), ap.add_argument("video"), ap.add_argument("out_dir")
    ap.add_argument("--seconds", type=float, default=180)
    ap.add_argument("--fps", type=float, default=5)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--gt", default=None)
    ap.add_argument("--conf", type=float, default=0.25)
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)

    gt = load_gt(a.gt) if a.gt else None
    cap = cv2.VideoCapture(a.video)
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 25
    step = max(1, round(src_fps / a.fps))
    model = YOLO(a.weights)
    half = a.device != "cpu"

    hist = defaultdict(deque)
    first_seen, last_seen = {}, {}
    rows, proc_ms = [], []
    prev_small, writer = None, None
    raw_path = os.path.join(a.out_dir, "annotated_raw.mp4")
    frame_idx, t_wall0 = 0, time.perf_counter()

    while True:
        ok, frame = cap.read()
        if not ok or frame_idx / src_fps > a.seconds:
            break
        if frame_idx % step:
            frame_idx += 1
            continue
        t = frame_idx / src_fps
        H, W = frame.shape[:2]
        t0 = time.perf_counter()
        r = model.track(frame, persist=True, tracker="bytetrack.yaml", imgsz=640, conf=a.conf,
                        max_det=1500, half=half, device=a.device, verbose=False)[0]

        small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (480, 270))
        if prev_small is not None:
            flow = cv2.calcOpticalFlowFarneback(prev_small, small, None, 0.5, 3, 15, 3, 5, 1.2, 0)
            mag = np.linalg.norm(flow, axis=2)
            act = [float(z.mean()) for z in np.array_split(mag, ZONES, axis=1)]
        else:
            act = [0.0] * ZONES
        prev_small = small

        boxes = r.boxes
        ids = boxes.id.int().tolist() if boxes.id is not None else []
        xyxy = boxes.xyxy.cpu().numpy() if len(boxes) else np.zeros((0, 4))
        immobile = set()
        for tid, (x1, y1, x2, y2) in zip(ids, xyxy[: len(ids)]):
            h = hist[tid]
            h.append((t, (x1 + x2) / 2, (y1 + y2) / 2, float(np.hypot(x2 - x1, y2 - y1))))
            while h and t - h[0][0] > IMMOBILE_S:
                h.popleft()
            first_seen.setdefault(tid, t)
            last_seen[tid] = t
            if t - first_seen[tid] >= IMMOBILE_S and h[-1][0] - h[0][0] >= 0.9 * IMMOBILE_S:
                pts = np.array([(p[1], p[2]) for p in h])
                if np.linalg.norm(pts - pts.mean(0), axis=1).max() < MOVE_FRAC * statistics.median(p[3] for p in h):
                    immobile.add(tid)
        proc_ms.append((time.perf_counter() - t0) * 1000)

        g = gt.get(frame_idx + 1, []) if gt is not None else []
        zone_counts = [0] * ZONES
        for x1, y1, x2, y2 in xyxy:
            zone_counts[min(ZONES - 1, int(((x1 + x2) / 2) / W * ZONES))] += 1
        rows.append([round(t, 2), len(boxes), len(ids), len(immobile), len(g) if gt is not None else ""]
                    + zone_counts + [round(v, 3) for v in act])

        vis = frame.copy()
        lw = max(2, W // 640)
        for x1, y1, x2, y2 in g:
            cv2.rectangle(vis, (int(x1 * W), int(y1 * H)), (int(x2 * W), int(y2 * H)), (0, 255, 0), max(1, lw // 2))
        for tid, (x1, y1, x2, y2) in zip(ids, xyxy[: len(ids)]):
            col = (0, 0, 255) if tid in immobile else (255, 128, 0)
            cv2.rectangle(vis, (int(x1), int(y1)), (int(x2), int(y2)), col, lw)
            cv2.putText(vis, str(tid), (int(x1), int(y1) - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4 * lw, col, max(1, lw // 2))
        label = f"t={t:5.1f}s  model={len(boxes)}  immobile={len(immobile)}"
        if gt is not None:
            label += f"  truth={len(g)}"
        cv2.rectangle(vis, (0, 0), (W, int(40 * lw / 2) + 20), (0, 0, 0), -1)
        cv2.putText(vis, label, (15, int(30 * lw / 2) + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * lw, (0, 255, 255), lw)
        out_w = 1280
        vis = cv2.resize(vis, (out_w, int(out_w * H / W) // 2 * 2))
        if writer is None:
            writer = cv2.VideoWriter(raw_path, cv2.VideoWriter_fourcc(*"mp4v"), a.fps, vis.shape[1::-1])
        writer.write(vis)
        frame_idx += 1

    wall = time.perf_counter() - t_wall0
    writer.release()
    cap.release()

    # re-encode to H.264 so any player (and VS Code) can open it
    final = os.path.join(a.out_dir, "annotated.mp4")
    ff = shutil.which("ffmpeg")
    if ff and subprocess.run([ff, "-y", "-loglevel", "error", "-i", raw_path, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                              "-crf", "23", final]).returncode == 0:
        os.remove(raw_path)
    else:
        os.replace(raw_path, final)

    life = [last_seen[k] - first_seen[k] for k in first_seen] or [0]
    summary = {
        "video": os.path.basename(a.video), "weights": os.path.basename(a.weights), "device": a.device,
        "sample_fps": a.fps, "video_seconds_processed": rows[-1][0] if rows else 0,
        "wall_seconds": round(wall, 1), "real_time_factor": round(wall / max(rows[-1][0], 1e-6), 2) if rows else None,
        "per_frame_ms_median": round(statistics.median(proc_ms), 1),
        "birds_per_frame_median": statistics.median(r[1] for r in rows),
        "track_ids_created": len(first_seen),
        "track_lifetime_s_median": round(statistics.median(life), 1),
        "immobile_median_after_30s": statistics.median([r[3] for r in rows if r[0] > IMMOBILE_S] or [0]),
    }
    if gt is not None:
        summary["truth_birds_per_frame_median"] = statistics.median(r[4] for r in rows)
        summary["count_error_mean"] = round(statistics.mean(abs(r[1] - r[4]) for r in rows), 2)
    json.dump(summary, open(os.path.join(a.out_dir, "summary.json"), "w"), indent=1)

    with open(os.path.join(a.out_dir, "timeseries.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "detections", "tracked", "immobile", "truth"]
                   + [f"count_z{i+1}" for i in range(ZONES)] + [f"activity_z{i+1}" for i in range(ZONES)])
        w.writerows(rows)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t = [r[0] for r in rows]
    fig, ax = plt.subplots(3, 1, figsize=(11, 7.5), sharex=True)
    ax[0].plot(t, [r[1] for r in rows], label="model detections", color="tab:blue")
    if gt is not None:
        ax[0].plot(t, [r[4] for r in rows], label="ground truth", color="tab:green", ls="--")
    ax[0].set_ylabel("birds"); ax[0].legend(); ax[0].set_ylim(bottom=0)
    for i in range(ZONES):
        ax[1].plot(t, [r[5 + ZONES + i] for r in rows], label=f"zone {i+1}")
    ax[1].set_ylabel("activity (flow px)"); ax[1].legend()
    ax[2].plot(t, [r[3] for r in rows], color="tab:red")
    ax[2].set_ylabel("immobile flags"); ax[2].set_xlabel("video time (s)")
    fig.suptitle(f"{os.path.basename(a.video)} · {os.path.basename(a.weights)}")
    fig.tight_layout()
    fig.savefig(os.path.join(a.out_dir, "timeseries.png"), dpi=110)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
