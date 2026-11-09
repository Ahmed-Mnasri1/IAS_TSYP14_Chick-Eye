"""Build a YOLO-format eval set from fully labelled Big Broiler clips: 1 frame per second, Out_Of_Sight boxes dropped."""
import sys, csv, os, cv2
from collections import defaultdict
out, stems = sys.argv[1], sys.argv[2:]
for stem in stems:
    gt = defaultdict(list)
    for r in csv.DictReader(open(f"bb/{stem}.csv")):
        if "out_of_sight" in (r.get("actions_ground") or "").lower(): continue
        gt[int(r["frame"])].append([float(r[k]) for k in ("x1","y1","x2","y2")])
    d = f"{out}/{stem}"; os.makedirs(f"{d}/images", exist_ok=True); os.makedirs(f"{d}/labels", exist_ok=True)
    cap = cv2.VideoCapture(f"bb/{stem}.mp4"); i = 0; n = 0
    while True:
        ok, img = cap.read()
        if not ok: break
        i += 1
        if i % 25 or i not in gt: continue
        cv2.imwrite(f"{d}/images/{i:06d}.jpg", img)
        with open(f"{d}/labels/{i:06d}.txt", "w") as f:
            for x1,y1,x2,y2 in gt[i]:
                f.write(f"0 {(x1+x2)/2:.6f} {(y1+y2)/2:.6f} {x2-x1:.6f} {y2-y1:.6f}\n")
        n += 1
    open(f"{out}/{stem}.yaml","w").write(f"path: {os.path.abspath(d)}\ntrain: images\nval: images\nnc: 1\nnames: ['broiler']\n")
    print(stem, n, "frames")
