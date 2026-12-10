"""E7 - Time to danger: how far off is the house twin when it does not know the house exactly?

The edge's outlook (edge/spg/agent/outlook.py) tells the farmer, before anything fails, how many
minutes the birds would have if the fan, the heater or the mains failed now. It replays the house
model configured in config/farm.yaml from the measured T and RH, with the outside air from the
day's forecast. A real house is never the configured one, so this experiment asks the twin to
predict a DIFFERENT house:

  truth      the simulator's house (spg/sim/house.py) with five parameters each scaled by a random
             factor in [1 - E, 1 + E] (thermal mass, envelope losses, fan flow, infiltration,
             moisture buffer), and a real outside air that differs from the forecast (mean and
             swing off by N(0, 1.5 C)) and keeps moving during the failure (daily cosine)
  state      2 h of the truth house under a simple proportional fan control, so T and RH at the
             failure are realistic, then the failure at a random hour of a random day. A day where
             the birds are already in danger before the failure is drawn again
  twin       the configured house, the measured T / RH / fan at the failure, the forecast outside
             air at that hour, held constant: exactly what the edge knows

Measured per failure case, on the runs where the truth or the twin reaches danger within 2 h:
  agreement  both say danger / both say safe (a missed danger is the costly error)
  error      predicted - true minutes (negative = the twin warned early: the safe side)
  within     share of predictions within +-25 % or +-5 min of the truth

E = 0 (the configured house is the true one, only the outside air is wrong) separates the error
of the outside air from the error of the house parameters. SIM: no real house was measured.

    edge/.venv/Scripts/python experiments/e7_time_to_danger.py [--runs 300] [--quick]
"""
from __future__ import annotations

import argparse
import random
import statistics
import time

from common import RESULTS, load_cfg, save_json
from spg.agent.outlook import SCENARIOS, DangerTwin, outside_from_forecast, perturbed
from spg.climate import StressIndex
from spg.sim.house import House, Weather

OUT = RESULTS / "e7_time_to_danger"
PARAMS = ("mass_factor", "ua_w_per_k", "fan_max_flow_m3s", "infiltration_m3s", "moisture_buffer")
WARMUP_S = 2 * 3600.0


def control_fan(err: float, min_pct: float) -> float:
    """A plain proportional fan: minimum ventilation on the cold side, full at +4 C felt."""
    return max(min_pct, min(100.0, min_pct + (100.0 - min_pct) * err / 4.0))


def one_run(rng: random.Random, twin: DangerTwin, cfg, scenario: str, spread: float) -> dict:
    """A failure that starts with the birds out of danger (a day where they already suffer is drawn again)."""
    for _ in range(200):
        r = _one_run(rng, twin, cfg, scenario, spread)
        if r is not None:
            return r
    raise RuntimeError("no day keeps the birds out of danger before the failure")


def _one_run(rng: random.Random, twin: DangerTwin, cfg, scenario: str, spread: float) -> dict | None:
    curve, stress = cfg.age_curve, twin.stress
    age = rng.uniform(1.0, 35.0)
    tgt = curve.at(age)
    # the day: forecast (what the edge knows) and the real air (what happens)
    t_mean, t_amp = rng.uniform(6.0, 30.0), rng.uniform(3.0, 8.0)
    rh_mean = rng.uniform(45.0, 80.0)
    fc_min, fc_max = t_mean - t_amp, t_mean + t_amp
    real = Weather(t_mean + rng.gauss(0, 1.5), max(1.0, t_amp + rng.gauss(0, 1.5)), rh_mean, 15.0)
    fail_hour = rng.uniform(0.0, 24.0)
    truth_p = perturbed(twin.house, {k: rng.uniform(1 - spread, 1 + spread) for k in PARAMS})

    # 2 h of normal life before the failure: realistic T, RH and fan
    start_hour = (fail_hour - WARMUP_S / 3600.0) % 24
    t0, _ = real.at(start_hour, 0.0)
    h = House(truth_p, max(t0, tgt.target_c - 2.0), rh_mean)
    fan, step = tgt.min_vent_pct, twin.step_s
    t = 0.0
    while t < WARMUP_S:
        hod = (start_hour + t / 3600.0) % 24
        t_out, rh_out = real.at(hod, 0.0)
        err = stress.error(h.t, h.rh, tgt.target_c)[1]
        fan = control_fan(err, tgt.min_vent_pct)
        h.step(step, fan_cmd_pct=fan, mains_ok=True, fan_failed=False, heater_failed=False, t_out=t_out,
               rh_out=rh_out, age_days=age, n_birds=twin.n_birds, target_c=tgt.target_c)
        t += step
    t_air, rh = h.t, h.rh
    err0 = stress.error(t_air, rh, tgt.target_c)[1]
    if err0 >= twin.heat_margin or err0 <= -twin.cold_margin:
        return None                     # already in danger before anything failed: not a prediction case

    # the twin's prediction: the configured house, the forecast air, held
    fc_out = outside_from_forecast(fc_min, fc_max, fail_hour)
    pred = twin.run(scenario, t_air=t_air, rh=rh, fan_pct=fan, age_days=age, t_out=fc_out,
                    rh_out=twin.rh_outside(t_air, rh, fan, age, fc_out))

    # the truth: the same house goes on, with the failure and the real, moving air
    f = SCENARIOS[scenario]
    true_min, kind, t = None, None, 0.0
    while t <= twin.horizon_s:
        err = stress.error(h.t, h.rh, tgt.target_c)[1]
        k = "heat" if err >= twin.heat_margin else "cold" if err <= -twin.cold_margin else None
        if k:
            true_min, kind = t / 60.0, k
            break
        hod = (fail_hour + t / 3600.0) % 24
        t_out, rh_out = real.at(hod, 0.0)
        h.step(step, fan_cmd_pct=fan, t_out=t_out, rh_out=rh_out, age_days=age, n_birds=twin.n_birds,
               target_c=tgt.target_c, **f)
        t += step
    return {"scenario": scenario, "age": round(age, 1), "fail_hour": round(fail_hour, 2),
            "t_air": round(t_air, 2), "rh": round(rh, 1), "fan": round(fan, 1), "forecast_out": round(fc_out, 2),
            "pred_min": pred.minutes, "pred_kind": pred.kind, "true_min": true_min, "true_kind": kind}


def score(runs: list[dict]) -> dict:
    both = [r for r in runs if r["pred_min"] is not None and r["true_min"] is not None]
    missed = [r for r in runs if r["pred_min"] is None and r["true_min"] is not None]
    false = [r for r in runs if r["pred_min"] is not None and r["true_min"] is None]
    safe = [r for r in runs if r["pred_min"] is None and r["true_min"] is None]
    future = both
    err = [r["pred_min"] - r["true_min"] for r in future]
    within = [abs(e) <= max(5.0, 0.25 * r["true_min"]) for e, r in zip(err, future)]
    kinds_ok = sum(r["pred_kind"] == r["true_kind"] for r in both)
    return {
        "runs": len(runs), "danger_both": len(both), "safe_both": len(safe),
        "missed_danger": len(missed), "false_danger": len(false),
        "agreement_pct": round(100 * (len(both) + len(safe)) / len(runs), 1) if runs else None,
        "danger_caught_pct": round(100 * len(both) / (len(both) + len(missed)), 1) if both or missed else None,
        "kind_right_pct": round(100 * kinds_ok / len(both), 1) if both else None,
        "n_timed": len(future),
        "abs_error_min_median": round(statistics.median(abs(e) for e in err), 1) if err else None,
        "abs_error_min_p90": round(sorted(abs(e) for e in err)[int(0.9 * (len(err) - 1))], 1) if err else None,
        "within_25pct_or_5min_pct": round(100 * sum(within) / len(within), 1) if within else None,
        "early_or_on_time_pct": round(100 * sum(e <= 0.5 for e in err) / len(err), 1) if err else None,
        "true_min_median": round(statistics.median(r["true_min"] for r in future), 1) if future else None,
        "missed_examples": missed[:3],
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=300, help="per failure case and parameter spread")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args(argv)
    n = 40 if a.quick else a.runs
    cfg = load_cfg()
    twin = DangerTwin.from_config(cfg, 1, StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct))
    t0 = time.time()
    out = {"label": "SIM vs SIM with a wrong house (no real house measured)", "experiment": "E7 time to danger",
           "house": "config/farm.yaml zone 1 (pilot pen)", "runs_per_cell": n, "horizon_min": twin.horizon_s / 60,
           "danger": {"heat_margin_c": twin.heat_margin, "cold_margin_c": twin.cold_margin}, "results": {}}
    for spread in (0.0, 0.3):
        for scen in ("fan_fails", "heater_fails", "power_cut"):
            rng = random.Random(f"{a.seed}-{scen}-{spread}")
            runs = [one_run(rng, twin, cfg, scen, spread) for _ in range(n)]
            out["results"][f"{scen}@{int(spread * 100)}%"] = score(runs)
            print(f"{scen:13s} house error +-{int(spread * 100):2d} %: {out['results'][f'{scen}@{int(spread * 100)}%']}")
    out["elapsed_s"] = round(time.time() - t0, 1)
    OUT.mkdir(parents=True, exist_ok=True)
    save_json(out, OUT / "e7_results.json")
    print("saved", OUT / "e7_results.json")


if __name__ == "__main__":
    main()
