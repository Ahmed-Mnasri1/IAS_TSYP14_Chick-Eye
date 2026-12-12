"""Train the printed-chicken pose classifier: normal (on its base, any direction) vs flipped (on its back).

The crops come from the Pi's live watch (`pi_live_watch.py --save-crops DIR`): DIR/standing, DIR/side
(both "normal": a figure on its side is a normal pose for the demo) and DIR/back ("flipped"). File
names start with the HHMMSS of the frame, so the arrangement (round) a crop belongs to is known.

Crops of one arrangement are near-copies, so the model is judged on arrangements it never saw:
two folds (train on some rounds, test on the others), then a final model on everything.

    .venv-gpu/Scripts/python scripts/train_pose_classifier.py datasets/printed_chick_poses --out ../models/pose_cls
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms

SIZE = 112
CLASSES = ("normal", "flipped")
FOLDER_CLASS = {"standing": 0, "side": 0, "back": 1}
MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]


def round_of(name: str, rounds: list[tuple[str, str, str]]) -> str:
    """The arrangement a crop belongs to, from its HHMMSS prefix."""
    t = name.split("_")[0]
    for label, lo, hi in rounds:
        if lo <= t < hi:
            return label
    return "other"


def load(root: Path) -> list[tuple[Path, int, str]]:
    # recording windows on 2026-12-03 (Pi clock): one per arrangement
    rounds = [("standing1", "201700", "201930"), ("standing2", "201930", "202200"),
              ("side1", "202500", "202800"), ("back1", "203100", "203400"), ("back2", "203400", "203700")]
    items = []
    for folder, cls in FOLDER_CLASS.items():
        for f in sorted((root / folder).glob("*.jpg")):
            items.append((f, cls, round_of(f.name, rounds)))
    return items


class Crops(torch.utils.data.Dataset):
    def __init__(self, items, train: bool):
        self.items = items
        aug = [transforms.RandomHorizontalFlip(), transforms.RandomRotation(25, fill=(70, 60, 110)),
               transforms.ColorJitter(0.3, 0.3, 0.3, 0.03),
               transforms.RandomResizedCrop(SIZE, scale=(0.75, 1.0), ratio=(0.8, 1.25))] if train else \
              [transforms.Resize((SIZE, SIZE))]
        self.tf = transforms.Compose([*aug, transforms.ToTensor(), transforms.Normalize(MEAN, STD)])

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        f, cls, _ = self.items[i]
        img = Image.open(f).convert("RGB")
        img = square(img)
        return self.tf(img), cls


def square(img: Image.Image) -> Image.Image:
    """Pad to a square with the mat's colour, so the figure keeps its proportions (same as on the Pi)."""
    w, h = img.size
    s = max(w, h)
    out = Image.new("RGB", (s, s), (70, 60, 110))
    out.paste(img, ((s - w) // 2, (s - h) // 2))
    return out.resize((SIZE, SIZE))


def make_model() -> nn.Module:
    m = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.IMAGENET1K_V1)
    m.classifier[3] = nn.Linear(m.classifier[3].in_features, len(CLASSES))
    return m


def train(items, epochs: int, device: str, seed: int = 0) -> nn.Module:
    torch.manual_seed(seed)
    random.seed(seed)
    m = make_model().to(device)
    counts = np.bincount([c for _, c, _ in items], minlength=len(CLASSES))
    weights = [1.0 / counts[c] for _, c, _ in items]
    sampler = torch.utils.data.WeightedRandomSampler(weights, num_samples=len(items), replacement=True)
    dl = torch.utils.data.DataLoader(Crops(items, True), batch_size=64, sampler=sampler, num_workers=0)
    opt = torch.optim.AdamW(m.parameters(), lr=1e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs * len(dl))
    loss_fn = nn.CrossEntropyLoss(label_smoothing=0.05)
    for _ in range(epochs):
        m.train()
        for x, y in dl:
            x, y = x.to(device), y.to(device)
            opt.zero_grad()
            loss_fn(m(x), y).backward()
            opt.step()
            sched.step()
    return m.eval()


@torch.no_grad()
def evaluate(m, items, device: str) -> dict:
    dl = torch.utils.data.DataLoader(Crops(items, False), batch_size=128, num_workers=0)
    probs, ys = [], []
    for x, y in dl:
        probs.append(torch.softmax(m(x.to(device)), 1)[:, 1].cpu())
        ys.append(y)
    p, y = torch.cat(probs).numpy(), torch.cat(ys).numpy()
    pred = p >= 0.5
    out = {"n": int(len(y)), "accuracy": round(float((pred == y).mean()), 4)}
    for cls, name in enumerate(CLASSES):
        sel = y == cls
        if sel.any():
            out[f"{name}_correct"] = f"{int((pred[sel] == cls).sum())}/{int(sel.sum())}"
    by_round = {}
    for (f, c, r), pi in zip(items, p):
        by_round.setdefault(r, []).append(int((pi >= 0.5) == c))
    out["by_round"] = {r: f"{sum(v)}/{len(v)}" for r, v in by_round.items()}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("crops", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--no-folds", action="store_true", help="skip the held-out check, train the final model only")
    a = ap.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    items = load(a.crops)
    print(f"{len(items)} crops:", {r: sum(1 for *_, x in items if x == r) for r in sorted({x for *_, x in items})})

    folds = [({"standing1", "side1", "back1"}, {"standing2", "back2"}),
             ({"standing2", "back2"}, {"standing1", "side1", "back1"})]
    report = {"classes": CLASSES, "size": SIZE, "folds": []}
    for tr, te in ([] if a.no_folds else folds):
        m = train([i for i in items if i[2] in tr], a.epochs, device)
        res = evaluate(m, [i for i in items if i[2] in te], device)
        res["train_rounds"], res["test_rounds"] = sorted(tr), sorted(te)
        print("fold", res, flush=True)
        report["folds"].append(res)

    m = train(items, a.epochs, device)
    a.out.mkdir(parents=True, exist_ok=True)
    m.cpu()
    torch.save(m.state_dict(), a.out / "pose_cls.pt")
    onnx_path = a.out / "pose_cls.onnx"
    # the classic (TorchScript) exporter: OpenCV's DNN module mis-runs the dynamo exporter's MobileNetV3
    # (same output for any image, 2026-12-03)
    torch.onnx.export(m, torch.zeros(1, 3, SIZE, SIZE), str(onnx_path), input_names=["x"],
                      output_names=["logits"], opset_version=13, dynamic_axes={"x": {0: "n"}, "logits": {0: "n"}},
                      dynamo=False)
    import onnx      # one self-contained file for the Pi (the exporter may put the weights beside it)

    model = onnx.load(str(onnx_path))
    onnx.save(model, str(onnx_path), save_as_external_data=False)
    Path(str(onnx_path) + ".data").unlink(missing_ok=True)
    report["final"] = {"n": len(items), "epochs": a.epochs, "mean": MEAN, "std": STD, "pad_rgb": [70, 60, 110]}
    (a.out / "pose_cls.json").write_text(json.dumps(report, indent=2))
    print("saved", a.out / "pose_cls.onnx")


if __name__ == "__main__":
    main()
