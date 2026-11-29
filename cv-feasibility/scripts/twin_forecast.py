"""Forecast: will this bird start sustained panting in the next 15 minutes? (urgent.md plan A, days 8-11)

Input: one or more timeline.csv files from pilot_twin.py (one row per bird per second, with a panting
score once the student model is plugged in) and, when the pilot has them, reviewer labels.

Label (per bird, per minute t, for birds NOT panting at t):
    1 if a sustained panting episode (>= --episode-min minutes of panting) starts in (t, t + horizon]
  The panting signal is the reviewers' labels (--labels CSV: bird,start,end) when given. Without them,
  the model's own score is used (score >= --score-threshold) and every result is marked PROXY: it then
  measures how well the forecast anticipates the panting model, not real birds.

Features, all computed from data before t only:
  climate     felt-temperature error vs the age target (edge/spg climate code, T and RH), its 15-min
              slope, RH
  flock       share of the other birds panting and moving over the last 5 min
  individual  this bird's panting score (5 and 30 min), moving share (30 min), time since drinking,
              distance to its nearest flock-mate, and its own past panting episodes
Three nested feature sets are compared on the same held-out windows: climate, + flock, + individual.

Split: by DAY. The last --test-days days are the test set, the day before is validation (Platt
calibration and the alert threshold for --alert-budget false alerts per bird-day), the rest trains.

    python cv-feasibility/scripts/twin_forecast.py --timelines results/pilot_twin/day*/timeline.csv \
        --placement-date 2026-11-16 [--labels labels.csv]
    python cv-feasibility/scripts/twin_forecast.py --synthetic        # pipeline check on generated data
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = ROOT.parent
OUT = ROOT / "results" / "twin_forecast"

FEATURE_SETS = {
    "climate": ["err", "err_slope15", "rh"],
    "climate+flock": ["err", "err_slope15", "rh", "flock_pant5", "flock_move5"],
    "climate+flock+individual": ["err", "err_slope15", "rh", "flock_pant5", "flock_move5",
                                 "pant5", "pant30", "move30", "since_drank_min", "nn_rel", "past_episodes"],
}


# ----------------------------------------------------------------------------- loading
def load_timelines(paths: list[str]):
    import pandas as pd
    frames = [pd.read_csv(p) for p in paths]
    df = pd.concat(frames, ignore_index=True)
    df = df.sort_values(["bird", "t"]).reset_index(drop=True)
    return df


def felt_error(df, placement_date: str):
    """Felt-temperature error (degC-equivalent) with the edge's own StressIndex and age curve."""
    sys.path.insert(0, str(REPO / "edge"))
    from spg.climate import StressIndex
    from spg.config import Config
    cfg = Config.load()
    stress = StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct)
    p0 = datetime.fromisoformat(placement_date).replace(tzinfo=timezone.utc).timestamp()
    out = np.full(len(df), np.nan)
    for i, (t, tc, rh) in enumerate(zip(df.t.to_numpy(), df.t_c.to_numpy(), df.rh_pct.to_numpy())):
        if np.isfinite(tc) and np.isfinite(rh):
            out[i] = stress.error(tc, rh, cfg.age_curve.at((t - p0) / 86400.0).target_c)[1]
    return out


def panting_flags(df, labels_csv: str | None, score_threshold: float):
    """Per row: is the bird panting? From reviewer labels if given, else from the model score."""
    if labels_csv:
        import pandas as pd
        lab = pd.read_csv(labels_csv)
        flag = np.zeros(len(df), bool)
        for _, r in lab.iterrows():
            s = _ts(r["start"])
            e = _ts(r["end"])
            flag |= (df.bird.to_numpy() == r["bird"]) & (df.t.to_numpy() >= s) & (df.t.to_numpy() <= e)
        return flag, "reviewer labels"
    return (df.panting.fillna(0).to_numpy() >= score_threshold), "PROXY: model score"


def _ts(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()


# ----------------------------------------------------------------------------- per-minute table
def minute_table(df, err, pant, horizon_min: int, episode_min: int):
    """One row per bird per minute with past-only features and the future-onset label."""
    import pandas as pd
    d = df.assign(err=err, pant=pant.astype(float), moving=(df.state == "moving").astype(float),
                  minute=(df.t // 60).astype(int))
    m = d.groupby(["bird", "minute"]).agg(t=("t", "min"), err=("err", "mean"), rh=("rh_pct", "mean"),
                                          pant=("pant", "mean"), moving=("moving", "mean"),
                                          since_drank=("since_drank_s", "last"), nn=("nn_px", "mean"),
                                          visible=("visible", "mean")).reset_index()
    m["panting_now"] = m.pant >= 0.5
    rows = []
    for bird, g in m.groupby("bird"):
        g = g.sort_values("minute").reset_index(drop=True)
        mins = g.minute.to_numpy()
        pnow = g.panting_now.to_numpy()
        # episode starts: first minute of a run of >= episode_min panting minutes
        starts = []
        run = 0
        for i in range(len(g)):
            run = run + 1 if pnow[i] and (i == 0 or mins[i] - mins[i - 1] == 1) else (1 if pnow[i] else 0)
            if run == episode_min:
                starts.append(mins[i - episode_min + 1])
        starts = np.array(starts)
        for i in range(len(g)):
            if pnow[i]:
                continue                                   # already panting: not a forecast case
            past = g.iloc[max(0, i - 30):i + 1]
            past5 = g.iloc[max(0, i - 5):i + 1]
            past15 = g.iloc[max(0, i - 15):i + 1]
            slope = (np.polyfit(past15.minute, past15.err, 1)[0] * 15
                     if len(past15) >= 5 and past15.err.notna().all() else np.nan)
            fut = starts[(starts > mins[i]) & (starts <= mins[i] + horizon_min)] if len(starts) else []
            rows.append({"bird": bird, "minute": mins[i], "t": g.t[i], "err": g.err[i], "err_slope15": slope,
                         "rh": g.rh[i], "pant5": past5.pant.mean(), "pant30": past.pant.mean(),
                         "move30": past.moving.mean(),
                         "since_drank_min": (g.since_drank[i] / 60.0) if np.isfinite(g.since_drank[i]) else 120.0,
                         "nn": g.nn[i], "past_episodes": int((starts < mins[i]).sum()) if len(starts) else 0,
                         "y": int(len(fut) > 0)})
    tab = pd.DataFrame(rows)
    # flock context: the other birds at the same minute (past 5 min)
    fl = m.groupby("minute").agg(fp=("pant", "mean"), fm=("moving", "mean")).rolling(5, min_periods=1).mean()
    tab["flock_pant5"] = tab.minute.map(fl.fp)
    tab["flock_move5"] = tab.minute.map(fl.fm)
    nn_med = tab.groupby("minute").nn.transform("median")
    tab["nn_rel"] = tab.nn / nn_med.replace(0, np.nan)
    tab["day"] = (tab.t // 86400).astype(int)
    return tab


# ----------------------------------------------------------------------------- models
def fit_eval(tab, feats, test_days, alert_budget, horizon=15):
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import average_precision_score, brier_score_loss
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.impute import SimpleImputer

    days = sorted(tab.day.unique())
    if len(days) < test_days + 2:
        raise SystemExit(f"need at least {test_days + 2} days, have {len(days)}")
    te_days, va_day = days[-test_days:], days[-test_days - 1]
    tr = tab[tab.day < va_day]
    va = tab[tab.day == va_day]
    te = tab[tab.day.isin(te_days)]
    out = {}
    for name, model in (("logistic", make_pipeline(SimpleImputer(), StandardScaler(),
                                                    LogisticRegression(max_iter=2000, class_weight="balanced"))),
                        ("boosted_trees", HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05,
                                                                         max_iter=200, class_weight="balanced"))):
        if tr.y.sum() < 5:
            out[name] = {"error": "fewer than 5 positive minutes in training"}
            continue
        model.fit(tr[feats], tr.y)
        # Platt calibration on the validation day
        zv = _logit(model.predict_proba(va[feats])[:, 1])
        cal = LogisticRegression().fit(zv.reshape(-1, 1), va.y) if 0 < va.y.sum() < len(va) else None
        pt = model.predict_proba(te[feats])[:, 1]
        if cal is not None:
            pt = cal.predict_proba(_logit(pt).reshape(-1, 1))[:, 1]
            pv = cal.predict_proba(zv.reshape(-1, 1))[:, 1]
        else:
            pv = model.predict_proba(va[feats])[:, 1]
        thr = _budget_threshold(va, pv, alert_budget, horizon)
        out[name] = {"test_ap": round(float(average_precision_score(te.y, pt)), 4) if te.y.sum() else None,
                     "test_brier": round(float(brier_score_loss(te.y, pt)), 4),
                     "base_rate": round(float(te.y.mean()), 4), "threshold": round(thr, 4),
                     **_episode_metrics(te, pt, thr, horizon)}
    return out, {"train_days": len(days) - test_days - 1, "val_day": int(va_day), "test_days": len(te_days),
                 "train_minutes": int(len(tr)), "test_minutes": int(len(te)), "test_positive_minutes": int(te.y.sum())}


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _budget_threshold(va, pv, budget_per_bird_day, horizon):
    """Lowest threshold whose FALSE alerts on the validation day stay within the budget."""
    birds_days = max(1, va.groupby(["bird", "day"]).ngroups)
    for thr in np.unique(np.round(np.sort(pv), 4)):
        if _score_alerts(va, pv, thr, horizon)["false_alerts"] / birds_days <= budget_per_bird_day:
            return float(thr)
    return 1.0


def _onsets(g, horizon):
    """Onset minutes of one bird, recovered from the label: y == 1 on the minutes whose next
    `horizon` minutes contain an onset, so each block of y == 1 ends the minute before an onset."""
    y = g.y.to_numpy().astype(bool)
    mins = g.minute.to_numpy()
    ends = np.flatnonzero(y & ~np.r_[y[1:], False])
    return mins[ends] + 1


def _score_alerts(tab, p, thr, horizon):
    """An alert fires when p crosses thr, and again every `horizon` minutes while it stays above
    (a reminder is a new notification). An alert is true if an onset follows within `horizon`
    minutes; an onset is caught if an alert fired in the `horizon` minutes before it."""
    true_a = false_a = caught = total = 0
    leads = []
    for _, g in tab.assign(p=p).groupby("bird"):
        g = g.sort_values("minute")
        mins, on = g.minute.to_numpy(), (g.p >= thr).to_numpy()
        alerts, last, prev_on = [], None, False
        for m, o in zip(mins, on):
            if o and (not prev_on or m - last >= horizon):
                alerts.append(m)
                last = m
            prev_on = bool(o)
        onsets = _onsets(g, horizon)
        for m in alerts:
            if ((onsets > m) & (onsets <= m + horizon)).any():
                true_a += 1
            else:
                false_a += 1
        for o in onsets:
            before = [m for m in alerts if o - horizon <= m < o]
            total += 1
            if before:
                caught += 1
                leads.append(int(o - before[0]))
    return {"true_alerts": true_a, "false_alerts": false_a, "onsets": total, "caught": caught, "leads": leads}


def _episode_metrics(te, pt, thr, horizon=15):
    r = _score_alerts(te, pt, thr, horizon)
    bird_days = max(1, te.groupby(["bird", "day"]).ngroups)
    n = r["true_alerts"] + r["false_alerts"]
    return {"onsets": r["onsets"], "onsets_caught": r["caught"],
            "onset_recall": round(r["caught"] / r["onsets"], 3) if r["onsets"] else None,
            "alert_precision": round(r["true_alerts"] / n, 3) if n else None,
            "median_lead_min": float(np.median(r["leads"])) if r["leads"] else None,
            "false_alerts_per_bird_day": round(r["false_alerts"] / bird_days, 2)}


# ----------------------------------------------------------------------------- synthetic days
def synthetic(days=8, birds=("red", "yellow", "green", "blue", "purple"), seed=3):
    """Generated pilot days to exercise the pipeline. Each bird has its own heat sensitivity: the
    individual features should help, by construction. SYNTHETIC: says nothing about real birds."""
    import pandas as pd
    rng = np.random.default_rng(seed)
    sens = {b: rng.uniform(-1.0, 1.0) for b in birds}
    t0 = datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp()
    rows = []
    for d in range(days):
        amp = rng.uniform(3, 6)
        pant_left = {b: 0 for b in birds}
        for s in range(0, 86400, 20):
            t = t0 + d * 86400 + s
            hour = s / 3600
            tc = 27 + amp * math.cos(2 * math.pi * (hour - 15) / 24) + rng.normal(0, 0.2)
            rh = 60 - 10 * math.cos(2 * math.pi * (hour - 15) / 24)
            for b in birds:
                if pant_left[b] > 0:
                    pant_left[b] -= 20
                    pant = 1
                else:
                    hazard = 1 / (1 + math.exp(-(tc - 30.5 + 1.2 * sens[b] - 0.03 * (rh - 60))))
                    if rng.random() < hazard * 20 / 1800:
                        pant_left[b] = rng.integers(4, 15) * 60
                    pant = 0
                score = float(np.clip(0.85 * pant + rng.normal(0.08, 0.08), 0, 1))
                rows.append({"t": t, "bird": b, "visible": True, "state": "resting" if pant else
                             ("moving" if rng.random() < 0.1 else "resting"), "since_drank_s": rng.uniform(0, 3600),
                             "nn_px": rng.uniform(40, 120), "t_c": tc, "rh_pct": rh, "panting": score})
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--timelines", nargs="*", default=[])
    ap.add_argument("--labels", help="reviewer labels CSV: bird,start,end")
    ap.add_argument("--placement-date", default="2026-11-16")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--horizon-min", type=int, default=15)
    ap.add_argument("--episode-min", type=int, default=3, help="sustained panting = this many minutes in a row")
    ap.add_argument("--score-threshold", type=float, default=0.5)
    ap.add_argument("--test-days", type=int, default=2)
    ap.add_argument("--alert-budget", type=float, default=1.0, help="false alerts per bird per day")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    if a.synthetic:
        df = synthetic()
        source = "SYNTHETIC (generated days, built-in individual differences)"
        err = df.t_c.to_numpy() - 27.0           # synthetic: error against a fixed 27 C target
    else:
        if not a.timelines:
            raise SystemExit("give --timelines or --synthetic")
        df = load_timelines(a.timelines)
        source = "pilot timelines"
        err = felt_error(df, a.placement_date)
    pant, pant_source = panting_flags(df, a.labels, a.score_threshold)
    tab = minute_table(df, err, pant, a.horizon_min, a.episode_min)
    res = {"source": source, "panting_signal": pant_source, "horizon_min": a.horizon_min,
           "episode_min": a.episode_min, "alert_budget_per_bird_day": a.alert_budget, "feature_sets": {}}
    for name, feats in FEATURE_SETS.items():
        r, split = fit_eval(tab, feats, a.test_days, a.alert_budget, a.horizon_min)
        res["feature_sets"][name] = r
        res["split"] = split
        print(name, {m: {k: v for k, v in x.items() if k in ("test_ap", "onset_recall", "alert_precision",
                                                               "median_lead_min", "false_alerts_per_bird_day")} for m, x in r.items()})
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    name = "synthetic_check.json" if a.synthetic else "forecast_results.json"
    (out / name).write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("->", out / name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
