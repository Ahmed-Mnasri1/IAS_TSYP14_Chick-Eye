"""Build a multi-source broiler detection dataset in YOLO format (one class: broiler).

Sources
- PIO (already unpacked by the notebook setup): dense commercial houses, overhead, Panama.
- ChickenDet from ChickenVerse (Zenodo 20672799, CC BY-NC-SA 4.0): overhead, several US farms, COCO boxes.
  Train -> train, Validation -> val, Test (commercial house F4, never in train) -> held-out test.
- Big Broiler (imec / Ghent Univ., AGPL-3.0): only the FULLY labelled clips are used, because the other
  clips label only a few focal birds. Frames are sampled from the videos; "Out_Of_Sight" boxes are dropped.
  Clips are split by video, and the holdout clips 092-101 are never trained on.

Every split is written as <root>/<name>/images/*.jpg + <root>/<name>/labels/*.txt.

Usage (from the notebook):
    from multisource_data import prepare_chickendet, prepare_bigbroiler, BB_PLAN
    prepare_chickendet("/content/ms", max_train=2500)
    prepare_bigbroiler("/content/ms", BB_PLAN)
"""

import os, io, csv, json, random, shutil, zipfile, subprocess, urllib.request
from collections import defaultdict

CHICKENDET_URL = "https://zenodo.org/records/20672799/files/ChickenDet.zip?download=1"
BIG_BROILER_URL = "https://datasets.ilabt.imec.be/broilertracking/big-broiler_v1.zip"

# Fully labelled Big Broiler clips, split by video.
#   overhead = setup 3 (one small pen, camera straight down)  · angled = setup 2, all birds tracked
# stride = keep 1 frame every N video frames (videos are 25 fps)
BB_PLAN = {
    "bb_train": dict(stride=75, clips=[
        "086_3_32_1920_010_0_10", "087_3_32_1920_010_0_10", "088_3_32_1920_010_0_10", "089_3_32_1920_010_0_10",
        "049_2_35_1920_011_1_05", "050_2_31_1920_011_1_05", "051_2_29_1920_014_1_05", "052_2_15_1920_014_1_05"]),
    "bb_val": dict(stride=75, clips=["090_3_32_1920_010_0_10", "053_2_26_1910_012_1_05"]),
    "bb_test_overhead": dict(stride=25, keep_video=True, clips=["091_3_32_1920_008_0_10"]),
    "bb_test_angled": dict(stride=25, keep_video=True, clips=[
        "092_2_20_1920_011_1_01", "093_2_22_2688_011_1_01", "094_2_24_2688_005_1_01", "095_2_27_1920_011_1_01",
        "096_2_29_2688_010_1_01", "097_2_31_2688_009_1_01", "098_2_33_2688_011_1_01", "099_2_36_1920_010_1_01",
        "100_2_38_2688_010_1_01", "101_2_40_2688_011_1_01"]),
}


def _sh(cmd):
    return subprocess.run(cmd, shell=True).returncode == 0


# --------------------------------------------------------------------------- ChickenDet (COCO -> YOLO)
def prepare_chickendet(root, max_train=2500, seed=0, zip_path=None):
    """Download ChickenDet, convert COCO boxes to YOLO, subsample Train to max_train images.
    Returns {split_name: n_images}. Skips work if already done."""
    done = os.path.join(root, ".chickendet_ok")
    if os.path.exists(done):
        return json.load(open(done))
    zip_path = zip_path or os.path.join(root, "ChickenDet.zip")
    os.makedirs(root, exist_ok=True)
    if not os.path.exists(zip_path):
        assert _sh(f'wget -q -O "{zip_path}" "{CHICKENDET_URL}"'), "ChickenDet download failed"
    z = zipfile.ZipFile(zip_path)
    names = set(z.namelist())
    out = {}
    for src_split, dst_split in [("Train", "cv_train"), ("Validation", "cv_val"), ("Test", "cv_test")]:
        coco = json.loads(z.read(f"annotations/instances_{src_split}.json"))
        boxes = defaultdict(list)
        for a in coco["annotations"]:  # all instances are chickens; iscrowd is set on them, so do not filter it
            boxes[a["image_id"]].append(a["bbox"])
        imgs = coco["images"]
        if src_split == "Train" and max_train and len(imgs) > max_train:
            imgs = random.Random(seed).sample(imgs, max_train)
        di, dl = os.path.join(root, dst_split, "images"), os.path.join(root, dst_split, "labels")
        os.makedirs(di, exist_ok=True), os.makedirs(dl, exist_ok=True)
        n = 0
        for im in imgs:
            member = f"images/{src_split}/{im['file_name']}"
            if member not in names:
                continue
            stem = os.path.splitext(os.path.basename(im["file_name"]))[0]
            with z.open(member) as s, open(os.path.join(di, stem + ".jpg"), "wb") as d:
                shutil.copyfileobj(s, d)
            W, H = im["width"], im["height"]
            with open(os.path.join(dl, stem + ".txt"), "w") as f:
                for x, y, w, h in boxes[im["id"]]:
                    x1, y1, x2, y2 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
                    if x2 - x1 < 2 or y2 - y1 < 2:
                        continue
                    f.write(f"0 {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}\n")
            n += 1
        out[dst_split] = n
        print(f"ChickenDet {src_split:<10} -> {dst_split}: {n} images", flush=True)
    z.close()
    os.remove(zip_path)
    json.dump(out, open(done, "w"))
    return out


# --------------------------------------------------------------------------- Big Broiler (video -> frames)
def _open_remote_zip(url):
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from bb_httpzip import open_zip  # reads single members of the 33 GB zip with HTTP range requests
    return open_zip(url)


def _extract_frames(video, ann_csv, di, dl, stem, stride):
    import cv2
    gt = defaultdict(list)
    for r in csv.DictReader(open(ann_csv)):
        if "out_of_sight" in (r.get("actions_ground") or "").lower():
            continue
        gt[int(r["frame"])].append([float(r[k]) for k in ("x1", "y1", "x2", "y2")])
    cap = cv2.VideoCapture(video)
    i = n = 0
    while True:
        ok, img = cap.read()
        if not ok:
            break
        i += 1  # annotation frames are 1-based
        if i % stride or i not in gt:
            continue
        name = f"{stem}_{i:06d}"
        cv2.imwrite(os.path.join(di, name + ".jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
        with open(os.path.join(dl, name + ".txt"), "w") as f:
            for x1, y1, x2, y2 in gt[i]:
                x1, y1, x2, y2 = max(0, x1), max(0, y1), min(1, x2), min(1, y2)
                if x2 > x1 and y2 > y1:
                    f.write(f"0 {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}\n")
        n += 1
    cap.release()
    return n


def prepare_bigbroiler(root, plan=BB_PLAN, cache=None):
    """Fetch only the planned clips from the Big Broiler zip, sample frames, write YOLO labels.
    Videos of test splits are kept in <root>/bb_videos for the video demo. Returns {split: n_images}."""
    done = os.path.join(root, ".bigbroiler_ok")
    if os.path.exists(done):
        return json.load(open(done))
    cache = cache or os.path.join(root, "bb_videos")
    os.makedirs(cache, exist_ok=True)
    z = _open_remote_zip(BIG_BROILER_URL)
    out = {}
    for split, cfg in plan.items():
        di, dl = os.path.join(root, split, "images"), os.path.join(root, split, "labels")
        os.makedirs(di, exist_ok=True), os.makedirs(dl, exist_ok=True)
        total = 0
        for stem in cfg["clips"]:
            paths = {}
            for kind, ext in [("annotations", "csv"), ("videos", "mp4")]:
                p = os.path.join(cache, f"{stem}.{ext}")
                if not os.path.exists(p):
                    with z.open(f"big-broiler/{kind}/{stem}.{ext}") as s, open(p + ".part", "wb") as d:
                        shutil.copyfileobj(s, d, 1 << 22)
                    os.replace(p + ".part", p)
                paths[ext] = p
            n = _extract_frames(paths["mp4"], paths["csv"], di, dl, stem, cfg["stride"])
            if not cfg.get("keep_video"):
                os.remove(paths["mp4"])
            total += n
            print(f"Big Broiler {split:<17} {stem}: {n} frames", flush=True)
        out[split] = total
    json.dump(out, open(done, "w"))
    return out


def write_yaml(path, root, train, val):
    """Ultralytics data yaml with several image folders per split (absolute paths)."""
    lines = ["train:"] + [f"  - {os.path.join(root, s, 'images') if not os.path.isabs(s) else s}" for s in train]
    lines += ["val:"] + [f"  - {os.path.join(root, s, 'images') if not os.path.isabs(s) else s}" for s in val]
    lines += ["nc: 1", "names: ['broiler']"]
    open(path, "w").write("\n".join(lines) + "\n")
    return path


def single_yaml(path, images_dir):
    """Data yaml for evaluating on one folder."""
    open(path, "w").write(f"train: {images_dir}\nval: {images_dir}\nnc: 1\nnames: ['broiler']\n")
    return path
