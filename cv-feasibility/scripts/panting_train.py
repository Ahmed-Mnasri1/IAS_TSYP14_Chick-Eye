"""Train the panting teacher, distil a small student, evaluate both on held-out videos, export ONNX.

Input: heldout/bigbroiler/windows/*.npz from panting_data.py (8 crops of one bird over 0.84 s).
Run with the GPU venv (CUDA PyTorch):

    cv-feasibility/.venv-gpu/Scripts/python cv-feasibility/scripts/panting_train.py

Models (both: a 2-D CNN on each of the 8 frames, then a temporal head over the 8 feature vectors:
two 1-D convolutions, then mean, max and standard deviation over time. The standard deviation is
there for the rhythmic beak and throat movement of panting.)
  teacher  EfficientNet-B0 (ImageNet), 112 px, trained on labels
  student  MobileNetV3-small (ImageNet), 96 px, trained on labels + the teacher's soft scores
           (distillation), exported to ONNX for the Pi

Protocol: training videos only for fitting; validation videos for early stopping and for the alert
threshold (best F1); test videos once, at the end. Reported on test: window-level average precision,
precision and recall at the validation threshold, false-alarm rate per negative behaviour, and
sustained events (3 consecutive positive seconds on one bird) matched to labelled panting bouts.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import time
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WIN = ROOT / "heldout" / "bigbroiler" / "windows"
OUT = ROOT / "results" / "panting_v3"
MODELS = ROOT / "model"
SPLIT_OF = None                     # filled from panting_data.SPLITS
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


def load_split(split: str):
    import sys
    sys.path.insert(0, str(HERE))
    from panting_data import SPLITS
    J, Y, A, V, TR, FR = [], [], [], [], [], []
    for stem in SPLITS[split]:
        p = WIN / f"{stem}.npz"
        if not p.exists():
            print(f"  missing {stem}, skipped")
            continue
        d = np.load(p, allow_pickle=True)
        J.append(d["jpgs"])
        Y.append(d["labels"])
        A.append(d["actions"])
        V.append(np.array([stem] * len(d["labels"])))
        TR.append(d["tracks"])
        FR.append(d["frames"])
    if not J:
        raise SystemExit(f"no windows for split {split}: run panting_data.py first")
    return {"jpgs": np.concatenate(J), "y": np.concatenate(Y).astype(np.float32), "act": np.concatenate(A),
            "video": np.concatenate(V), "track": np.concatenate(TR), "frame": np.concatenate(FR)}


AUG = "basic"      # "strong" (--aug strong): the camera-shift experiment, see main()


def decode(row, size: int, train: bool, rng: random.Random) -> np.ndarray:
    imgs = [cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR) for b in row]
    h = imgs[0].shape[0]
    strong = train and AUG == "strong"
    if train:
        c = rng.randint(int(h * (0.60 if strong else 0.80)), h)
        x0, y0 = rng.randint(0, h - c), rng.randint(0, h - c)
        flip, rot = rng.random() < 0.5, rng.choice([0, 1, 2, 3])
        gain, bias = rng.uniform(0.8, 1.2), rng.uniform(-20, 20)
    else:
        c = int(h * 0.9)
        x0 = y0 = (h - c) // 2
        flip, rot, gain, bias = False, 0, 1.0, 0.0
    # strong: what changes between camera setups. A colour cast (lamps), gamma (exposure), blur and
    # lower resolution (height, focus), sensor noise, sometimes grey. The same draw for all 8 frames.
    cast = np.array([rng.uniform(0.7, 1.3) for _ in range(3)], np.float32) if strong else None
    gamma = rng.uniform(0.6, 1.6) if strong else 1.0
    blur = strong and rng.random() < 0.3
    lowres = rng.uniform(0.35, 1.0) if strong and rng.random() < 0.4 else 1.0
    grey = strong and rng.random() < 0.15
    noise = rng.uniform(0, 12) if strong else 0.0
    out = []
    for im in imgs:
        im = im[y0:y0 + c, x0:x0 + c]
        if flip:
            im = im[:, ::-1]
        if rot:
            im = np.rot90(im, rot)                 # overhead camera: any orientation is valid
        im = np.ascontiguousarray(im)
        if lowres < 1.0:
            small = max(8, int(im.shape[0] * lowres))
            im = cv2.resize(cv2.resize(im, (small, small), interpolation=cv2.INTER_AREA), im.shape[:2][::-1])
        if blur:
            im = cv2.GaussianBlur(im, (5, 5), 0)
        im = cv2.resize(im, (size, size), interpolation=cv2.INTER_AREA)
        im = np.clip(im.astype(np.float32) * gain + bias, 0, 255)
        if strong:
            im = np.clip(255.0 * (im * cast / 255.0) ** gamma, 0, 255)
            if grey:
                im = np.repeat(im.mean(2, keepdims=True), 3, 2)
            if noise:
                im = np.clip(im + np.random.default_rng(rng.randrange(1 << 30)).normal(0, noise, im.shape), 0, 255)
        out.append(((im[:, :, ::-1] / 255.0 - MEAN) / STD).transpose(2, 0, 1))
    return np.stack(out).astype(np.float32)        # T, 3, H, W


def batches(data, idx, bs, size, train, rng, soft=None):
    for i in range(0, len(idx), bs):
        b = idx[i:i + bs]
        x = torch.from_numpy(np.stack([decode(data["jpgs"][k], size, train, rng) for k in b]))
        y = torch.from_numpy(data["y"][b])
        s = None if soft is None else torch.from_numpy(soft[b])
        yield x, y, s


class TemporalNet(nn.Module):
    def __init__(self, arch: str):
        super().__init__()
        import torchvision.models as tvm
        if arch == "effnet_b0":
            m = tvm.efficientnet_b0(weights=tvm.EfficientNet_B0_Weights.IMAGENET1K_V1)
            self.backbone, dim = m.features, 1280
        elif arch == "mnv3_small":
            m = tvm.mobilenet_v3_small(weights=tvm.MobileNet_V3_Small_Weights.IMAGENET1K_V1)
            self.backbone, dim = m.features, 576
        else:
            raise ValueError(arch)
        self.reduce = nn.Linear(dim, 256)
        self.temporal = nn.Sequential(nn.Conv1d(256, 256, 3, padding=1), nn.GELU(),
                                      nn.Conv1d(256, 256, 3, padding=1), nn.GELU())
        self.head = nn.Sequential(nn.Dropout(0.3), nn.Linear(256 * 3, 1))

    def forward(self, x):                          # B, T, 3, H, W
        b, t = x.shape[:2]
        f = self.backbone(x.flatten(0, 1))
        f = F.adaptive_avg_pool2d(f, 1).flatten(1)
        f = self.reduce(f).view(b, t, -1).transpose(1, 2)        # B, 256, T
        f = self.temporal(f)
        pooled = torch.cat([f.mean(2), f.amax(2), f.std(2, unbiased=False)], 1)
        return self.head(pooled).squeeze(1)


def predict(model, data, size, bs, device):
    model.eval()
    rng = random.Random(0)
    out = []
    with torch.inference_mode(), torch.autocast(device.type, enabled=device.type == "cuda"):
        for x, _, _ in batches(data, np.arange(len(data["y"])), bs, size, False, rng):
            out.append(torch.sigmoid(model(x.to(device, non_blocking=True)).float()).cpu().numpy())
    return np.concatenate(out)


def train(arch, size, train_d, val_d, device, epochs, bs, lr, soft=None, alpha=0.5, tag="", init_state=None):
    model = TemporalNet(arch).to(device)
    if init_state is not None:
        model.load_state_dict(init_state)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    y = train_d["y"]
    pos, neg = np.where(y == 1)[0], np.where(y == 0)[0]
    steps_per_epoch = math.ceil(2 * len(pos) / bs)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=epochs * steps_per_epoch)
    scaler = torch.amp.GradScaler(enabled=device.type == "cuda")
    rng = random.Random(1)
    best, best_state, history = -1.0, None, []
    for ep in range(epochs):
        model.train()
        idx = np.concatenate([pos, np.random.default_rng(ep).choice(neg, len(pos), replace=len(neg) < len(pos))])
        np.random.default_rng(100 + ep).shuffle(idx)            # balanced epochs: every positive, as many negatives
        t0, losses = time.time(), []
        for x, yy, ss in batches(train_d, idx, bs, size, True, rng, soft):
            x, yy = x.to(device, non_blocking=True), yy.to(device)
            with torch.autocast(device.type, enabled=device.type == "cuda"):
                logit = model(x)
                loss = F.binary_cross_entropy_with_logits(logit.float(), yy)
                if ss is not None:
                    loss = (1 - alpha) * loss + alpha * F.binary_cross_entropy_with_logits(logit.float(), ss.to(device))
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            sched.step()
            losses.append(loss.item())
        pv = predict(model, val_d, size, bs * 2, device)
        ap = average_precision_score(val_d["y"], pv)
        history.append({"epoch": ep + 1, "loss": round(float(np.mean(losses)), 4), "val_ap": round(float(ap), 4),
                        "s": round(time.time() - t0)})
        print(f"  {tag} epoch {ep + 1}/{epochs} loss {np.mean(losses):.4f} val AP {ap:.3f} ({time.time() - t0:.0f} s)",
              flush=True)
        if ap > best:
            best, best_state = ap, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    return model, history


# ----------------------------------------------------------------------------- evaluation
def threshold_on_val(y, p):
    pr, rc, th = precision_recall_curve(y, p)
    f1 = 2 * pr * rc / np.maximum(pr + rc, 1e-9)
    i = int(np.nanargmax(f1[:-1]))
    return float(th[i])


def events(data, p, thr, need=3):
    """Sustained events: `need` consecutive positive seconds on one bird. A labelled bout is >= `need`
    consecutive panting windows. An event matches a bout on the same bird if they overlap."""
    groups = defaultdict(list)
    for k in range(len(p)):
        groups[(data["video"][k], data["track"][k])].append((data["frame"][k], data["y"][k], p[k] >= thr))
    det = bouts = matched_b = unmatched_e = 0
    for g in groups.values():
        g.sort()

        def runs(flags):
            out, start, prev, n = [], None, None, 0
            for (fr, *_), fl in zip(g, flags):
                if not fl or (prev is not None and fr - prev != 25):
                    if n >= need:
                        out.append((start, prev))
                    start, n = None, 0
                if fl:
                    if n == 0:
                        start = fr
                    n += 1
                prev = fr
            if n >= need:
                out.append((start, prev))
            return out
        lab = runs([y == 1 for _, y, _ in g])
        ev = runs([f for _, _, f in g])
        bouts += len(lab)
        det += len(ev)
        for a0, a1 in lab:
            matched_b += any(e0 <= a1 and e1 >= a0 for e0, e1 in ev)
        for e0, e1 in ev:
            unmatched_e += not any(e0 <= a1 and e1 >= a0 for a0, a1 in lab)
    return {"labelled_bouts": bouts, "bouts_detected": matched_b,
            "bout_recall": round(matched_b / bouts, 3) if bouts else None,
            "events": det, "unmatched_events": unmatched_e}


def report(name, data, p, thr):
    y = data["y"]
    pred = p >= thr
    tp, fp = int((pred & (y == 1)).sum()), int((pred & (y == 0)).sum())
    fn = int((~pred & (y == 1)).sum())
    out = {"model": name, "windows": int(len(y)), "positives": int(y.sum()),
           "average_precision": round(float(average_precision_score(y, p)), 4),
           "roc_auc": round(float(roc_auc_score(y, p)), 4), "threshold": round(thr, 4),
           "precision": round(tp / max(1, tp + fp), 4), "recall": round(tp / max(1, tp + fn), 4),
           "false_alarm_rate_by_behaviour": {}, "per_video": {}, "events": events(data, p, thr)}
    for act in sorted(set(data["act"][y == 0])):
        m = (data["act"] == act) & (y == 0)
        if m.sum() >= 20:
            out["false_alarm_rate_by_behaviour"][act] = round(float(pred[m].mean()), 4)
    for v in sorted(set(data["video"])):
        m = data["video"] == v
        yy, pp = y[m], p[m]
        out["per_video"][v] = {"positives": int(yy.sum()), "negatives": int((yy == 0).sum()),
                               "ap": round(float(average_precision_score(yy, pp)), 4) if 0 < yy.sum() < len(yy) else None,
                               "recall": round(float((pp[yy == 1] >= thr).mean()), 4) if yy.sum() else None,
                               "false_alarm_rate": round(float((pp[yy == 0] >= thr).mean()), 4)}
    return out


def export_onnx(model, size, path):
    model = model.cpu().eval()
    dummy = torch.zeros(1, 8, 3, size, size)
    torch.onnx.export(model, dummy, str(path), input_names=["crops"], output_names=["logit"],
                      dynamic_axes={"crops": {0: "batch"}, "logit": {0: "batch"}}, opset_version=17, dynamo=False)
    import onnxruntime as ort
    s = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    x = np.random.default_rng(0).standard_normal((4, 8, 3, size, size)).astype(np.float32)
    ref = model(torch.from_numpy(x)).detach().numpy()
    got = s.run(None, {"crops": x})[0]
    t0 = time.perf_counter()
    for _ in range(20):
        s.run(None, {"crops": x[:1]})
    return {"max_abs_diff_vs_torch": float(np.abs(ref - got).max()),
            "cpu_ms_per_bird_window_laptop": round(1000 * (time.perf_counter() - t0) / 20, 1)}


def load_pilot(paths: list[str]) -> dict:
    """Labelled pilot windows (label_windows.py import): labels 0/1 only, unlabelled/unclear dropped."""
    parts = []
    for p in paths:
        d = np.load(p, allow_pickle=True)
        keep = d["labels"] <= 1
        t = d["t"] if "t" in d.files else d["frames"] / 25.0
        parts.append({"jpgs": d["jpgs"][keep], "y": d["labels"][keep].astype(np.float32),
                      "act": d["actions"][keep], "video": d["video"][keep], "track": d["tracks"][keep],
                      "frame": d["frames"][keep], "t": t[keep]})
    return {k: np.concatenate([q[k] for q in parts]) for k in parts[0]}


def split_pilot(d: dict):
    """By day when there are 3+ days (last = test, previous = validation). With fewer days, by time
    blocks: first 60 % train, next 20 % validation, last 20 % test, with a gap of 5 minutes (2 % of the recording if shorter) between blocks
    so one panting bout cannot sit on both sides. Weaker than a day split; reported as such."""
    days = np.floor(d["t"] / 86400).astype(int)
    u = sorted(set(days))
    if len(u) >= 3:
        masks = (days < u[-2], days == u[-2], days == u[-1])
        how = f"by day: train {len(u) - 2} days, validation 1, test 1"
    else:
        lo, hi = d["t"].min(), d["t"].max()
        c1, c2 = lo + 0.6 * (hi - lo), lo + 0.8 * (hi - lo)
        gap = min(300.0, 0.02 * (hi - lo))
        masks = (d["t"] < c1 - gap, (d["t"] >= c1) & (d["t"] < c2 - gap), d["t"] >= c2)
        how = f"by time blocks 60/20/20 with {gap:.0f} s gaps (fewer than 3 days: weaker than a day split)"
    return [{k: v[m] for k, v in d.items()} for m in masks], how


def finetune(a, device) -> int:
    d = load_pilot(a.finetune)
    (tr, va, te), how = split_pilot(d)
    for n, x in (("train", tr), ("val", va), ("test", te)):
        print(f"{n}: {len(x['y'])} windows, {int(x['y'].sum())} panting")
        if x["y"].sum() < 2 or (x["y"] == 0).sum() < 2:
            raise SystemExit(f"{n}: need at least 2 panting and 2 non-panting labelled windows")
    student = TemporalNet("mnv3_small").to(device)
    student.load_state_dict(torch.load(a.init, map_location=device))
    p_before = predict(student, te, 96, 64, device)
    model, hist = train("mnv3_small", 96, tr, va, device, a.student_epochs, a.bs * 2, a.lr, tag="finetune",
                        init_state=student.state_dict())
    thr = threshold_on_val(va["y"], predict(model, va, 96, 64, device))
    p_after = predict(model, te, 96, 64, device)
    sfx = f"_{a.tag}"
    torch.save(model.state_dict(), MODELS / f"panting_student_mnv3s_96{sfx}.pt")
    onnx_path = MODELS / f"panting_student_mnv3s_96{sfx}.onnx"
    info = export_onnx(model, 96, onnx_path)
    res = {"label": "pilot fine-tune", "split": how, "init": a.init, "history": hist, "val_threshold": thr,
           "test_before_finetune_ap": round(float(average_precision_score(te["y"], p_before)), 4),
           "test_after": report("finetuned", te, p_after, thr),
           "onnx": {"path": str(onnx_path.relative_to(ROOT.parent)), **info}}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "finetune_results.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("test AP before", res["test_before_finetune_ap"], "after", res["test_after"]["average_precision"],
          "->", OUT / "finetune_results.json")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--student-epochs", type=int, default=10)
    ap.add_argument("--bs", type=int, default=16, help="16 fits the 6 GB RTX 3050; 32 spills into shared memory and runs 20x slower")
    ap.add_argument("--quick", action="store_true", help="tiny run for a smoke test")
    ap.add_argument("--aug", choices=["basic", "strong"], default="basic")
    ap.add_argument("--teacher-weights", help="reuse a trained teacher (.pt) instead of training one")
    ap.add_argument("--tag", default="v3", help="results/panting_<tag>, model files suffixed unless v3")
    ap.add_argument("--finetune", nargs="+", help="labelled pilot windows (windows_labelled.npz); fine-tune only")
    ap.add_argument("--init", default=str(MODELS / "panting_student_mnv3s_96_v3s.pt"),
                    help="student weights to start from (v3s = the v3 student retrained with saved weights)")
    ap.add_argument("--lr", type=float, default=3e-4, help="fine-tune learning rate")
    a = ap.parse_args(argv)
    global AUG, OUT
    AUG = a.aug
    OUT = ROOT / "results" / f"panting_{a.tag}"
    sfx = "" if a.tag == "v3" else f"_{a.tag}"
    torch.manual_seed(0)
    np.random.seed(0)
    random.seed(0)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("device", device, torch.cuda.get_device_name(0) if device.type == "cuda" else "")
    if a.finetune:
        if a.tag == "v3":
            a.tag = "pilot"
            OUT = ROOT / "results" / "panting_pilot"
        if a.student_epochs == 10:
            a.student_epochs = 6
        return finetune(a, device)
    OUT.mkdir(parents=True, exist_ok=True)
    tr, va, te = load_split("train"), load_split("val"), load_split("test")
    if a.quick:
        def sub(d, n):
            r = np.random.default_rng(0)
            idx = np.concatenate([r.choice(np.where(d["y"] == c)[0], min(n, int((d["y"] == c).sum())), replace=False)
                                  for c in (0, 1)])
            return {k: v[idx] for k, v in d.items()}
        tr, va, te = sub(tr, 200), sub(va, 100), sub(te, 100)
        a.epochs, a.student_epochs = 1, 1
    for n, d in (("train", tr), ("val", va), ("test", te)):
        print(f"{n}: {len(d['y'])} windows, {int(d['y'].sum())} panting, videos {sorted(set(d['video']))}")
    t0 = time.time()
    if a.teacher_weights:
        teacher, h_t = TemporalNet("effnet_b0").to(device), [{"reused": a.teacher_weights}]
        teacher.load_state_dict(torch.load(a.teacher_weights, map_location=device))
    else:
        teacher, h_t = train("effnet_b0", 112, tr, va, device, a.epochs, a.bs, 3e-4, tag="teacher")
    pv_t = predict(teacher, va, 112, 64, device)
    thr_t = threshold_on_val(va["y"], pv_t)
    pt_t = predict(teacher, te, 112, 64, device)
    soft = predict(teacher, tr, 112, 64, device).astype(np.float32)     # distillation targets
    MODELS.mkdir(exist_ok=True)
    if not a.teacher_weights:
        torch.save(teacher.state_dict(), MODELS / f"panting_teacher_effnet_b0{sfx}.pt")
    student, h_s = train("mnv3_small", 96, tr, va, device, a.student_epochs, a.bs * 2, 1e-3, soft=soft, tag="student")
    pv_s = predict(student, va, 96, 128, device)
    thr_s = threshold_on_val(va["y"], pv_s)
    pt_s = predict(student, te, 96, 128, device)
    torch.save(student.state_dict(), MODELS / f"panting_student_mnv3s_96{sfx}.pt")   # for fine-tuning
    onnx_path = MODELS / f"panting_student_mnv3s_96{sfx}.onnx"
    onnx_info = export_onnx(student, 96, onnx_path)
    res = {"label": "Big Broiler, split by video (panting_data.SPLITS)", "device": str(device),
           "tag": a.tag, "augmentation": a.aug, "teacher_reused": a.teacher_weights,
           "train": {"windows": int(len(tr["y"])), "positives": int(tr["y"].sum())},
           "val": {"windows": int(len(va["y"])), "positives": int(va["y"].sum())},
           "teacher": {"arch": "EfficientNet-B0 x 8 frames, 112 px", "history": h_t,
                       "val_threshold": thr_t, "test": report("teacher", te, pt_t, thr_t)},
           "student": {"arch": "MobileNetV3-small x 8 frames, 96 px, distilled", "history": h_s,
                       "val_threshold": thr_s, "test": report("student", te, pt_s, thr_s),
                       "onnx": {"path": str(onnx_path.relative_to(ROOT.parent)), **onnx_info}},
           "train_minutes": round((time.time() - t0) / 60, 1), "quick": a.quick}
    (OUT / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    np.savez(OUT / "test_scores.npz", teacher=pt_t, student=pt_s, y=te["y"], video=te["video"],
             track=te["track"], frame=te["frame"], act=te["act"])
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(5, 4), dpi=150)
        for name, p, c in (("teacher", pt_t, "#0F766E"), ("student", pt_s, "#F59E0B")):
            pr, rc, _ = precision_recall_curve(te["y"], p)
            ax.plot(rc, pr, color=c, label=f"{name} (AP {average_precision_score(te['y'], p):.2f})")
        ax.axhline(te["y"].mean(), color="#999", ls=":", lw=1, label="chance")
        ax.set_xlabel("recall")
        ax.set_ylabel("precision")
        ax.set_title("Panting v3, held-out Big Broiler videos", fontsize=9)
        ax.legend(frameon=False, fontsize=8)
        fig.savefig(OUT / "pr_curve.png", bbox_inches="tight")
    except ImportError:
        pass
    for k in ("teacher", "student"):
        t = res[k]["test"]
        print(k, "AP", t["average_precision"], "P", t["precision"], "R", t["recall"], "events", t["events"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
