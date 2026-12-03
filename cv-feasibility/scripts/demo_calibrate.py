"""Rehearsal check for the jury demo: what the edge will read from the camera, live, every 2 s.

Prints the bird count, the huddling index exactly as the edge computes it with config/demo.yaml
(the fan drops when it stays >= l3.huddling_on for 10 s), and each figure's shape against the others
(posture_watch.py reports a fall at short side or area x1.45 / x1.6). Nothing is published.

    python cv-feasibility/scripts/demo_calibrate.py MODEL 0
    python cv-feasibility/scripts/demo_calibrate.py MODEL 0 --save calib.jpg   # also writes the last annotated frame
    python cv-feasibility/scripts/demo_calibrate.py figures 0 --roi 0.1,0.1,0.9,0.9 --save calib.jpg
                                    # the printed figures, colour detector (figure_detector.py)

Rehearse: spread -> huddle -> spread, then knock one figure over. Tune comfort_nn_frac and
huddling_on in config/demo.yaml until "spread" reads well under the threshold and "huddled" well over.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "edge"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("weights", help="YOLO weights, or 'figures' for the printed-chicken colour detector")
    ap.add_argument("--roi", default="0,0,1,1", help="x0,y0,x1,y1 as frame fractions: the pen floor only")
    ap.add_argument("--figure-calib", default=str(ROOT / "cv-feasibility" / "figures_calib.json"))
    ap.add_argument("--background", default=None, help="photo of the empty pen (figures detector)")
    ap.add_argument("--save-mask", default=None, help="write the figures detector's mask here")
    ap.add_argument("source", help="camera index, RTSP URL or video file")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--conf", type=float, default=0.35)
    ap.add_argument("--every", type=float, default=2.0)
    ap.add_argument("--save", default=None, help="write the last annotated frame here")
    a = ap.parse_args()

    import cv2

    from posture_watch import PostureWatch
    from spg.agent.vision_ingest import VisionIngest
    from spg.config import Config

    cfg = Config.load().with_overlay(ROOT / "config" / "demo.yaml")
    from spg.runtime.edge_main import expected_birds
    expected = expected_birds(cfg, 1)
    on = cfg.agent["l3"]["huddling_on"]
    ingest = VisionIngest(cfg.agent["vision"], 1e9, expected)
    figures = a.weights == "figures"
    if figures:
        from figure_detector import CentroidTracker, FigureDetector

        roi = tuple(float(v) for v in a.roi.split(","))
        detector = FigureDetector(expected=expected, roi=roi, calib_path=a.figure_calib,
                                  background=cv2.imread(a.background) if a.background else None)
        tracker = CentroidTracker()
        watch = PostureWatch(expected_birds=expected, isolation_ratio=2.0, tilt_deg=30.0, shape_needs_isolation=True,
                             isolation_alone_ratio=3.0, flip_compact=(1.45, 1.35))
    else:
        from ultralytics import YOLO

        model = YOLO(a.weights, task="detect")
    cap = cv2.VideoCapture(int(a.source) if a.source.isdigit() else a.source)
    if not cap.isOpened():
        raise SystemExit(f"cannot open {a.source}")
    print(f"expected birds {expected}; fan drops when huddling >= {on} for "
          f"{cfg.agent['l3']['huddling_sustain_s']} s. Ctrl+C to stop.")
    nxt = 0.0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if time.monotonic() < nxt:
                continue
            nxt = time.monotonic() + a.every
            if figures:
                dets = tracker.update(detector.detect(frame))
                ids = [d["track_id"] for d in dets]
            else:
                r = model.track(frame, persist=True, tracker="bytetrack.yaml", imgsz=a.imgsz, conf=a.conf,
                                verbose=False)[0]
                b = r.boxes
                ids = b.id.int().tolist() if b is not None and b.id is not None else []
                dets = []
                for i, (x1, y1, x2, y2) in enumerate(b.xyxy.cpu().numpy() if b is not None else []):
                    dets.append({"box": [float(x1), float(y1), float(x2 - x1), float(y2 - y1)],
                                 "track_id": ids[i] if i < len(ids) else None, "confidence": float(b.conf[i])})
            h, w = frame.shape[:2]
            ingest.update({"contract": "v1", "ts": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
                           "zone": 1, "model": "calib", "bird_count": len(dets), "tracked": len(ids), "immobile": None,
                           "image_quality": {"ok": True, "reason": None}, "activity": None, "regions": None,
                           "frame_wh": [w, h], "detections": dets, "panting_fraction": None, "health_alerts": []},
                          time.time())
            s = ingest.snapshot(time.time())
            hud = s.get("huddling_index")
            shapes = []
            for d in dets:
                sil = d.get("_shape") or PostureWatch.silhouette(frame, d["box"])
                shapes.append(sil or (max(d["box"][2:]), min(d["box"][2:]), d["box"][2] * d["box"][3]))
            parts = []
            for i, (d, (_, short, area)) in enumerate(zip(dets, shapes)):
                others = [x for j, x in enumerate(shapes) if j != i]
                if d.get("_ref"):
                    rs, ra = short / d["_ref"][0], area / d["_ref"][1]
                    parts.append(f"#{d['track_id']}:{rs:.2f}/{ra:.2f}")
                elif len(others) >= 2:
                    rs = short / statistics.median(o[1] for o in others)
                    ra = area / statistics.median(o[2] for o in others)
                    parts.append(f"#{d['track_id']}:{rs:.2f}/{ra:.2f}")
                x, y, bw, bh = (int(v) for v in d["box"])
                cv2.rectangle(frame, (x, y), (x + bw, y + bh), (0, 255, 0), 2)
            verdict = "-" if hud is None else ("HUDDLED" if hud >= on else "spread")
            extra = ""
            if figures:
                apart = watch.isolated(dets)
                extra = (f"  isolated {[dets[i]['track_id'] for i in sorted(apart)]}"
                         f"  figure size {'learned' if detector.ref_area else 'NOT learned: spread the figures'}"
                         + ("  HAND IN VIEW" if detector.occluded else ""))
                fh, fw = frame.shape[:2]
                cv2.rectangle(frame, (int(roi[0] * fw), int(roi[1] * fh)), (int(roi[2] * fw), int(roi[3] * fh)),
                              (255, 160, 0), 2)
            print(f"{time.strftime('%H:%M:%S')} birds {len(dets)}/{expected} [{s['status']}]  "
                  f"huddling {hud if hud is not None else '--'} {verdict}  shape short/area {' '.join(parts)}{extra}",
                  flush=True)
            if a.save:
                cv2.imwrite(a.save, frame)
            if figures and a.save_mask and detector.last_mask is not None:
                cv2.imwrite(a.save_mask, detector.last_mask)
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()


if __name__ == "__main__":
    main()
