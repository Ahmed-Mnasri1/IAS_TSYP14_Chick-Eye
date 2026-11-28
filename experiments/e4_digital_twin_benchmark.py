"""E4 - Behavioural digital twin: does A_i(t) find the odd chicken without flagging the flock?

newideas.md section 3 (A_i = w1 M + w2 F + w3 L + w4 S). Two parts.

Part A, REAL DATA. MVBroTrack sample 1 (cv-feasibility/heldout/mvbrotrack): ground-plane positions
of 130 real broilers, 30 s at 24 fps, a normal afternoon (no sick bird annotated). We measure what
the naive "immobile for T seconds" rule would flag on healthy birds, and the motion statistics
used to calibrate Part B.

Part B, SEMI-SYNTHETIC. A 120 min flock (50 birds, 1 frame/s as on the Pi 4) whose rest / walk
statistics are fitted to Part A, with a 15 min synchronised flock rest, detector jitter, 5 % missed
detections and tracker id switches. Six birds become abnormal at a random time:
  lethargic   walks 20x less than its flock-mates
  isolated    goes to a corner, 2-4x the usual spacing, and stays
  posture     box elongated like a bird lying stretched / wing droop (random fixed orientation)
Detectors:
  N1 still > 30 s           (the rule in urgent.md that flagged 6 birds of 8)
  N2 still > 10 min
  T0 twin, legacy mode      (cv-feasibility/scripts/behavioral_digital_twin.py as it was)
  T1 twin, relative mode    (flock-relative locomotion, k-NN isolation, sustained 60 s, gap tolerance)
The synthetic anomalies are assumptions about what "acting strangely" looks like from above; the
part is a benchmark of the scoring logic, not a clinical validation.

    cv-feasibility/.venv/Scripts/python experiments/e4_digital_twin_benchmark.py [--quick]
"""
from __future__ import annotations

import argparse
import math
import random
import time

import numpy as np

from common import COLORS, ROOT, RESULTS, mpl, save_json, summary
from behavioral_digital_twin import BehavioralDigitalTwin

OUT = RESULTS / "e4_digital_twin"
GT = ROOT / "cv-feasibility" / "heldout" / "mvbrotrack" / "Multi-View-Tracking" / "sample_1" / "gt_groundplane_sample_1.txt"
PX_PER_CM = 1.5
STILL_CM = 5.0


# ----------------------------------------------------------------------------- part A (real)
def part_a() -> dict:
    d = np.loadtxt(GT, delimiter=",")
    frames = np.unique(d[:, 0])
    fps = len(frames) / 30.0
    ids = np.unique(d[:, 1])
    tracks = {}
    for i in ids:
        b = d[d[:, 1] == i]
        b = b[np.argsort(b[:, 0])]
        tracks[int(i)] = b[:, 2:4]
    out = {"birds": len(ids), "fps": round(fps, 2), "duration_s": 30.0,
           "pen_cm": [float(d[:, 2].min()), float(d[:, 2].max()), float(d[:, 3].min()), float(d[:, 3].max())]}
    flagged = {}
    for w_s in (5, 10, 15, 20, 30):
        n = int(round(w_s * fps))
        still = 0
        for xy in tracks.values():
            # still for the whole window = never left a 5 cm disc around the window's first point
            seg = xy[:n]
            still += bool(np.all(np.hypot(*(seg - seg[0]).T) < STILL_CM))
        flagged[f"{w_s}s"] = round(100.0 * still / len(tracks), 1)
    out["pct_healthy_birds_flagged_by_still_rule"] = flagged
    # 1 Hz speeds (what a 1 fps tracker would see)
    step = int(round(fps))
    sp = []
    for xy in tracks.values():
        s = xy[::step]
        sp.extend(np.hypot(*np.diff(s, axis=0).T).tolist())
    sp = np.array(sp)
    moving = sp[sp > 2.0]
    out["speed_1hz_cm_s"] = {"pct_seconds_moving_gt_2cm": round(100.0 * len(moving) / len(sp), 1),
                             "moving_median": round(float(np.median(moving)), 2),
                             "moving_p90": round(float(np.percentile(moving, 90)), 2),
                             "lognorm_mu": round(float(np.log(moving).mean()), 3),
                             "lognorm_sigma": round(float(np.log(moving).std()), 3)}
    # nearest-neighbour spacing
    last = np.array([xy[-1] for xy in tracks.values()])
    dd = np.hypot(last[:, None, 0] - last[None, :, 0], last[:, None, 1] - last[None, :, 1])
    np.fill_diagonal(dd, np.inf)
    out["nn_spacing_cm_median"] = round(float(np.median(dd.min(1))), 1)
    return out


# ----------------------------------------------------------------------------- part B (synthetic)
class Flock:
    def __init__(self, rng: random.Random, calib: dict, n: int = 50, n_bad: int = 6, minutes: int = 60,
                 switch_per_min: float = 0.0):
        self.rng, self.n, self.T = rng, n, minutes * 60
        # same stocking density as the real pen (130 birds on its floor), birds drawn to 3 resource
        # points (feeders / drinkers) like real broilers, so the spacing matches the real one
        rx0, rx1, ry0, ry1 = calib["pen_cm"]
        k = math.sqrt(n / calib["birds"])
        x0, y0 = rx0, ry0
        x1, y1 = rx0 + (rx1 - rx0) * k, ry0 + (ry1 - ry0) * k
        self.box = (x0, x1, y0, y1)
        self.res = [(x0 + (x1 - x0) * f, y0 + (y1 - y0) * g) for f, g in ((0.3, 0.5), (0.6, 0.35), (0.6, 0.7))]
        s = calib["speed_1hz_cm_s"]
        self.mu, self.sig = s["lognorm_mu"], s["lognorm_sigma"]
        f_act = s["pct_seconds_moving_gt_2cm"] / 100.0
        self.f_act = f_act
        self.mean_active = 40.0
        self.mean_rest = self.mean_active * (1 - f_act) / max(1e-3, f_act)
        self.switch_p = switch_per_min / 60.0
        r0 = rng.uniform(0.3, 0.7) * minutes * 60
        self.rest_window = (r0, r0 + 15 * 60)
        self.pos = [self._spot() for _ in range(n)]
        self.target = list(self.pos)
        self.active = [rng.random() < f_act for _ in range(n)]
        self.theta = [rng.uniform(0, math.pi) for _ in range(n)]
        self.track = list(range(1, n + 1))
        self.next_track = n + 1
        kinds = ["lethargic", "isolated", "posture"]
        self.bad = {}
        for j, b in enumerate(rng.sample(range(n), n_bad)):
            self.bad[b] = {"kind": kinds[j % 3], "onset": rng.uniform(15, 0.5 * minutes) * 60}
        corners = [(x0 + 30, y0 + 30), (x1 - 30, y0 + 30), (x0 + 30, y1 - 30), (x1 - 30, y1 - 30)]
        self.corner = {b: corners[k % 4] for k, b in enumerate(self.bad)}

    def _spot(self):
        rng = self.rng
        x0, x1, y0, y1 = self.box
        if rng.random() < 0.8:
            cx, cy = rng.choice(self.res)
            x, y = rng.gauss(cx, 45.0), rng.gauss(cy, 45.0)
        else:
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        return (min(x1, max(x0, x)), min(y1, max(y0, y)))

    def nn_median(self):
        p = np.array(self.pos)
        d = np.hypot(p[:, None, 0] - p[None, :, 0], p[:, None, 1] - p[None, :, 1])
        np.fill_diagonal(d, np.inf)
        return float(np.median(d.min(1)))

    def step(self, t: float):
        rng = self.rng
        x0, x1, y0, y1 = self.box
        flock_rest = self.rest_window[0] <= t < self.rest_window[1]
        dets, truth = [], []
        for i in range(self.n):
            bad = self.bad.get(i)
            sick = bad is not None and t >= bad["onset"]
            p_wake = 1.0 / self.mean_rest
            if flock_rest:
                p_wake *= 0.03
            if sick and bad["kind"] == "lethargic":
                p_wake *= 0.05
            if self.active[i]:
                if rng.random() < 1.0 / self.mean_active or flock_rest:
                    self.active[i] = False
            elif rng.random() < p_wake:
                self.active[i] = True
                self.target[i] = self._spot()
            x, y = self.pos[i]
            if sick and bad["kind"] == "isolated":
                tx, ty = self.corner[i]
                d = math.hypot(tx - x, ty - y)
                if d > 5:
                    v = min(d, math.exp(self.mu + self.sig * rng.gauss(0, 1)) + 3)
                    x, y = x + v * (tx - x) / d, y + v * (ty - y) / d
                else:
                    x, y = x + rng.gauss(0, 0.5), y + rng.gauss(0, 0.5)
            elif self.active[i]:
                tx, ty = self.target[i]
                d = math.hypot(tx - x, ty - y)
                v = min(d, math.exp(self.mu + self.sig * rng.gauss(0, 1)))
                if d > 1:
                    x, y = x + v * (tx - x) / d, y + v * (ty - y) / d
                    self.theta[i] = math.atan2(ty - y, tx - x)
            self.pos[i] = (min(x1, max(x0, x)), min(y1, max(y0, y)))
            if rng.random() < self.switch_p:
                self.track[i] = self.next_track
                self.next_track += 1
            if rng.random() < 0.05:            # missed detection
                continue
            a, b = (26.0, 10.0) if sick and bad["kind"] == "posture" else (20.0, 12.5)
            th = self.theta[i]
            w = 2 * math.sqrt((a * math.cos(th)) ** 2 + (b * math.sin(th)) ** 2) * PX_PER_CM
            h = 2 * math.sqrt((a * math.sin(th)) ** 2 + (b * math.cos(th)) ** 2) * PX_PER_CM
            cx = self.pos[i][0] * PX_PER_CM + rng.gauss(0, 2.0)
            cy = self.pos[i][1] * PX_PER_CM + rng.gauss(0, 2.0)
            dets.append({"box": [cx - w / 2, cy - h / 2, w, h], "track_id": self.track[i], "confidence": 0.9})
            truth.append(i)
        activity = sum(self.active) / self.n
        return dets, truth, activity


class StillRule:
    def __init__(self, still_s: float, cooldown_s: float = 3600.0):
        self.still_s, self.cool = still_s, cooldown_s
        self.anchor: dict[int, tuple[float, float, float]] = {}
        self.last_alert: dict[int, float] = {}

    def update(self, dets, now):
        out = []
        for d in dets:
            x, y, w, h = d["box"]
            c = (x + w / 2, y + h / 2)
            tid = d["track_id"]
            a = self.anchor.get(tid)
            if a is None or math.hypot(c[0] - a[0], c[1] - a[1]) > STILL_CM * PX_PER_CM:
                self.anchor[tid] = (c[0], c[1], now)
                continue
            if now - a[2] >= self.still_s and now - self.last_alert.get(tid, -1e9) >= self.cool:
                self.last_alert[tid] = now
                out.append({"track_id": tid, "type": "inactive"})
        return out


# Operating point chosen on DEVELOPMENT seeds 101-102 (a small grid over isolation range,
# component threshold and sustain time); every number reported comes from TEST seeds 111-115.
T1_PARAMS = {"mode": "relative", "gap_tolerance_s": 10.0, "window_s": 1200.0, "component_threshold": 0.85,
             "sustain_s": 60.0, "isolation_ratio_range": (2.0, 4.0)}
SWEEP = (0.7, 0.75, 0.8, 0.85, 0.9, 0.95)


def run_detector(name: str, seed: int, calib: dict, switch: float, minutes: int, t1_params: dict | None = None) -> dict:
    rng = random.Random(seed)
    fl = Flock(rng, calib, minutes=minutes, switch_per_min=switch)
    if name == "N1 still>30s":
        det = StillRule(30.0)
    elif name == "N2 still>10min":
        det = StillRule(600.0)
    elif name == "T0 twin legacy":
        det = BehavioralDigitalTwin()
    else:
        det = BehavioralDigitalTwin(**(t1_params or T1_PARAMS))
    alerts = []
    act_ema = None
    nn = []
    for t in range(fl.T):
        dets, truth, act = fl.step(float(t))
        # zone activity as the camera's optical-flow index would report it: 1.0 = the flock's
        # usual activity (calibrated on the real pen), ~0 during a collective rest
        act_n = min(1.0, act / fl.f_act)
        act_ema = act_n if act_ema is None else 0.95 * act_ema + 0.05 * act_n
        tid2bird = {d["track_id"]: b for d, b in zip(dets, truth)}
        if t % 600 == 0:
            nn.append(fl.nn_median())
        if isinstance(det, BehavioralDigitalTwin):
            al = det.update(dets, [1600, 800], zone_activity=act_ema, now=float(t))
        else:
            al = det.update(dets, float(t))
        for a in al:
            alerts.append((t, tid2bird.get(a["track_id"]), a["type"]))
    tp_alerts = fp_alerts = 0
    first: dict[int, float] = {}
    for t, b, _ in alerts:
        bad = fl.bad.get(b)
        if bad and t >= bad["onset"]:
            tp_alerts += 1
            first.setdefault(b, t - bad["onset"])
        else:
            fp_alerts += 1
    by_kind = {}
    for b, info in fl.bad.items():
        by_kind.setdefault(info["kind"], []).append(b in first)
    bird_h = fl.n * fl.T / 3600.0
    return {"tp_alerts": tp_alerts, "fp_alerts": fp_alerts, "found": len(first), "bad": len(fl.bad),
            "latency_s": list(first.values()), "by_kind": by_kind,
            "fp_per_100_bird_h": 100.0 * fp_alerts / bird_h, "nn_cm": float(np.median(nn))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.time()
    calib = part_a()
    print("part A:", calib, flush=True)
    seeds = (1, 2) if a.quick else (11, 12, 13, 14, 15)
    minutes = 60 if a.quick else 120
    detectors = ("N1 still>30s", "N2 still>10min", "T0 twin legacy", "T1 twin relative")
    switches = (0.0, 0.2, 1.0, 4.0)
    res = {}
    for sw in switches:
        for dname in detectors:
            if sw > 0 and dname.startswith("N"):
                continue
            rs = [run_detector(dname, 100 + s, calib, sw, minutes) for s in seeds]
            bad = sum(r["bad"] for r in rs)
            found = sum(r["found"] for r in rs)
            tp, fp = sum(r["tp_alerts"] for r in rs), sum(r["fp_alerts"] for r in rs)
            kinds = {}
            for r in rs:
                for k, v in r["by_kind"].items():
                    kinds.setdefault(k, []).extend(v)
            prec = tp / (tp + fp) if tp + fp else None
            rec = found / bad
            res[f"{dname} | switch {sw}/min"] = {
                "detector": dname, "id_switch_per_bird_per_min": sw,
                "recall_birds": round(rec, 3), "precision_alerts": None if prec is None else round(prec, 3),
                "f1": None if not prec or not rec else round(2 * prec * rec / (prec + rec), 3),
                "false_alerts_per_100_bird_h": round(sum(r["fp_per_100_bird_h"] for r in rs) / len(rs), 2),
                "latency_s": summary([x for r in rs for x in r["latency_s"]]),
                "recall_by_kind": {k: round(sum(v) / len(v), 2) for k, v in kinds.items()},
                "synthetic_nn_spacing_cm": round(sum(r["nn_cm"] for r in rs) / len(rs), 1)}
            x = res[f"{dname} | switch {sw}/min"]
            print(f"{dname:18s} sw {sw:3.1f}: recall {x['recall_birds']:.2f} precision {x['precision_alerts']} "
                  f"FP/100bh {x['false_alerts_per_100_bird_h']:.1f} by kind {x['recall_by_kind']} nn {x['synthetic_nn_spacing_cm']} "
                  f"({time.time() - t0:.0f} s)", flush=True)
    sweep = []
    for thr in SWEEP:
        rs = [run_detector("T1 twin relative", 100 + s, calib, 0.0, minutes, {**T1_PARAMS, "component_threshold": thr})
              for s in seeds]
        tp, fp = sum(r["tp_alerts"] for r in rs), sum(r["fp_alerts"] for r in rs)
        sweep.append({"component_threshold": thr, "recall_birds": round(sum(r["found"] for r in rs)
                                                                         / sum(r["bad"] for r in rs), 3),
                      "precision_alerts": round(tp / (tp + fp), 3) if tp + fp else None,
                      "false_alerts_per_100_bird_h": round(sum(r["fp_per_100_bird_h"] for r in rs) / len(rs), 2)})
        print("sweep", sweep[-1], flush=True)
    out = {"label": "PART A REAL (MVBroTrack GT) + PART B SEMI-SYNTHETIC", "experiment": "E4 digital twin benchmark",
           "part_a_real": calib, "part_b": {"birds": 50, "abnormal_birds": 6, "minutes": minutes, "fps": 1,
                                            "seeds": list(seeds), "missed_detection_rate": 0.05,
                                            "flock_rest_min": 15, "t1_params": T1_PARAMS,
                                            "dev_seeds": [101, 102], "results": res,
                                            "t1_threshold_sweep": sweep}}
    save_json(out, OUT / "e4_results.json")

    plt = mpl()
    fig, axes = plt.subplots(1, 4, figsize=(16, 3.6))
    fl = calib["pct_healthy_birds_flagged_by_still_rule"]
    axes[0].bar(list(fl), list(fl.values()), color=COLORS["bad"])
    axes[0].set_ylabel("healthy birds flagged (%)")
    axes[0].set_xlabel("'immobile' window")
    axes[0].set_title("REAL: 130 healthy broilers (MVBroTrack)\nflagged by 'still < 5 cm for T'", fontsize=8)
    base = [res[f"{d} | switch 0.0/min"] for d in detectors]
    xs = range(len(detectors))
    axes[1].bar([x - 0.2 for x in xs], [b["recall_birds"] * 100 for b in base], 0.4, color=COLORS["spg"],
                label="abnormal birds found (%)")
    axes[1].bar([x + 0.2 for x in xs], [min(100, b["false_alerts_per_100_bird_h"]) for b in base], 0.4,
                color=COLORS["farm"], label="false alerts / 100 bird-h (cap 100)")
    axes[1].set_xticks(list(xs))
    axes[1].set_xticklabels([d.split(" ", 1)[0] for d in detectors])
    axes[1].legend(frameon=False, fontsize=7)
    axes[1].set_title("SEMI-SYNTHETIC: recall vs false alerts (no id switches)", fontsize=8)
    for d, c in (("T0 twin legacy", COLORS["staged"]), ("T1 twin relative", COLORS["spg"])):
        axes[2].plot(switches, [res[f"{d} | switch {s}/min"]["recall_birds"] * 100 for s in switches], "o-",
                     color=c, label=d)
    axes[2].set_xscale("symlog", linthresh=0.2)
    axes[2].set_xlabel("tracker id switches per bird per minute")
    axes[2].set_ylabel("abnormal birds found (%)")
    axes[2].axvline(3.8, color=COLORS["bad"], ls="--", lw=1)
    axes[2].text(3.8, 0.05, "measured on 4-cam\nfusion (1.9 / 30 s) ", fontsize=7, color=COLORS["bad"],
                 transform=axes[2].get_xaxis_transform(), ha="right")
    axes[2].legend(frameon=False, fontsize=7)
    axes[2].set_title("robustness to tracker id switches", fontsize=8)
    axes[3].plot([x["false_alerts_per_100_bird_h"] for x in sweep], [x["recall_birds"] * 100 for x in sweep], "o-",
                 color=COLORS["spg"])
    for x in sweep:
        axes[3].annotate(f"{x['component_threshold']:.2f}", (x["false_alerts_per_100_bird_h"], x["recall_birds"] * 100),
                         fontsize=6, xytext=(3, 3), textcoords="offset points")
    axes[3].set_xlabel("false alerts per 100 bird-hours")
    axes[3].set_ylabel("abnormal birds found (%)")
    axes[3].set_title("T1 operating curve (component threshold)", fontsize=8)
    fig.savefig(OUT / "e4_digital_twin.png")
    plt.close(fig)
    print(f"-> {OUT} ({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
