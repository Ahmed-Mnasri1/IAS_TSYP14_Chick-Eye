"""Evaluate a detector on PIO val: mAP, counting error, zero-shot COCO baseline, latency.

Usage: python evaluate.py <data.yaml> <images_val_dir> <labels_val_dir> <weights> <test2025_dir> <out_dir> [clean_val.yaml]
"""

import sys, os, glob, json, time, statistics
from ultralytics import YOLO


def main():
    data, img_dir, lbl_dir, weights, test_dir, out_dir = sys.argv[1:7]
    os.makedirs(out_dir, exist_ok=True)
    res = {}

    # 1) Standard detection metrics on the official val split
    m = YOLO(weights)
    v = m.val(
        data=data,
        imgsz=640,
        batch=2,
        max_det=1500,
        device=0,
        half=True,
        plots=False,
        verbose=False,
        workers=0,
    )
    res["val_mAP50"] = round(float(v.box.map50), 3)
    res["val_mAP50_95"] = round(float(v.box.map), 3)
    res["val_precision"] = round(float(v.box.mp), 3)
    res["val_recall"] = round(float(v.box.mr), 3)
    if len(sys.argv) > 7:  # leakage-free subset: no near-duplicate of any train image
        vc = m.val(
            data=sys.argv[7],
            imgsz=640,
            batch=2,
            max_det=1500,
            device=0,
            half=True,
            plots=False,
            verbose=False,
            workers=0,
        )
        res["clean_val_mAP50"] = round(float(vc.box.map50), 3)
        res["clean_val_mAP50_95"] = round(float(vc.box.map), 3)

    def gt_count(img):
        p = os.path.join(lbl_dir, os.path.splitext(os.path.basename(img))[0] + ".txt")
        return sum(1 for _ in open(p)) if os.path.exists(p) else 0

    imgs = sorted(glob.glob(os.path.join(img_dir, "*.jpg")))

    # 2) Counting error per environment (C = commercial, P = prototype)
    def count_errors(model, classes=None, subset=imgs):
        errs = {"C": [], "P": [], "all": []}
        rel = []
        for p in subset:
            n_pred = len(
                model.predict(
                    p,
                    imgsz=640,
                    conf=0.25,
                    max_det=1500,
                    device=0,
                    half=True,
                    classes=classes,
                    verbose=False,
                )[0].boxes
            )
            n_gt = gt_count(p)
            e = abs(n_pred - n_gt)
            env = os.path.basename(p)[0]
            errs.setdefault(env, []).append(e)
            errs["all"].append(e)
            if n_gt:
                rel.append(e / n_gt)
        return {k: round(statistics.mean(x), 1) for k, x in errs.items() if x}, round(
            100 * statistics.mean(rel), 1
        )

    mae, mape = count_errors(m)
    res["count_MAE_birds"] = mae
    res["count_MAPE_pct"] = mape
    res["gt_birds_per_val_image_mean"] = round(
        statistics.mean(gt_count(p) for p in imgs), 1
    )

    # 3) Zero-shot baseline: COCO-pretrained YOLO11n, class 14 = 'bird', on 60 val images
    coco = YOLO("yolo11n.pt")
    sub = imgs[:: max(1, len(imgs) // 60)][:60]
    det, gt = 0, 0
    for p in sub:
        det += len(
            coco.predict(
                p,
                imgsz=640,
                conf=0.25,
                max_det=1500,
                device=0,
                half=True,
                classes=[14],
                verbose=False,
            )[0].boxes
        )
        gt += gt_count(p)
    res["zero_shot_coco_detected_fraction_pct"] = round(100 * det / gt, 1)

    # 4) Latency (end-to-end predict call incl. pre/post-processing) on Test 2025 images
    def latency(model, device, imgsz, n):
        paths = sorted(glob.glob(os.path.join(test_dir, "*.jpg")))[:n]
        half = device != "cpu"
        for p in paths[:3]:
            model.predict(
                p, imgsz=imgsz, device=device, half=half, max_det=1500, verbose=False
            )
        t = []
        for p in paths:
            t0 = time.perf_counter()
            model.predict(
                p, imgsz=imgsz, device=device, half=half, max_det=1500, verbose=False
            )
            t.append((time.perf_counter() - t0) * 1000)
        return round(statistics.median(t), 1)

    res["latency_ms_gpu_640"] = latency(m, 0, 640, 40)
    res["latency_ms_gpu_1280"] = latency(m, 0, 1280, 40)
    res["latency_ms_cpu_640"] = latency(m, "cpu", 640, 15)

    # 5) Save annotated examples from the unseen 2025 flock
    for p in sorted(glob.glob(os.path.join(test_dir, "*.jpg")))[:4]:
        r = m.predict(
            p, imgsz=640, conf=0.25, max_det=1500, device=0, half=True, verbose=False
        )[0]
        r.save(
            filename=os.path.join(out_dir, "pred_" + os.path.basename(p)),
            labels=False,
            conf=False,
            line_width=2,
        )
        res.setdefault("test2025_counts", []).append(len(r.boxes))

    print(json.dumps(res, indent=1))
    json.dump(res, open(os.path.join(out_dir, "results.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
