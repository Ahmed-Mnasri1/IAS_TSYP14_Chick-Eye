"""Pi Camera (CSI, libcamera) snapshot -> detector, for checking what the model sees on the bench.

OpenCV cannot open the CSI camera on Debian 13 (libcamera, no V4L2 colour stream), so each shot is
taken with rpicam-still and then run through the YOLO model. Prints the count and each box's
confidence and size, and writes an annotated copy next to the shot.

    python pi_cam_snap_detect.py MODEL --imgsz 320 --tag spread
    python pi_cam_snap_detect.py MODEL --image shot.jpg          # re-run on an existing image
"""
from __future__ import annotations

import argparse
import subprocess
import time
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("weights")
    ap.add_argument("--imgsz", type=int, nargs="+", default=[320])
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--width", type=int, default=1640)
    ap.add_argument("--height", type=int, default=1232)
    ap.add_argument("--image", default=None, help="use this image instead of taking a shot")
    ap.add_argument("--tag", default="shot")
    ap.add_argument("--out", default="camtest")
    ap.add_argument("--rotate", type=int, default=0, choices=[0, 180], help="rpicam-still --rotation")
    a = ap.parse_args()

    import cv2
    from ultralytics import YOLO

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.image:
        img_path = Path(a.image)
    else:
        img_path = out / f"{a.tag}_{time.strftime('%H%M%S')}.jpg"
        subprocess.run(["rpicam-still", "-n", "-t", "1200", "--width", str(a.width), "--height", str(a.height),
                        "--rotation", str(a.rotate), "-o", str(img_path)], check=True, capture_output=True)
    frame = cv2.imread(str(img_path))
    if frame is None:
        raise SystemExit(f"cannot read {img_path}")
    model = YOLO(a.weights, task="detect")
    for sz in a.imgsz:
        t0 = time.perf_counter()
        r = model.predict(frame, imgsz=sz, conf=a.conf, verbose=False)[0]
        ms = (time.perf_counter() - t0) * 1000
        boxes = r.boxes
        confs = sorted((float(c) for c in boxes.conf), reverse=True)
        print(f"[{img_path.name}] imgsz {sz}: {len(confs)} boxes >= {a.conf} in {ms:.0f} ms; "
              f"conf {[round(c, 2) for c in confs]}")
        for (x1, y1, x2, y2), c in zip(boxes.xyxy.tolist(), boxes.conf.tolist()):
            print(f"    box {int(x2 - x1)}x{int(y2 - y1)} px at ({int(x1)},{int(y1)}) conf {c:.2f}")
        ann = r.plot(line_width=3)
        cv2.imwrite(str(img_path.with_name(f"{img_path.stem}_det{sz}.jpg")), ann)


if __name__ == "__main__":
    main()
