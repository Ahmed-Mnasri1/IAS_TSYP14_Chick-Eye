"""Train the per-bird behaviour model (10 classes), distil a small student for the Pi, evaluate on held-out videos.

Input: heldout/bigbroiler/behaviour_windows/*.npz from behaviour_data.py (one bird, 8 crops over 0.84 s).
Same architecture as the panting model (panting_train.TemporalNet: a 2-D CNN per frame, then a temporal head),
with 10 outputs and a softmax:

  teacher  EfficientNet-B0 (ImageNet), 112 px, trained on labels
  student  MobileNetV3-small (ImageNet), 96 px, trained on labels + the teacher's soft labels (distillation,
           temperature 2), exported to ONNX: logits [batch, 10], classes in behaviour_classes.json

Training samples classes in proportion to the square root of their size (resting would otherwise dominate)
and uses label smoothing 0.05. Validation videos choose the epoch (best macro average precision). The test
videos are used once, at the end. Reported on test: per-class average precision (one class vs the rest),
precision and recall of the top class, macro AP, balanced accuracy, the confusion matrix, all of it per camera
setup and per video.

    python cv-feasibility/scripts/behaviour_train.py --tag v1                  # all setups
    python cv-feasibility/scripts/behaviour_train.py --tag v1_no3 --holdout-setup 3   # new-camera-setup test
    python cv-feasibility/scripts/behaviour_train.py --quick                   # smoke test
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import average_precision_score, balanced_accuracy_score, confusion_matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import panting_train as pt                         # noqa: E402  (decode, TemporalNet, export helpers)
from behaviour_data import CLASSES, OUT as WIN, SPLITS, setup_of   # noqa: E402

ROOT = HERE.parent
MODELS = ROOT / "model"
K = len(CLASSES)


def load_split(split: str, holdout: str | None, keep_only_setup: str | None = None):
    J, Y, A, V, TR, FR = [], [], [], [], [], []
    for stem in SPLITS[split]:
        if holdout and split != "test" and setup_of(stem) == holdout:
            continue                               # the held-out setup is never trained or validated on
        if keep_only_setup and setup_of(stem) != keep_only_setup:
            continue
        p = WIN / f"{stem}.npz"
        if not p.exists():
            print(f"  missing {stem}, skipped")
            continue
        d = np.load(p, allow_pickle=True)
        J.append(d["jpgs"])
        Y.append(d["labels"].astype(np.int64))
        A.append(d["actions"])
        V.append(np.array([stem] * len(d["labels"])))
        TR.append(d["tracks"])
        FR.append(d["frames"])
    if not J:
        raise SystemExit(f"no windows for split {split}: run behaviour_data.py first")
    return {"jpgs": np.concatenate(J), "y": np.concatenate(Y), "act": np.concatenate(A),
            "video": np.concatenate(V), "track": np.concatenate(TR), "frame": np.concatenate(FR)}


def make_net(arch: str) -> nn.Module:
    m = pt.TemporalNet(arch)
    m.head = nn.Sequential(nn.Dropout(0.3), nn.Linear(256 * 3, K))
    return m


def batches(data, idx, bs, size, train, rng, soft=None):
    for i in range(0, len(idx), bs):
        b = idx[i:i + bs]
        x = torch.from_numpy(np.stack([pt.decode(data["jpgs"][k], size, train, rng) for k in b]))
        y = torch.from_numpy(data["y"][b])
        s = None if soft is None else torch.from_numpy(soft[b])
        yield x, y, s


def predict_logits(model, data, size, bs, device):
    model.eval()
    rng = random.Random(0)
    out = []
    with torch.inference_mode(), torch.autocast(device.type, enabled=device.type == "cuda"):
        for x, _, _ in batches(data, np.arange(len(data["y"])), bs, size, False, rng):
            out.append(model(x.to(device, non_blocking=True)).float().cpu().numpy())
    return np.concatenate(out)


def softmax(z, t=1.0):
    z = z / t
    z = z - z.max(1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(1, keepdims=True)


def macro_ap(y, p):
    aps = [average_precision_score(y == k, p[:, k]) for k in range(K) if 0 < (y == k).sum() < len(y)]
    return float(np.mean(aps)) if aps else float("nan")


def sampler(y, epoch_size, seed):
    """Classes drawn in proportion to sqrt(count): rare behaviours seen far more often than their share."""
    counts = np.bincount(y, minlength=K).astype(float)
    w_class = np.where(counts > 0, np.sqrt(counts), 0)
    w = (w_class / np.maximum(counts, 1))[y]
    return np.random.default_rng(seed).choice(len(y), epoch_size, replace=True, p=w / w.sum())


def train(arch, size, tr, va, device, epochs, bs, lr, soft=None, alpha=0.5, temp=2.0, tag="", epoch_size=20000):
    model = make_net(arch).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    n = min(epoch_size, len(tr["y"]) * 2)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=epochs * math.ceil(n / bs))
    scaler = torch.amp.GradScaler(enabled=device.type == "cuda")
    rng = random.Random(1)
    best, best_state, hist = -1.0, None, []
    for ep in range(epochs):
        model.train()
        idx = sampler(tr["y"], n, ep)
        t0, losses = time.time(), []
        for x, yy, ss in batches(tr, idx, bs, size, True, rng, soft):
            x, yy = x.to(device, non_blocking=True), yy.to(device)
            with torch.autocast(device.type, enabled=device.type == "cuda"):
                logit = model(x).float()
                loss = F.cross_entropy(logit, yy, label_smoothing=0.05)
                if ss is not None:
                    kd = F.kl_div(F.log_softmax(logit / temp, 1), F.softmax(ss.to(device) / temp, 1),
                                  reduction="batchmean") * temp * temp
                    loss = (1 - alpha) * loss + alpha * kd
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            sched.step()
            losses.append(loss.item())
        pv = softmax(predict_logits(model, va, size, bs * 2, device))
        m_ap = macro_ap(va["y"], pv)
        bacc = balanced_accuracy_score(va["y"], pv.argmax(1))
        hist.append({"epoch": ep + 1, "loss": round(float(np.mean(losses)), 4), "val_macro_ap": round(m_ap, 4),
                     "val_balanced_acc": round(float(bacc), 4), "s": round(time.time() - t0)})
        print(f"  {tag} epoch {ep + 1}/{epochs} loss {np.mean(losses):.4f} val macro AP {m_ap:.3f} "
              f"bal acc {bacc:.3f} ({time.time() - t0:.0f} s)", flush=True)
        if m_ap > best:
            best, best_state = m_ap, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    return model, hist


def report(name, data, p):
    y, pred = data["y"], p.argmax(1)
    present = sorted(set(y.tolist()))

    def block(mask):
        yy, pp, pr = y[mask], p[mask], pred[mask]
        per = {}
        for k in range(K):
            sup = int((yy == k).sum())
            if sup == 0:
                continue
            tp = int(((pr == k) & (yy == k)).sum())
            per[CLASSES[k]] = {"support": sup, "chance_ap": round(sup / len(yy), 4),
                               "ap": round(float(average_precision_score(yy == k, pp[:, k])), 4) if sup < len(yy) else None,
                               "precision": round(tp / max(1, int((pr == k).sum())), 4),
                               "recall": round(tp / sup, 4)}
        return {"windows": int(mask.sum()), "macro_ap": round(macro_ap(yy, pp), 4),
                "accuracy": round(float((pr == yy).mean()), 4),
                "balanced_accuracy": round(float(balanced_accuracy_score(yy, pr)), 4), "per_class": per}

    out = {"model": name, "classes": CLASSES, **block(np.ones(len(y), bool)),
           "confusion_matrix_rows_true_cols_pred": confusion_matrix(y, pred, labels=list(range(K))).tolist(),
           "per_setup": {}, "per_video": {}}
    setups = np.array([setup_of(v) for v in data["video"]])
    for s in sorted(set(setups)):
        out["per_setup"][s] = block(setups == s)
    for v in sorted(set(data["video"])):
        m = data["video"] == v
        out["per_video"][v] = {"windows": int(m.sum()), "balanced_accuracy":
                               round(float(balanced_accuracy_score(y[m], pred[m])), 4)}
    out["classes_present"] = [CLASSES[k] for k in present]
    return out


def export_onnx(model, size, path):
    model = model.cpu().eval()
    torch.onnx.export(model, torch.zeros(1, 8, 3, size, size), str(path), input_names=["crops"],
                      output_names=["logits"], dynamic_axes={"crops": {0: "batch"}, "logits": {0: "batch"}},
                      opset_version=17, dynamo=False)
    import onnxruntime as ort
    s = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    x = np.random.default_rng(0).standard_normal((4, 8, 3, size, size)).astype(np.float32)
    ref = model(torch.from_numpy(x)).detach().numpy()
    got = s.run(None, {"crops": x})[0]
    t0 = time.perf_counter()
    for _ in range(20):
        s.run(None, {"crops": x[:1]})
    return {"max_abs_diff_vs_torch": float(np.abs(ref - got).max()),
            "cpu_ms_per_bird_window_this_machine": round(1000 * (time.perf_counter() - t0) / 20, 1)}


def plot(out_dir, res):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    cm = np.array(res["student"]["test"]["confusion_matrix_rows_true_cols_pred"], float)
    cmn = cm / np.maximum(cm.sum(1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(6, 5), dpi=150)
    ax.imshow(cmn, cmap="Greens", vmin=0, vmax=1)
    ax.set_xticks(range(K), CLASSES, rotation=45, ha="right", fontsize=7)
    ax.set_yticks(range(K), CLASSES, fontsize=7)
    for i in range(K):
        for j in range(K):
            if cm[i].sum():
                ax.text(j, i, f"{cmn[i, j]:.2f}", ha="center", va="center", fontsize=5,
                        color="white" if cmn[i, j] > 0.5 else "black")
    ax.set_xlabel("predicted")
    ax.set_ylabel("labelled")
    ax.set_title(f"Behaviour student, held-out videos (row-normalised), {res['tag']}", fontsize=8)
    fig.savefig(out_dir / "confusion_student.png", bbox_inches="tight")
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 3), dpi=150)
    pc = res["student"]["test"]["per_class"]
    names = [c for c in CLASSES if c in pc]
    ax.bar(names, [pc[c]["ap"] or 0 for c in names], color="#0F766E", label="student AP")
    ax.scatter(names, [pc[c]["chance_ap"] for c in names], color="#999", marker="_", s=200, label="chance")
    ax.set_ylim(0, 1)
    ax.tick_params(axis="x", labelsize=7, rotation=45)
    ax.legend(frameon=False, fontsize=7)
    ax.set_title("Average precision per behaviour, held-out videos", fontsize=8)
    fig.savefig(out_dir / "ap_per_class.png", bbox_inches="tight")
    plt.close(fig)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="v1")
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--student-epochs", type=int, default=10)
    ap.add_argument("--bs", type=int, default=16, help="teacher batch (student uses 2x); 32 fits a 16 GB T4")
    ap.add_argument("--epoch-size", type=int, default=20000, help="windows drawn per epoch (class-balanced)")
    ap.add_argument("--aug", choices=["basic", "strong"], default="basic")
    ap.add_argument("--holdout-setup", choices=["1", "2", "3"], help="never train/validate on this camera setup")
    ap.add_argument("--teacher-weights", help="reuse a trained teacher (.pt)")
    ap.add_argument("--quick", action="store_true", help="tiny run for a smoke test")
    a = ap.parse_args(argv)
    pt.AUG = a.aug
    out_dir = ROOT / "results" / f"behaviour_{a.tag}"
    out_dir.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(0)
    np.random.seed(0)
    random.seed(0)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("device", device, torch.cuda.get_device_name(0) if device.type == "cuda" else "")
    tr = load_split("train", a.holdout_setup)
    va = load_split("val", a.holdout_setup)
    te = load_split("test", None)
    if a.quick:
        def sub(d, n):
            idx = np.concatenate([np.where(d["y"] == k)[0][:n] for k in range(K)])
            return {k: v[idx] for k, v in d.items()}
        tr, va, te = sub(tr, 30), sub(va, 15), sub(te, 15)
        a.epochs = a.student_epochs = 1
        a.epoch_size = 200
    for n, d in (("train", tr), ("val", va), ("test", te)):
        print(f"{n}: {len(d['y'])} windows, per class {dict(zip(CLASSES, np.bincount(d['y'], minlength=K).tolist()))}, "
              f"{len(set(d['video']))} videos")
    t0 = time.time()
    MODELS.mkdir(exist_ok=True)
    if a.teacher_weights:
        teacher, h_t = make_net("effnet_b0").to(device), [{"reused": a.teacher_weights}]
        teacher.load_state_dict(torch.load(a.teacher_weights, map_location=device))
    else:
        teacher, h_t = train("effnet_b0", 112, tr, va, device, a.epochs, a.bs, 3e-4, tag="teacher",
                             epoch_size=a.epoch_size)
        torch.save(teacher.state_dict(), MODELS / f"behaviour_teacher_effnet_b0_{a.tag}.pt")
    pt_t = softmax(predict_logits(teacher, te, 112, 64, device))
    soft = predict_logits(teacher, tr, 112, 64, device).astype(np.float32)        # distillation targets (logits)
    student, h_s = train("mnv3_small", 96, tr, va, device, a.student_epochs, a.bs * 2, 1e-3, soft=soft,
                         tag="student", epoch_size=a.epoch_size)
    pt_s = softmax(predict_logits(student, te, 96, 128, device))
    torch.save(student.state_dict(), MODELS / f"behaviour_student_mnv3s_96_{a.tag}.pt")
    onnx_path = MODELS / f"behaviour_student_mnv3s_96_{a.tag}.onnx"
    onnx_info = export_onnx(student, 96, onnx_path)
    (MODELS / "behaviour_classes.json").write_text(json.dumps(CLASSES))
    res = {"label": "Big Broiler, split by video (behaviour_data.SPLITS)", "tag": a.tag, "device": str(device),
           "augmentation": a.aug, "holdout_setup": a.holdout_setup,
           "note": ("test videos of the held-out setup are a NEW camera setup; the others are unseen videos "
                    "of setups seen in training") if a.holdout_setup else
                   "all test videos are unseen videos of camera setups seen in training",
           "windows": {"train": int(len(tr["y"])), "val": int(len(va["y"])), "test": int(len(te["y"]))},
           "teacher": {"arch": "EfficientNet-B0 x 8 frames, 112 px", "history": h_t,
                       "test": report("teacher", te, pt_t)},
           "student": {"arch": "MobileNetV3-small x 8 frames, 96 px, distilled (T=2)", "history": h_s,
                       "test": report("student", te, pt_s),
                       "onnx": {"path": str(onnx_path.relative_to(ROOT.parent)), **onnx_info}},
           "train_minutes": round((time.time() - t0) / 60, 1), "quick": a.quick}
    (out_dir / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    np.savez(out_dir / "test_scores.npz", teacher=pt_t, student=pt_s, y=te["y"], video=te["video"],
             track=te["track"], frame=te["frame"], act=te["act"], classes=np.array(CLASSES))
    plot(out_dir, res)
    for k in ("teacher", "student"):
        t = res[k]["test"]
        print(f"{k}: macro AP {t['macro_ap']} (all test) | balanced acc {t['balanced_accuracy']} | per setup "
              + ", ".join(f"{s}: {b['macro_ap']}" for s, b in t["per_setup"].items()))
        print("   per class AP:", {c: v["ap"] for c, v in t["per_class"].items()})
    print("->", out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
