"""Cut the barn phone clip into the loop's shots and burn our detector's output into the close-up.

  python tools/prep_footage.py SOURCE.mp4        (run with cv-feasibility/.venv's Python, from pitch/qna_loop)

Shots (source seconds): wide 0.3-5.0, freeze frame at 3.8, wide 10.8-15.3,
feeder 23.2-26.1 slowed to 0.75x, close-up 17.1-19.2 slowed to 0.55x (time to read the captions) (the sharp part: the rest is pan blur, measured with a
Laplacian sharpness check). The 5.5-10.5 s pan (feed sacks, ceiling) is not used.
Boxes: YOLO11n multi-source (cv-feasibility/model/yolo11n_multisource.pt) + ByteTrack, 960 px, confidence 0.5,
drawn as they come out of the model, nothing hand-placed. No ID numbers: a handheld phone moves too much for
stable IDs (the tracker is built for a fixed camera).
"""
import json, subprocess, sys
from pathlib import Path

import cv2

HERE = Path(__file__).resolve().parents[1]
ASSETS = HERE / "assets"
MODEL = HERE.parents[1] / "cv-feasibility/model/yolo11n_multisource.pt"
GREEN = (143, 224, 62)  # BGR of #3ee08f


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def cut(src, t0, t1, out, slow=1.0):
    ff("-ss", str(t0), "-to", str(t1), "-i", src, "-an", "-vf", f"setpts={slow}*PTS,scale=1920:1080,fps=30",
       "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out))


def boxed(src_cut, out, stats):
    from ultralytics import YOLO
    m = YOLO(str(MODEL))
    cap = cv2.VideoCapture(str(src_cut))
    w = cv2.VideoWriter(str(out.with_suffix(".raw.mp4")), cv2.VideoWriter_fourcc(*"mp4v"), 30, (1920, 1080))
    counts, ids = [], set()
    while True:
        ok, f = cap.read()
        if not ok:
            break
        r = m.track(f, imgsz=960, conf=0.5, persist=True, tracker="bytetrack.yaml", verbose=False, max_det=1000)[0]
        n = 0
        for b in r.boxes:
            x1, y1, x2, y2 = map(int, b.xyxy[0])
            tid = int(b.id[0]) if b.id is not None else None
            n += 1
            if tid is not None:
                ids.add(tid)
            # Corner brackets, like the deck's lock-on box.
            L = max(10, min(x2 - x1, y2 - y1) // 4)
            for (px, py, dx, dy) in ((x1, y1, 1, 1), (x2, y1, -1, 1), (x1, y2, 1, -1), (x2, y2, -1, -1)):
                cv2.line(f, (px, py), (px + dx * L, py), GREEN, 3, cv2.LINE_AA)
                cv2.line(f, (px, py), (px, py + dy * L), GREEN, 3, cv2.LINE_AA)
            if False:  # IDs not shown, see the docstring
                tag = f"#{tid}"
                (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                cv2.rectangle(f, (x1, y1 - th - 10), (x1 + tw + 10, y1), GREEN, -1)
                cv2.putText(f, tag, (x1 + 5, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (6, 7, 4), 2, cv2.LINE_AA)
        counts.append(n)
        w.write(f)
    w.release()
    ff("-i", str(out.with_suffix(".raw.mp4")), "-c:v", "libx264", "-crf", "20", "-preset", "medium",
       "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out))
    out.with_suffix(".raw.mp4").unlink()
    stats.update(frames=len(counts), boxes_median=sorted(counts)[len(counts) // 2], boxes_min=min(counts),
                 boxes_max=max(counts), distinct_ids=len(ids))


def main():
    src = sys.argv[1]
    ASSETS.mkdir(exist_ok=True)
    cut(src, 0.3, 5.0, ASSETS / "wide1.mp4")
    ff("-ss", "3.8", "-i", src, "-frames:v", "1", "-vf", "scale=1920:1080", str(ASSETS / "freeze.png"))
    cut(src, 10.8, 15.3, ASSETS / "wide2.mp4")
    cut(src, 23.2, 26.1, ASSETS / "feeder.mp4", slow=1 / 0.75)
    cut(src, 17.1, 19.2, ASSETS / "close_raw.mp4", slow=1 / 0.55)
    stats = {}
    boxed(ASSETS / "close_raw.mp4", ASSETS / "close_boxes.mp4", stats)
    (ASSETS / "close_raw.mp4").unlink()
    (HERE / "detections.json").write_text(json.dumps(stats, indent=2))
    print(stats)


if __name__ == "__main__":
    main()
