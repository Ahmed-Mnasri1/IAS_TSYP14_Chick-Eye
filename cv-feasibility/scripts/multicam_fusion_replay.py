"""Replay MVBroTrack's synchronised cameras through the multi-camera fusion and score it on the ground truth.

Each camera runs what a real SPG camera runs: the farm's YOLO model with its own ByteTrack, publishing
contract v1 with its own local track ids. The fusion (edge/spg/multicam) puts them on one floor map.
The dataset's ground-plane ground truth (every bird's true position and id) scores the result.

    cv-feasibility/.venv/Scripts/python cv-feasibility/scripts/multicam_fusion_replay.py \
        cv-feasibility/heldout/mvbrotrack --cams 9 10 11 12 --fps 5 --out cv-feasibility/results/multicam_fusion_sample1

The data: fetch it with scripts/fetch_mvbrotrack.py (sample_1 videos, Calibrations, Reprojection_Masks,
gt_groundplane_sample_1.txt). See docs/multi-camera.md.
"""
from __future__ import annotations

import argparse
import colorsys
import json
import math
import statistics
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "edge"))

from spg.multicam.association import assign  # noqa: E402
from spg.multicam.fusion import FusionEngine  # noqa: E402
from spg.multicam.layout import build_zone  # noqa: E402

T0 = 1_800_000_000.0


# ---------------------------------------------------------------- the dataset
class Grid:
    """MVBroTrack's ground grid (masks and ground truth) -> calibration world metres."""

    def __init__(self, scale: float, ox: float, oy: float):
        self.s, self.ox, self.oy = scale, ox, oy

    def to_world(self, u, v):
        return u * self.s + self.ox, v * self.s + self.oy

    def to_floor(self, u, v):       # our floor frame: metres from the grid's corner
        return u * self.s, v * self.s


def load_camera(d: Path, cam: int):
    b = d / f"Calibrations/cam_{cam}"
    video = next((d / "Multi-View-Tracking/sample_1/videos").glob(f"3_{cam}_*.mp4"))
    cap = cv2.VideoCapture(str(video))
    wh = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    return {"id": cam, "video": video, "cap": cap, "wh": wh, "fps": cap.get(cv2.CAP_PROP_FPS),
            "K": np.loadtxt(b / "intrinsics/cameraMatrix.txt"), "dist": np.loadtxt(b / "intrinsics/distCoeffs.txt"),
            "rvec": np.loadtxt(b / "extrinsics/rvec.txt"), "tvec": np.loadtxt(b / "extrinsics/tvec.txt"),
            "mask": cv2.imread(str(d / f"Reprojection_Masks/cam_{cam}_projected.jpg"), cv2.IMREAD_GRAYSCALE) > 127}


def camera_spec(c: dict, grid: Grid, height_m: float) -> dict:
    """What config/cameras.yaml would hold for this camera, derived from the dataset's calibration:
    floor points (at the height of a bird's centre) and where they land in the undistorted image."""
    R, _ = cv2.Rodrigues(c["rvec"])
    pairs = []
    for v in range(10, 500, 40):
        for u in range(10, 1200, 60):
            if not c["mask"][v, u]:
                continue
            wx, wy = grid.to_world(u, v)
            # MVBroTrack's extrinsics give a negative depth in front of the camera (its world z points
            # up, the camera sits at z ~ +1.6..2 m): the projection is still exact, the mask says what is seen.
            Xc = R @ np.array([wx, wy, height_m]) + c["tvec"]
            p = c["K"] @ (Xc / Xc[2])
            pairs.append({"px": [float(p[0]), float(p[1])], "floor_m": list(map(float, grid.to_floor(u, v)))})
    contours, _ = cv2.findContours(c["mask"].astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    poly = cv2.approxPolyDP(max(contours, key=cv2.contourArea), 3, True).reshape(-1, 2)
    return {"id": str(c["id"]), "frame_wh": list(c["wh"]), "anchor": "center", "pos_sigma_m": 0.06,
            "calibration": pairs, "coverage_m": [list(map(float, grid.to_floor(u, v))) for u, v in poly]}


def load_gt(path: Path, grid: Grid) -> dict[int, dict[int, tuple]]:
    gt: dict[int, dict[int, tuple]] = {}
    for line in path.open():
        f = line.split(",")
        gt.setdefault(int(float(f[0])), {})[int(float(f[1]))] = grid.to_floor(float(f[2]), float(f[3]))
    return gt


def undistort_box(c: dict, box) -> list[float]:
    x, y, w, h = box
    pts = np.array([[[x, y]], [[x + w, y]], [[x + w, y + h]], [[x, y + h]], [[x + w / 2, y + h / 2]]], np.float64)
    u = cv2.undistortPoints(pts, c["K"], c["dist"], P=c["K"]).reshape(-1, 2)
    cx, cy = u[4]
    uw = max(2.0, float(u[:4, 0].max() - u[:4, 0].min()))
    uh = max(2.0, float(u[:4, 1].max() - u[:4, 1].min()))
    return [float(cx - uw / 2), float(cy - uh / 2), uw, uh]   # same centre, undistorted


# ---------------------------------------------------------------- drawing
def colour(gid: int) -> tuple[int, int, int]:
    r, g, b = colorsys.hsv_to_rgb((gid * 0.6180339887) % 1.0, 0.85, 1.0)
    return int(b * 255), int(g * 255), int(r * 255)


def draw_floor(layout, out_map: dict, gt_now: dict, w_px: int) -> np.ndarray:
    k = w_px / layout.width_m
    h_px = int(layout.length_m * k)
    img = np.full((h_px, w_px, 3), 30, np.uint8)
    g = layout.grid
    for j, row in enumerate(out_map["coverage_grid"]):
        for i, ch in enumerate(row):
            shade = {".": 30, "1": 60, "2": 85}.get(ch, 105)
            cv2.rectangle(img, (int(i * g.cell_m * k), int(j * g.cell_m * k)),
                          (int((i + 1) * g.cell_m * k), int((j + 1) * g.cell_m * k)), (shade,) * 3, -1)
    for x, y in gt_now.values():
        cv2.circle(img, (int(x * k), int(y * k)), 3, (140, 140, 140), -1)
    for c in out_map["clusters"]:
        if c["crowd"]:
            cx, cy = c["centre_m"]
            cv2.circle(img, (int(cx * k), int(cy * k)), int(c["radius_m"] * k), (0, 0, 255), 2)
    for b in out_map["birds"]:
        x, y = b["xy_m"]
        p = (int(x * k), int(y * k))
        if b["state"] == "hidden":
            cv2.circle(img, p, 6, colour(b["id"]), 1)
        else:
            cv2.circle(img, p, 6 if len(b["cameras"]) > 1 else 4, colour(b["id"]), -1 if len(b["cameras"]) > 1 else 2)
    return img


# ---------------------------------------------------------------- scoring
def score_step(layout, out_map, gt_now, online, gate_m):
    vis = {gid: p for gid, p in gt_now.items() if layout.cameras_seeing(p, online)}
    multi = {gid for gid, p in vis.items() if len(layout.cameras_seeing(p, online)) >= 2}
    seen = [b for b in out_map["birds"] if b["state"] == "seen"]
    gids, gpts = list(vis), list(vis.values())
    cost = [[math.dist(b["xy_m"], p) if math.dist(b["xy_m"], p) <= gate_m else float("inf") for p in gpts] for b in seen]
    pairs = assign(cost) if seen and gpts else []
    errs = [cost[r][c] for r, c in pairs]
    matched = {gids[c]: seen[r] for r, c in pairs}
    linked = sum(1 for g in multi if g in matched and len(matched[g]["cameras"]) >= 2)
    return {"gt_visible": len(vis), "gt_multi": len(multi), "fused_seen": len(seen), "matched": len(pairs),
            "err": errs, "match": {g: b["id"] for g, b in matched.items()}, "linked_multi": linked}


# ---------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("data", type=Path, help="folder holding MVBroTrack/ (Calibrations, Reprojection_Masks, ...)")
    ap.add_argument("--cams", type=int, nargs="+", default=[9, 10, 11, 12])
    ap.add_argument("--model", default=str(ROOT / "cv-feasibility/model/yolo11n_multisource.pt"))
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--fps", type=float, default=5.0, help="fusion steps per second of video")
    ap.add_argument("--seconds", type=float, default=None)
    ap.add_argument("--grid", type=float, nargs=3, required=True, metavar=("SCALE", "OX", "OY"),
                    help="ground grid -> world metres (see find_grid in the report)")
    ap.add_argument("--bird-height-m", type=float, default=0.08, help="height of a box centre above the floor")
    ap.add_argument("--gate-m", type=float, default=0.25, help="scoring: a fused bird this close to a true one is it")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--video", action="store_true", help="write the side-by-side video")
    a = ap.parse_args()

    from ultralytics import YOLO

    grid = Grid(*a.grid)
    cams = [load_camera(a.data, c) for c in a.cams]
    gt = load_gt(a.data / "Multi-View-Tracking/sample_1/gt_groundplane_sample_1.txt", grid)
    flock = max(len(v) for v in gt.values())
    mc = {"fusion": {"camera_stale_s": 5, "match_gate_m": 0.25, "bird_speed_m_s": 0.3, "reid_gate_max_m": 0.8,
                     "link_break_m": 0.5, "merge_m": 0.15, "merge_frames": 3, "missed_forget_s": 4,
                     "hidden_forget_s": 600, "count_tolerance": 2},
          "crowding": {"cluster_eps_m": 0.3, "min_cluster_birds": 6, "density_ratio_on": 3.0,
                       "gathering_share_on": 0.4, "blind_bridge_m": 0.8, "blind_fill_frac": 0.8,
                       "min_coverage_frac": 0.5},
          "fused_indices": {"wall_margin_m": 0.4, "comfort_nn_m": 0.8}}
    spec = {"expected_birds": flock, "floor": {"width_m": 1200 * grid.s, "length_m": 500 * grid.s},
            "grid_cell_m": 0.1, "cameras": [camera_spec(c, grid, a.bird_height_m) for c in cams]}
    layout = build_zone(1, spec)
    engine = FusionEngine(layout, mc)
    models = {c["id"]: YOLO(a.model) for c in cams}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "layout.json").write_text(json.dumps({"multicam": {**mc, "zones": {1: spec}}}, indent=1))

    fps = cams[0]["fps"]
    step = max(1, round(fps / a.fps))
    n_frames = min(int(c["cap"].get(cv2.CAP_PROP_FRAME_COUNT)) for c in cams)
    if a.seconds:
        n_frames = min(n_frames, int(a.seconds * fps))
    writer = None
    steps, id_history, per_cam_counts = [], {}, []
    t_infer = []
    for f in range(0, n_frames, step):
        frames = {}
        for c in cams:
            c["cap"].set(cv2.CAP_PROP_POS_FRAMES, f)
            ok, img = c["cap"].read()
            if not ok:
                raise SystemExit(f"camera {c['id']} ended at frame {f}")
            frames[c["id"]] = img
        ts = T0 + f / fps
        raw_boxes = {}
        for c in cams:
            t1 = time.perf_counter()
            r = models[c["id"]].track(frames[c["id"]], persist=True, tracker="bytetrack.yaml", imgsz=a.imgsz,
                                      conf=a.conf, verbose=False)[0]
            t_infer.append(time.perf_counter() - t1)
            dets, raw = [], []
            if r.boxes is not None and len(r.boxes):
                ids = r.boxes.id.int().tolist() if r.boxes.id is not None else [None] * len(r.boxes)
                for (x1, y1, x2, y2), tid, cf in zip(r.boxes.xyxy.tolist(), ids, r.boxes.conf.tolist()):
                    box = [x1, y1, x2 - x1, y2 - y1]
                    raw.append((box, tid))
                    dets.append({"box": undistort_box(c, box), "track_id": tid, "confidence": round(cf, 3)})
            raw_boxes[c["id"]] = raw
            engine.on_camera({"contract": "v1", "ts": _iso(ts), "zone": 1, "camera": str(c["id"]),
                              "model": Path(a.model).stem, "bird_count": len(dets), "image_quality": {"ok": True, "reason": None},
                              "activity": None, "frame_wh": list(c["wh"]), "detections": dets, "health_alerts": []})
        out = engine.fuse(ts + 0.1)
        fus, mp = out["vision"]["fusion"], out["map"]
        gt_now = gt.get(f, {})
        s = score_step(layout, mp, gt_now, set(fus["cameras_online"]), a.gate_m)
        for g, gid in s["match"].items():
            id_history.setdefault(g, []).append(gid)
        per_cam_counts.append(sum(len(v) for v in raw_boxes.values()))
        steps.append({"frame": f, **{k: v for k, v in s.items() if k not in ("err", "match")},
                      "err_mean": statistics.mean(s["err"]) if s["err"] else None,
                      "detections_in": fus["detections_in"], "duplicates_removed": fus["duplicates_removed"],
                      "hidden_tracks": fus["hidden_tracks"], "pattern": fus["pattern"],
                      "gathering_share": fus["gathering_share"], "single": fus["single_camera_views"]})
        print(f"frame {f:4d}: cameras {fus['detections_in']:3d} boxes -> {fus['birds_seen']:3d} birds "
              f"(truth in view {s['gt_visible']}), matched {s['matched']}, "
              f"pos err {steps[-1]['err_mean'] or 0:.3f} m, pattern {fus['pattern']}", flush=True)

        if a.video or f == 0 or len(steps) == max(1, (n_frames // step) // 2):
            tiles = []
            link = engine.tracker._by_link
            for c in cams:
                img = frames[c["id"]].copy()
                for box, tid in raw_boxes[c["id"]]:
                    gid = link.get((str(c["id"]), tid))
                    col = colour(gid) if gid is not None else (200, 200, 200)
                    x, y, w, h = map(int, box)
                    cv2.rectangle(img, (x, y), (x + w, y + h), col, 4)
                    if gid is not None:
                        cv2.putText(img, str(gid), (x, y - 6), cv2.FONT_HERSHEY_SIMPLEX, 1.1, col, 3)
                cv2.putText(img, f"cam {c['id']}", (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 4)
                tiles.append(cv2.resize(img, (800, int(800 * c["wh"][1] / c["wh"][0]))))
            while len(tiles) % 2:
                tiles.append(np.zeros_like(tiles[0]))
            th = tiles[0].shape[0]
            tiles = [cv2.resize(t, (800, th)) for t in tiles]
            rows = [np.hstack(tiles[i:i + 2]) for i in range(0, len(tiles), 2)]
            floor = draw_floor(layout, mp, gt_now, 1600)
            cv2.putText(floor, f"fused: {fus['birds_seen']} birds from {fus['detections_in']} boxes | truth {len(gt_now)} | "
                        f"{fus['pattern']}", (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
            frame_out = np.vstack(rows + [floor])
            if a.video:
                if writer is None:
                    writer = cv2.VideoWriter(str(a.out / "fusion_replay.mp4"), cv2.VideoWriter_fourcc(*"mp4v"),
                                             a.fps, (frame_out.shape[1], frame_out.shape[0]))
                writer.write(frame_out)
            if f == 0 or len(steps) == max(1, (n_frames // step) // 2):
                cv2.imwrite(str(a.out / f"fusion_frame_{f:04d}.jpg"), cv2.resize(frame_out, None, fx=0.6, fy=0.6),
                            [cv2.IMWRITE_JPEG_QUALITY, 80])
    if writer:
        writer.release()

    # ---------------------------------------------------------------- summary
    def mean(xs):
        xs = [x for x in xs if x is not None]
        return round(statistics.mean(xs), 3) if xs else None

    switches = sum(sum(1 for p, q in zip(h, h[1:]) if p != q) for h in id_history.values())
    ids_per_bird = mean([len(set(h)) for h in id_history.values()])
    summary = {
        "cameras": a.cams, "steps": len(steps), "fps": a.fps, "flock": flock, "model": Path(a.model).name,
        "imgsz": a.imgsz, "inference_s_per_camera": mean(t_infer),
        "naive_sum_of_camera_counts": mean(per_cam_counts),
        "fused_unique_birds": mean([s["fused_seen"] for s in steps]),
        "truth_birds_in_view": mean([s["gt_visible"] for s in steps]),
        "duplicates_removed": mean([s["duplicates_removed"] for s in steps]),
        "precision": mean([s["matched"] / s["fused_seen"] for s in steps if s["fused_seen"]]),
        "recall": mean([s["matched"] / s["gt_visible"] for s in steps if s["gt_visible"]]),
        "position_error_m": mean([s["err_mean"] for s in steps]),
        "birds_in_overlaps": mean([s["gt_multi"] for s in steps]),
        "overlap_birds_linked_across_cameras": mean([s["linked_multi"] / s["gt_multi"] for s in steps if s["gt_multi"]]),
        "id_switches_per_bird": round(switches / max(1, len(id_history)), 3),
        "global_ids_per_true_bird": ids_per_bird,
        "patterns": {p: sum(1 for s in steps if s["pattern"] == p) for p in {s["pattern"] for s in steps}},
        "coverage_frac": layout.coverage({str(c) for c in a.cams})["covered_frac"],
    }
    (a.out / "steps.json").write_text(json.dumps(steps, indent=1))
    (a.out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


def _iso(ts: float) -> str:
    """Milliseconds: at several frames per second, whole seconds would blur the cameras' timing."""
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


if __name__ == "__main__":
    main()
