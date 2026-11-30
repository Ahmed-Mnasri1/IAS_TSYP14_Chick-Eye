"""Per-bird digital twin for the pilot pen: colour-marked chicks, one timeline per bird.

Plan A of urgent.md. Each of the (up to five) pilot chicks carries a livestock-marker colour on its
back. The colour IS the identity, so no re-identification model and no ByteTrack are needed: a bird
lost behind another keeps its history when it reappears, and the Pi saves the tracker's time.

Per sampled frame (default 1 frame/s):
  1. detect chickens (YOLO, 320 px is enough for a 0.5 m2 pen)
  2. score every box against every mark colour (HSV pixels inside the box's central ellipse)
  3. assign colours to boxes (best score first, one box per bird, gated by how far a bird can move)
  4. update each bird's twin: position, speed over 60 s, zone (feeder / drinker / other), time since
     it last fed and drank, distance to its nearest flock-mate, a position-based state, and the
     relative-mode behavioural twin (inactive / isolated / posture compared with the other birds)
  5. join the nearest climate sample (T, RH) if a climate CSV is given

Outputs in --out: timeline.csv (one row per bird per sample), alerts.jsonl (twin alerts),
summary.json (per-bird totals), and with --video-out an annotated MP4.

"state" is derived from position and movement only (feeding / drinking / moving / resting). It is not
a behaviour classifier; "panting" is the probability from the distilled panting student (--panting-model, from
panting_train.py) on 8 crops of the bird over the last 0.84 s; empty without the model.

With --behaviour-model (behaviour_train.py student, 10 classes: eat, drink, rest, walk, preen, forage, pant,
peck, dust, other) every marked bird also gets a behaviour per sample, a time budget in summary.json, and
behaviour alerts (feather pecking, sustained panting, a bird resting far more than its flock-mates).
--behaviour-flock N scores up to N detected birds per sample whether marked or not, and writes the flock's
time budget to flock_behaviour.csv: this works on unmarked flocks too.

    python cv-feasibility/scripts/pilot_twin.py --source pen.mp4 --out results/pilot_twin/run1 \
        --zones zones.json --climate climate.csv --start 2026-12-02T08:00:00Z
    python cv-feasibility/scripts/pilot_twin.py --source 0 ...        # live USB camera
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

# Rules learnt on real footage (results/pilot_twin/README.md): choose mark colours that nothing else in
# the pen carries (no other marked birds, no coloured feeders), and light the pen with white light: a
# red heat lamp or a cyan LED tints whole birds and breaks colour identity.
# OpenCV HSV: H 0-179, S and V 0-255. Livestock marker sprays are saturated; white or yellow-white
# feathers and brown litter are not, which is what makes the marks separable. Calibrate on the pen with
# --calibrate (prints the colour scores of every box) and override with --palette palette.json.
DEFAULT_PALETTE: dict[str, list[list[int]]] = {
    "red": [[0, 120, 70, 8, 255, 255], [170, 120, 70, 179, 255, 255]],
    "yellow": [[20, 120, 90, 34, 255, 255]],
    "green": [[40, 90, 50, 85, 255, 255]],
    "blue": [[95, 120, 50, 130, 255, 255]],
    "purple": [[135, 80, 50, 165, 255, 255]],
}


# ----------------------------------------------------------------------------- colour identity
def ellipse_mask(h: int, w: int, shrink: float = 0.85) -> np.ndarray:
    """Pixels of the box's central ellipse: the bird's back, not its neighbours in the corners."""
    yy, xx = np.ogrid[:h, :w]
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    ry, rx = max(1.0, shrink * h / 2.0), max(1.0, shrink * w / 2.0)
    return ((yy - cy) / ry) ** 2 + ((xx - cx) / rx) ** 2 <= 1.0


def white_balance(frame_bgr: np.ndarray) -> np.ndarray:
    """Grey-world white balance: removes a global colour cast (heat lamp, LED) before colour scoring."""
    f = frame_bgr.astype(np.float32)
    means = f.reshape(-1, 3).mean(0) + 1e-6
    return np.clip(f * (means.mean() / means), 0, 255).astype(np.uint8)


def colour_scores(crop_bgr: np.ndarray, palette: dict[str, list[list[int]]],
                  contrast: bool = False) -> dict[str, float]:
    """Per colour: share of the bird's back (central ellipse) in the colour's HSV range. With
    contrast=True, minus the share on the bird's rim: a spray mark sits on the back, while a local
    light cast (a red lamp, a cyan LED) tints back and rim alike and so cancels out."""
    import cv2

    if crop_bgr.size == 0:
        return {name: 0.0 for name in palette}
    hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    h, w = hsv.shape[:2]
    centre = ellipse_mask(h, w, 0.55) if contrast else ellipse_mask(h, w)
    rim = ellipse_mask(h, w, 0.95) & ~ellipse_mask(h, w, 0.6)
    n_c, n_r = max(1, int(centre.sum())), max(1, int(rim.sum()))
    out = {}
    for name, ranges in palette.items():
        m = np.zeros((h, w), bool)
        for lo_h, lo_s, lo_v, hi_h, hi_s, hi_v in ranges:
            m |= cv2.inRange(hsv, (lo_h, lo_s, lo_v), (hi_h, hi_s, hi_v)).astype(bool)
        s = float((m & centre).sum()) / n_c
        if contrast:
            s = max(0.0, s - float((m & rim).sum()) / n_r)
        out[name] = s
    return out


def assign_colours(scores: list[dict[str, float]], centres: list[tuple[float, float]],
                   last_pos: dict[str, tuple[float, float, float]], now: float, *,
                   min_score: float, max_speed_px_s: float) -> dict[str, int]:
    """Greedy one-to-one assignment colour -> detection index, best score first. A pair is refused
    when the colour is too faint, or when the bird would have moved faster than max_speed_px_s since
    it was last seen (a neighbour with a speck of the same colour)."""
    pairs = []
    for j, sc in enumerate(scores):
        for name, s in sc.items():
            if s < min_score:
                continue
            lp = last_pos.get(name)
            if lp is not None:
                dt = max(1e-3, now - lp[2])
                if math.hypot(centres[j][0] - lp[0], centres[j][1] - lp[1]) > max_speed_px_s * dt + 40.0:
                    continue
            pairs.append((s, name, j))
    pairs.sort(reverse=True)
    used_b, used_d, out = set(), set(), {}
    for s, name, j in pairs:
        if name in used_b or j in used_d:
            continue
        out[name] = j
        used_b.add(name)
        used_d.add(j)
    return out


# ----------------------------------------------------------------------------- zones
def load_zones(path: str | None, frame_wh: tuple[int, int]) -> dict[str, list[list[float]]]:
    """zones.json: {"feeder": [[x0, y0, x1, y1], ...], "drinker": [...]} as fractions of the frame."""
    if not path:
        return {}
    w, h = frame_wh
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return {k: [[r[0] * w, r[1] * h, r[2] * w, r[3] * h] for r in v] for k, v in raw.items()}


def zone_of(point: tuple[float, float], zones: dict[str, list[list[float]]]) -> str:
    x, y = point
    for name, rects in zones.items():
        for x0, y0, x1, y1 in rects:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return name
    return "other"


# ----------------------------------------------------------------------------- climate
def load_climate(path: str | None) -> list[tuple[float, float | None, float | None]]:
    """CSV with columns ts (ISO-8601 or epoch seconds), t_c, rh_pct. Sorted by time."""
    if not path:
        return []
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            ts = r.get("ts") or r.get("timestamp")
            try:
                t = float(ts)
            except (TypeError, ValueError):
                t = datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
            num = lambda k: float(r[k]) if r.get(k) not in (None, "") else None  # noqa: E731
            rows.append((t, num("t_c"), num("rh_pct")))
    rows.sort()
    return rows


def climate_at(rows, t: float, max_gap_s: float = 120.0):
    if not rows:
        return None, None
    i = int(np.searchsorted([r[0] for r in rows], t))
    best = min((rows[k] for k in (i - 1, i) if 0 <= k < len(rows)), key=lambda r: abs(r[0] - t))
    return (best[1], best[2]) if abs(best[0] - t) <= max_gap_s else (None, None)


# ----------------------------------------------------------------------------- per-bird twin
@dataclass
class BirdState:
    name: str
    track: deque = field(default_factory=lambda: deque(maxlen=600))  # (t, x, y)
    last_seen: float | None = None
    last_fed: float | None = None
    last_drank: float | None = None
    seconds_seen: float = 0.0
    seconds_by_state: dict = field(default_factory=dict)
    distance_px: float = 0.0
    id_scores: deque = field(default_factory=lambda: deque(maxlen=30))
    seconds_by_behaviour: dict = field(default_factory=dict)
    behaviours: deque = field(default_factory=lambda: deque(maxlen=900))   # (t, label, p), last ~15 min
    last_alert: dict = field(default_factory=dict)                          # alert type -> t


class PenTwin:
    """Timeline and twin of every marked bird. Feed it one frame's assigned boxes at a time."""

    def __init__(self, birds: list[str], zones: dict, *, px_per_cm: float | None = None,
                 moving_px_s: float = 3.0, twin_kwargs: dict | None = None):
        from behavioral_digital_twin import BehavioralDigitalTwin

        self.birds = {b: BirdState(b) for b in birds}
        self.zones = zones
        self.px_per_cm = px_per_cm
        self.moving_px_s = moving_px_s
        self.ids = {b: i + 1 for i, b in enumerate(birds)}
        k = max(1, min(2, len(birds) - 2))
        self.twin = BehavioralDigitalTwin(**{"mode": "relative", "window_s": 600.0, "sustain_s": 60.0,
                                             "gap_tolerance_s": 15.0, "knn_k": k,
                                             "component_threshold": 0.85, **(twin_kwargs or {})})
        self.last_t: float | None = None

    def speed_60s(self, b: BirdState, now: float) -> float | None:
        old = [p for p in b.track if now - p[0] >= 55.0]
        if not old:
            return None
        t0, x0, y0 = old[-1]
        return math.hypot(b.track[-1][1] - x0, b.track[-1][2] - y0) / (now - t0)

    def step(self, now: float, assigned: dict[str, dict], activity: float | None,
             climate: tuple[float | None, float | None],
             panting: dict[str, float] | None = None,
             behaviour: dict[str, tuple[str, float]] | None = None) -> tuple[list[dict], list[dict]]:
        dt = 0.0 if self.last_t is None else now - self.last_t
        self.last_t = now
        centres = {n: d["centre"] for n, d in assigned.items()}
        rows = []
        for name, b in self.birds.items():
            d = assigned.get(name)
            row = {"t": round(now, 2), "bird": name, "visible": d is not None, "x": None, "y": None,
                   "zone": None, "state": "unseen", "speed_px_s": None, "nn_px": None,
                   "since_fed_s": None if b.last_fed is None else round(now - b.last_fed, 1),
                   "since_drank_s": None if b.last_drank is None else round(now - b.last_drank, 1),
                   "id_score": None, "t_c": climate[0], "rh_pct": climate[1], "panting": None,
                   "behaviour": None, "behaviour_p": None}
            if d is not None:
                x, y = d["centre"]
                if b.track:
                    b.distance_px += math.hypot(x - b.track[-1][1], y - b.track[-1][2])
                b.track.append((now, x, y))
                b.last_seen = now
                b.seconds_seen += dt
                b.id_scores.append(d["score"])
                zone = zone_of((x, y), self.zones)
                if zone == "feeder":
                    b.last_fed = now
                elif zone == "drinker":
                    b.last_drank = now
                sp = self.speed_60s(b, now)
                others = [c for n, c in centres.items() if n != name]
                nn = min((math.hypot(x - ox, y - oy) for ox, oy in others), default=None)
                if zone in ("feeder", "drinker"):
                    state = "feeding" if zone == "feeder" else "drinking"
                elif sp is not None and sp >= self.moving_px_s:
                    state = "moving"
                elif sp is not None:
                    state = "resting"
                else:
                    state = "warming_up"
                b.seconds_by_state[state] = b.seconds_by_state.get(state, 0.0) + dt
                row.update(x=round(x, 1), y=round(y, 1), zone=zone, state=state,
                           speed_px_s=None if sp is None else round(sp, 2),
                           nn_px=None if nn is None else round(nn, 1), id_score=round(d["score"], 3),
                           since_fed_s=None if b.last_fed is None else round(now - b.last_fed, 1),
                           since_drank_s=None if b.last_drank is None else round(now - b.last_drank, 1),
                           panting=None if not panting or name not in panting else round(panting[name], 3))
                if behaviour and name in behaviour:
                    lab, p = behaviour[name]
                    b.behaviours.append((now, lab, p))
                    b.seconds_by_behaviour[lab] = b.seconds_by_behaviour.get(lab, 0.0) + dt
                    row.update(behaviour=lab, behaviour_p=round(p, 3))
            rows.append(row)
        dets = [{"box": d["box"], "track_id": self.ids[n], "confidence": d["conf"]} for n, d in assigned.items()]
        alerts = self.twin.update(dets, None, zone_activity=activity, now=now)
        inv = {v: k for k, v in self.ids.items()}
        for a in alerts:
            a["bird"] = inv.get(a["track_id"])
            a["t"] = round(now, 2)
        if behaviour:
            alerts += self.behaviour_alerts(now)
        return rows, alerts

    # behaviour alert rules: (label, samples in the last 10 that must carry it with p >= 0.5, cooldown s)
    BEHAVIOUR_RULES = (("peck", 3, 60.0), ("pant", 6, 300.0))

    def behaviour_alerts(self, now: float) -> list[dict]:
        """Feather pecking and sustained panting from the last 10 samples of each bird, and a bird resting
        far more than its flock-mates over the last 10 minutes (needs at least 5 minutes seen)."""
        out = []

        def fire(b, kind, **extra):
            if now - b.last_alert.get(kind, -1e18) >= extra.pop("cooldown"):
                b.last_alert[kind] = now
                out.append({"t": round(now, 2), "bird": b.name, "type": kind, "source": "behaviour", **extra})

        rest_share = {}
        for b in self.birds.values():
            last10 = [x for x in b.behaviours if now - x[0] <= 10.5]
            for lab, need, cool in self.BEHAVIOUR_RULES:
                n = sum(1 for _, l, p in last10 if l == lab and p >= 0.5)
                if n >= need:
                    fire(b, lab, cooldown=cool, samples_in_last_10=n)
            win = [x for x in b.behaviours if now - x[0] <= 600.0]
            if len(win) >= 300:
                rest_share[b.name] = sum(1 for _, l, _ in win if l == "rest") / len(win)
        for name, share in rest_share.items():
            others = [v for n, v in rest_share.items() if n != name]
            if others and share >= 0.85 and share - float(np.median(others)) >= 0.30:
                fire(self.birds[name], "inactive_vs_flock", cooldown=600.0, rest_share=round(share, 2),
                     flock_median=round(float(np.median(others)), 2))
        return out

    def summary(self) -> dict:
        out = {}
        for name, b in self.birds.items():
            total = sum(b.seconds_by_state.values())
            tb = sum(b.seconds_by_behaviour.values())
            out[name] = {
                "share_by_behaviour_pct": {k: round(100 * v / tb, 1) for k, v in
                                           sorted(b.seconds_by_behaviour.items(), key=lambda kv: -kv[1])}
                if tb else {},
                "seconds_seen": round(b.seconds_seen, 1),
                "share_by_state_pct": {k: round(100 * v / total, 1) for k, v in sorted(b.seconds_by_state.items())}
                if total else {},
                "distance_px": round(b.distance_px, 1),
                "distance_m": None if not self.px_per_cm else round(b.distance_px / self.px_per_cm / 100, 2),
                "median_id_score": None if not b.id_scores else round(float(np.median(b.id_scores)), 3),
                "fed_seen": b.last_fed is not None, "drank_seen": b.last_drank is not None,
            }
        return out


# ----------------------------------------------------------------------------- panting
PANT_TIMES = tuple(-0.12 * k for k in range(7, -1, -1))     # 8 frames over 0.84 s, as in training


def panting_crop(frame, box, out: int = 96) -> np.ndarray:
    """Same preprocessing as panting_data.py + panting_train.py (eval): square crop 1.15x the box,
    128 px, centre 90 %, resized to `out`, RGB, ImageNet-normalised, CHW."""
    import cv2

    h, w = frame.shape[:2]
    x, y, bw, bh = box
    cx, cy, side = x + bw / 2, y + bh / 2, max(bw, bh) * 1.15
    a0, b0 = int(round(cx - side / 2)), int(round(cy - side / 2))
    a1, b1 = int(round(cx + side / 2)), int(round(cy + side / 2))
    pad = max(0, -a0, -b0, a1 - w, b1 - h)
    if pad:
        frame = cv2.copyMakeBorder(frame, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
        a0, b0, a1, b1 = a0 + pad, b0 + pad, a1 + pad, b1 + pad
    c = cv2.resize(frame[b0:b1, a0:a1], (128, 128), interpolation=cv2.INTER_AREA)
    m = (128 - int(128 * 0.9)) // 2
    c = cv2.resize(c[m:m + int(128 * 0.9), m:m + int(128 * 0.9)], (out, out), interpolation=cv2.INTER_AREA)
    c = c[:, :, ::-1].astype(np.float32) / 255.0
    c = (c - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
    return c.transpose(2, 0, 1)


def window_crop128(frame, box) -> np.ndarray:
    """The 128-px square crop stored for training and labelling (panting_data.square_crop, 1.15x)."""
    import cv2

    h, w = frame.shape[:2]
    x, y, bw, bh = box
    cx, cy, side = x + bw / 2, y + bh / 2, max(bw, bh) * 1.15
    a0, b0 = int(round(cx - side / 2)), int(round(cy - side / 2))
    a1, b1 = int(round(cx + side / 2)), int(round(cy + side / 2))
    pad = max(0, -a0, -b0, a1 - w, b1 - h)
    if pad:
        frame = cv2.copyMakeBorder(frame, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
        a0, b0, a1, b1 = a0 + pad, b0 + pad, a1 + pad, b1 + pad
    return cv2.resize(frame[b0:b1, a0:a1], (128, 128), interpolation=cv2.INTER_AREA)


class WindowWriter:
    """Saves each bird's 8-crop window every sample (same format as panting_data.py windows), for
    labelling (label_windows.py) and fine-tuning (panting_train.py --finetune)."""

    def __init__(self, stem: str):
        self.stem = stem
        self.jpgs, self.birds, self.times, self.scores = [], [], [], []

    def add(self, frames, assigned: dict, now: float, panting: dict | None):
        import cv2
        for name, d in assigned.items():
            row = [cv2.imencode(".jpg", window_crop128(f, d["box"]), [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()
                   for f in frames]
            self.jpgs.append(row)
            self.birds.append(name)
            self.times.append(now)
            self.scores.append(np.nan if not panting or name not in panting else panting[name])

    def save(self, path: Path) -> int:
        n = len(self.jpgs)
        if not n:
            return 0
        jp = np.empty((n, 8), dtype=object)
        for i, r in enumerate(self.jpgs):
            jp[i] = r
        birds = np.array(self.birds)
        names = sorted(set(self.birds))
        np.savez(path, jpgs=jp, labels=np.full(n, 255, np.uint8),            # 255 = not labelled yet
                 actions=np.array(["unlabelled"] * n), tracks=np.array([names.index(b) for b in birds], np.int32),
                 frames=np.round(np.array(self.times) * 25).astype(np.int64),     # 25 per second, as Big Broiler
                 birds=birds, t=np.array(self.times), score=np.array(self.scores, np.float32),
                 video=np.array([self.stem] * n), offsets=np.arange(-21, 1, 3))
        return n


class PantingScorer:
    """Runs the distilled panting student (ONNX) on 8 crops of each bird over the last 0.84 s.
    The bird's current box is used for all 8 frames: a panting bird barely moves."""

    def __init__(self, onnx_path: str, threshold: float | None = None):
        import onnxruntime as ort

        self.session = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        shape = self.session.get_inputs()[0].shape
        self.size = int(shape[-1]) if isinstance(shape[-1], int) else 96
        self.threshold = threshold

    @staticmethod
    def pick_frames(buffer, now: float):
        """The buffered frame closest to each of the 8 sample times; None if the buffer is too short."""
        if not buffer or now - buffer[0][0] < 0.80:
            return None
        out = []
        for dt in PANT_TIMES:
            t = now + dt
            out.append(min(buffer, key=lambda tf: abs(tf[0] - t))[1])
        return out

    def score(self, frames, boxes: dict[str, list[float]]) -> dict[str, float]:
        if not frames or not boxes:
            return {}
        names = list(boxes)
        x = np.stack([np.stack([panting_crop(f, boxes[n], self.size) for f in frames]) for n in names])
        logit = self.session.run(None, {self.session.get_inputs()[0].name: x.astype(np.float32)})[0]
        prob = 1.0 / (1.0 + np.exp(-np.asarray(logit, np.float64).reshape(-1)))
        return {n: float(p) for n, p in zip(names, prob)}


BEHAVIOURS = ["eat", "drink", "rest", "walk", "preen", "forage", "pant", "peck", "dust", "other"]


def union_box(box, prev_box):
    """Training crops cover the union of the bird's boxes over the 0.84-s window (panting_data.square_crop).
    Detection runs once per sample, so the union of this box and the previous sample's box stands in."""
    if prev_box is None:
        return box
    x0, y0 = min(box[0], prev_box[0]), min(box[1], prev_box[1])
    x1 = max(box[0] + box[2], prev_box[0] + prev_box[2])
    y1 = max(box[1] + box[3], prev_box[1] + prev_box[3])
    return [x0, y0, x1 - x0, y1 - y0]


class BehaviourScorer:
    """Runs the distilled behaviour student (ONNX, behaviour_train.py) on 8 crops of each bird over the
    last 0.84 s, with the same crop as training (square 1.15x the box, centre 90 %, 96 px)."""

    def __init__(self, onnx_path: str, classes: list[str] | None = None):
        import onnxruntime as ort

        self.session = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        shape = self.session.get_inputs()[0].shape
        self.size = int(shape[-1]) if isinstance(shape[-1], int) else 96
        cj = Path(onnx_path).with_name("behaviour_classes.json")
        self.classes = classes or (json.loads(cj.read_text()) if cj.exists() else BEHAVIOURS)

    def probs(self, frames, boxes: dict) -> dict:
        """{key: probability vector over self.classes}."""
        if not frames or not boxes:
            return {}
        keys = list(boxes)
        x = np.stack([np.stack([panting_crop(f, boxes[k], self.size) for f in frames]) for k in keys])
        logit = np.asarray(self.session.run(None, {self.session.get_inputs()[0].name: x.astype(np.float32)})[0],
                           np.float64)
        e = np.exp(logit - logit.max(1, keepdims=True))
        p = e / e.sum(1, keepdims=True)
        return {k: p[i] for i, k in enumerate(keys)}

    def label(self, pv) -> tuple[str, float]:
        i = int(np.argmax(pv))
        return self.classes[i], float(pv[i])


# ----------------------------------------------------------------------------- video loop
def detect(model, frame, imgsz: int, conf: float) -> list[dict]:
    r = model.predict(frame, imgsz=imgsz, conf=conf, verbose=False)[0]
    out = []
    for (x0, y0, x1, y1), c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist()):
        out.append({"box": [x0, y0, x1 - x0, y1 - y0], "conf": float(c),
                    "centre": ((x0 + x1) / 2.0, (y0 + y1) / 2.0)})
    return out


def flock_activity(prev_gray, gray) -> float | None:
    """Mean absolute frame difference, scaled so a calm pen is ~0 and a busy one ~1."""
    if prev_gray is None or prev_gray.shape != gray.shape:
        return None
    import cv2
    return float(min(1.0, cv2.absdiff(prev_gray, gray).mean() / 8.0))


COLOUR_BGR = {"red": (40, 40, 230), "yellow": (40, 220, 240), "green": (60, 200, 60), "blue": (230, 120, 40),
              "purple": (200, 60, 170)}


def draw(frame, assigned, rows, alerts):
    import cv2
    by_bird = {r["bird"]: r for r in rows}
    alerted = {a["bird"] for a in alerts}
    for name, d in assigned.items():
        x, y, w, h = (int(v) for v in d["box"])
        col = (0, 0, 255) if name in alerted else COLOUR_BGR.get(name, (255, 255, 255))
        cv2.rectangle(frame, (x, y), (x + w, y + h), col, 3 if name in alerted else 2)
        r = by_bird[name]
        cv2.putText(frame, f"{name} {r['state']}", (x, max(14, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 2)
    return frame


def run(a) -> dict:
    import cv2
    from ultralytics import YOLO

    palette = DEFAULT_PALETTE if not a.palette else json.loads(Path(a.palette).read_text(encoding="utf-8"))
    birds = [b for b in a.birds.split(",") if b in palette]
    src = int(a.source) if str(a.source).isdigit() else a.source
    live = isinstance(src, int) or str(src).startswith(("http://", "https://", "rtsp://"))   # camera or network stream
    net = live and not isinstance(src, int)

    def open_source():
        if net:   # time out instead of blocking forever when the camera hangs
            return cv2.VideoCapture(src, cv2.CAP_FFMPEG, [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000,
                                                         cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000])
        return cv2.VideoCapture(src)

    cap = open_source()
    if not cap.isOpened():
        raise SystemExit(f"cannot open {a.source}")
    fps_in = cap.get(cv2.CAP_PROP_FPS) or 25.0
    outages = []                                   # (lost_at, back_at) wall-clock s, live sources only
    start = (datetime.fromisoformat(a.start.replace("Z", "+00:00")).timestamp() if a.start
             else time.time())
    # timestamps run on the monotonic clock from the start time: after a cold boot the Pi (no RTC) corrects
    # its wall clock by minutes once NTP syncs, which must not show up as a jump in durations or speeds
    mono0 = time.monotonic()

    def clock():
        return start + time.monotonic() - mono0
    model = YOLO(a.model)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    climate = load_climate(a.climate)
    twin = None
    writer = None
    last_pos: dict[str, tuple[float, float, float]] = {}
    prev_gray = None
    tl = open(out / "timeline.csv", "w", newline="", encoding="utf-8")
    al = open(out / "alerts.jsonl", "w", encoding="utf-8")
    cw = None
    n_frames = n_samples = 0
    step = max(1, int(round(fps_in / a.sample_fps)))
    infer_ms = []
    t_wall0 = clock()
    scorer = PantingScorer(a.panting_model) if a.panting_model else None
    bscorer = BehaviourScorer(a.behaviour_model) if a.behaviour_model else None
    rng = np.random.default_rng(0)
    prev_named: dict[str, tuple[float, list]] = {}      # bird -> (t, box) at the previous sample
    prev_dets: list[tuple[float, tuple, list]] = []     # (t, centre, box) of every detection, previous sample
    fb_counts = np.zeros(len(bscorer.classes)) if bscorer else None
    fb = None
    saver = WindowWriter(Path(a.out).name) if a.save_windows else None
    buffer: deque = deque(maxlen=max(8, int(fps_in * 0.9) + 2))   # last ~0.9 s of frames, for panting
    last_proc = -1e18
    stage_ms = {"decode": [], "panting": [], "behaviour": [], "save_windows": [], "sample_total": []}
    if bscorer and a.behaviour_flock:
        fb = open(out / "flock_behaviour.csv", "w", newline="", encoding="utf-8")
        fb.write("t,n_detected,n_scored," + ",".join(bscorer.classes) + "\n")
    status = open(out / "status.csv", "w", encoding="utf-8") if a.status_every else None
    if status:
        status.write("wall_s,samples,frames,sample_ms_last_min,temp_c,rss_mib,outages\n")
    next_status, last_status_n = clock() + (a.status_every or 0), 0
    try:
        while True:
            t_dec = time.perf_counter()
            ok, frame = cap.read()
            stage_ms["decode"].append(1000 * (time.perf_counter() - t_dec))
            if not ok and live and a.reconnect:
                lost = clock()
                print(f"{time.strftime('%H:%M:%S')} source lost, reconnecting", flush=True)
                cap.release()
                while True:
                    if a.max_seconds and clock() - start > a.max_seconds:
                        break
                    time.sleep(2)
                    cap = open_source()
                    if cap.isOpened():
                        ok, frame = cap.read()
                        if ok:
                            break
                    cap.release()
                if ok:
                    outages.append((round(lost - t_wall0, 1), round(clock() - t_wall0, 1)))
                    print(f"{time.strftime('%H:%M:%S')} source back after {clock() - lost:.1f} s", flush=True)
                    buffer.clear()                 # frames from before the gap must not form a panting window
                    prev_gray = None
            if not ok:
                break
            if status and clock() >= next_status:
                recent = stage_ms["sample_total"][last_status_n:]
                last_status_n = len(stage_ms["sample_total"])
                try:
                    rss = int(next(l for l in open("/proc/self/status") if l.startswith("VmRSS")).split()[1]) / 1024
                    tc = int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000
                except Exception:
                    rss = tc = float("nan")
                status.write(f"{clock() - t_wall0:.0f},{n_samples},{n_frames},"
                             f"{np.median(recent) if recent else float('nan'):.1f},{tc:.1f},{rss:.0f},{len(outages)}\n")
                status.flush()
                next_status = max(next_status + a.status_every, clock())   # no burst of lines after a gap
            n_frames += 1
            t_frame = clock() if live else start + (n_frames - 1) / fps_in
            if scorer is not None or saver is not None or bscorer is not None:
                buffer.append((t_frame, frame))
            if live:
                if t_frame - last_proc < 1.0 / a.sample_fps:
                    continue
                last_proc = t_frame
            elif (n_frames - 1) % step:
                continue
            now = t_frame
            if a.max_seconds and now - start > a.max_seconds:
                break
            h, w = frame.shape[:2]
            if twin is None:
                twin = PenTwin(birds, load_zones(a.zones, (w, h)), px_per_cm=a.px_per_cm)
            t_sample = time.perf_counter()
            t0 = time.perf_counter()
            dets = detect(model, frame, a.imgsz, a.conf)
            infer_ms.append(1000 * (time.perf_counter() - t0))
            wb = white_balance(frame) if a.white_balance else frame
            for d in dets:
                x, y, bw, bh = (int(max(0, v)) for v in d["box"])
                d["scores"] = colour_scores(wb[y:y + bh, x:x + bw], {b: palette[b] for b in birds},
                                            contrast=a.contrast)
            if a.calibrate:
                for d in dets:
                    print({k: round(v, 3) for k, v in d["scores"].items() if v > 0.005}, [round(v) for v in d["box"]])
            pick = assign_colours([d["scores"] for d in dets], [d["centre"] for d in dets], last_pos, now,
                                  min_score=a.min_score, max_speed_px_s=a.max_speed_px_s)
            assigned = {}
            for name, j in pick.items():
                assigned[name] = {**dets[j], "score": dets[j]["scores"][name]}
                last_pos[name] = (*dets[j]["centre"], now)
            gray = cv2.cvtColor(cv2.resize(frame, (320, int(320 * h / w))), cv2.COLOR_BGR2GRAY)
            activity = flock_activity(prev_gray, gray)
            prev_gray = gray
            pant = None
            frames8 = PantingScorer.pick_frames(list(buffer), now) if buffer else None
            if scorer is not None and frames8 and assigned:
                tp = time.perf_counter()
                pant = scorer.score(frames8, {n: d["box"] for n, d in assigned.items()})
                stage_ms["panting"].append(1000 * (time.perf_counter() - tp) / len(assigned))
            bhv = None
            if bscorer is not None and frames8 and dets:
                tb = time.perf_counter()
                boxes = {}
                for name, d in assigned.items():           # marked birds: union with the bird's last box
                    pb = prev_named.get(name)
                    boxes[("bird", name)] = union_box(d["box"], pb[1] if pb and now - pb[0] <= 1.5 else None)
                if a.behaviour_flock:                      # any detected bird, marked or not
                    pick_i = rng.permutation(len(dets))[:a.behaviour_flock]
                    for j in pick_i:
                        cx, cy = dets[j]["centre"]
                        near = [(math.hypot(cx - c[0], cy - c[1]), bx) for t_, c, bx in prev_dets
                                if now - t_ <= 1.5]
                        near = min(near, key=lambda z: z[0], default=None)
                        side = max(dets[j]["box"][2], dets[j]["box"][3])
                        boxes[("det", int(j))] = union_box(dets[j]["box"],
                                                           near[1] if near and near[0] <= side else None)
                pv = bscorer.probs(frames8, boxes)
                stage_ms["behaviour"].append(1000 * (time.perf_counter() - tb) / max(1, len(boxes)))
                bhv = {k[1]: bscorer.label(v) for k, v in pv.items() if k[0] == "bird"}
                flock = [v for k, v in pv.items() if k[0] == "det"]
                if fb is not None and flock:
                    lab = np.bincount([int(np.argmax(v)) for v in flock], minlength=len(bscorer.classes))
                    fb_counts += lab
                    fb.write(f"{now:.2f},{len(dets)},{len(flock)}," + ",".join(str(int(v)) for v in lab) + "\n")
            prev_named = {n: (now, d["box"]) for n, d in assigned.items()} | {
                n: v for n, v in prev_named.items() if n not in assigned and now - v[0] <= 1.5}
            prev_dets = [(now, d["centre"], d["box"]) for d in dets]
            if saver is not None and frames8:
                ts_ = time.perf_counter()
                saver.add(frames8, assigned, now, pant)
                stage_ms["save_windows"].append(1000 * (time.perf_counter() - ts_))
            rows, alerts = twin.step(now, assigned, activity, climate_at(climate, now), pant, bhv)
            if cw is None:
                cw = csv.DictWriter(tl, fieldnames=list(rows[0]))
                cw.writeheader()
            cw.writerows(rows)
            for x in alerts:
                al.write(json.dumps(x) + "\n")
            if a.video_out:
                if writer is None:
                    writer = cv2.VideoWriter(str(out / "annotated.mp4"), cv2.VideoWriter_fourcc(*"mp4v"),
                                             a.sample_fps, (w, h))
                writer.write(draw(frame.copy(), assigned, rows, alerts))
            stage_ms["sample_total"].append(1000 * (time.perf_counter() - t_sample))
            n_samples += 1
    finally:
        cap.release()
        if status:
            status.close()
        if fb is not None:
            fb.close()
        if saver is not None:
            print(f"saved {saver.save(out / 'windows.npz')} bird windows to {out / 'windows.npz'}")
        tl.close()
        al.close()
        if writer is not None:
            writer.release()
    summ = {"source": str(a.source), "birds": birds, "samples": n_samples, "sample_fps": a.sample_fps,
            "imgsz": a.imgsz, "model": a.model,
            "inference_ms_median": round(float(np.median(infer_ms)), 1) if infer_ms else None,
            "stage_ms_median": {k: round(float(np.median(v)), 2) for k, v in stage_ms.items() if v},
            "note": "decode is per video frame (every frame is read for the panting buffer); panting and behaviour are per bird window; "
                    "sample_total is detection + identity + twin + panting + saving, once per sample",
            "frames_read": n_frames, "outages": outages,
            "behaviour_model": a.behaviour_model,
            "flock_behaviour_pct": None if fb_counts is None or not fb_counts.sum() else
            {c: round(100 * float(v) / float(fb_counts.sum()), 1) for c, v in zip(bscorer.classes, fb_counts)},
            "flock_windows_scored": None if fb_counts is None else int(fb_counts.sum()),
            "wall_s": round(clock() - t_wall0, 1),
            "per_bird": twin.summary() if twin else {}}
    (out / "summary.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    return summ


def parse(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True, help="video file, camera index (0), or stream URL (http://..., rtsp://...)")
    ap.add_argument("--out", default=str(ROOT / "results" / "pilot_twin" / "run"))
    ap.add_argument("--model", default=str(ROOT / "model" / "yolo11n_multisource.pt"))
    ap.add_argument("--imgsz", type=int, default=320)
    ap.add_argument("--conf", type=float, default=0.35)
    ap.add_argument("--sample-fps", type=float, default=1.0)
    ap.add_argument("--birds", default="red,yellow,green,blue,purple", help="mark colours in use")
    ap.add_argument("--palette", help="JSON {colour: [[hlo,slo,vlo,hhi,shi,vhi], ...]} to override DEFAULT_PALETTE")
    ap.add_argument("--min-score", type=float, default=0.03, help="share of the box that must carry the colour")
    ap.add_argument("--max-speed-px-s", type=float, default=150.0)
    ap.add_argument("--zones", help="zones.json: feeder / drinker rectangles as frame fractions")
    ap.add_argument("--climate", help="CSV ts,t_c,rh_pct")
    ap.add_argument("--start", help="wall-clock time of the video's first frame (ISO-8601); default now")
    ap.add_argument("--px-per-cm", type=float, help="floor scale, for distances in metres")
    ap.add_argument("--max-seconds", type=float)
    ap.add_argument("--no-reconnect", dest="reconnect", action="store_false",
                    help="stop when a camera or stream is lost (default: reconnect every 2 s)")
    ap.add_argument("--status-every", type=float, default=0, help="append a line to status.csv every N s")
    ap.add_argument("--video-out", action="store_true")
    ap.add_argument("--panting-model", help="ONNX student from panting_train.py (fills the panting column)")
    ap.add_argument("--behaviour-model", help="ONNX student from behaviour_train.py (10 behaviours per bird)")
    ap.add_argument("--behaviour-flock", type=int, default=0,
                    help="also score up to N detected birds per sample (marked or not): flock_behaviour.csv")
    ap.add_argument("--save-windows", action="store_true",
                    help="save each bird's 8-crop window every sample to windows.npz (for labelling and fine-tuning)")
    ap.add_argument("--calibrate", action="store_true", help="print each box's colour scores")
    # Both tested on real footage (pilot_twin_markcheck.py --robust) and both made identity WORSE
    # (30 % correct vs 85 %): kept as options only. Use white light in the pen instead.
    ap.add_argument("--white-balance", action="store_true", help="grey-world white balance before scoring")
    ap.add_argument("--contrast", action="store_true", help="score back minus rim instead of the whole back")
    return ap.parse_args(argv)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    s = run(parse())
    print(json.dumps({k: v for k, v in s.items() if k != "per_bird"}, indent=1))
    for b, v in s["per_bird"].items():
        print(b, v)
