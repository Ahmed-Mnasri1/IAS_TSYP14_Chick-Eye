"""E1 - Closed-loop verification: can the system tell that an actuation did NOT work?

newideas.md idea 1 ("an actuator action is never assumed to have worked"). SIMULATION.

The fault that matters is the one the tachometer cannot see: the fan motor spins at its commanded
speed, but the house gets less air (broken belt on a belt-drive fan with the tach on the motor,
shutter jammed, guard clogged with dust, door left open). We inject it at a random time of a
random spring/autumn day into a commercial-house section (1000 birds, common.commercial) and
measure who notices, and when:

  D0 manual rounds     a farmer walking the house every 2-6 h (newideas.md), analytic
  D1 tachometer        the ESP32 fan_stopped alarm (SPG L0, edge/spg/controller/safety.py)
  D2 climate alarm     the edge heat_stress / heat_emergency events (SPG L1 monitor)
  D3 behaviour CL      ClosedLoopVerifier (cv-feasibility/scripts/closed_loop_verification.py):
                       armed at every fan stage-up, expects the flock's heat-behaviour score to fall
                       within 10 min
  D4 house twin        physics residual: a second, deliberately MIS-calibrated copy of the house
                       model (+-15 % on every parameter) is driven by the measured fan command and
                       outdoor temperature over a 15 min moving horizon; a CUSUM on the residual
                       (measured - predicted) raises "ventilation not delivering".
D3 and D4 are calibrated on CALIBRATION seeds and scored on separate TEST seeds.

Caveat: in the simulator the flock's behaviour is an invented function of the felt-temperature
error (edge/spg/sim/birds.py), so D3 here tests the logic, not real birds.

    cv-feasibility/.venv/Scripts/python experiments/e1_closed_loop_faults.py [--quick]
"""
from __future__ import annotations

import argparse
import copy
import random
import logging
import time

from common import (ASSUMPTIONS, COLORS, RESULTS, add_airflow_degradation, commercial, load_cfg, make_sim,
                    mpl, parse_iso, record_vision, save_json, scenario, summary)
from closed_loop_verification import ClosedLoopVerifier, VerificationStatus
from spg.sim.house import House, HouseParams

OUT = RESULTS / "e1_closed_loop"
logging.getLogger("closed_loop_verification").setLevel(logging.CRITICAL)
SEVERITIES = {"belt_snap (flow x0.05)": 0.05, "severe (flow x0.25)": 0.25, "partial (flow x0.5)": 0.5}
FAULT_LEN_H = 3.0
HORIZON_S = 900.0          # twin prediction horizon
HORIZON_EVERY_S = 300.0    # a new horizon every 5 min
PARAM_ERR = 0.15           # twin parameter mis-calibration


def random_day(rng: random.Random) -> dict:
    return {"t_mean": rng.uniform(14.0, 20.0), "t_amp": rng.uniform(5.0, 7.0),
            "rh_mean": rng.uniform(50.0, 70.0), "rh_amp": rng.uniform(10.0, 20.0), "t_peak_hour": 15}


def build(seed: int, weather: dict, fault: tuple[float, float] | None, cfg):
    sc = commercial(scenario("fan_failure"))
    sc.update(seed=seed, faults=[], duration_h=20.0, weather=weather, probes=["t_out"])
    sc["farmer"] = {"ack_after_s": None, "verdict": None, "delivery_latency_s": 3}
    sim = make_sim(sc, cfg)
    if fault:
        add_airflow_degradation(sim, fault[0], fault[0] + FAULT_LEN_H, fault[1])
    vis = record_vision(sim)
    return sim, vis


# ----------------------------------------------------------------------------- D3 behaviour CL
def heat_behaviour(v: dict) -> float | None:
    if v.get("status") != "ok" or v.get("panting_score") is None:
        return None
    act = v.get("activity_index") or 0.0
    return 0.5 * v["panting_score"] + 0.3 * (v.get("at_walls_ratio") or 0.0) + 0.2 * (1.0 - act)


def behaviour_cl(r, vis: list[dict], start: float, timeout_s: float = 600.0, drop: float = 0.05) -> list[float]:
    """Run ClosedLoopVerifier causally over the run. Returns alarm times (run seconds)."""
    ver = ClosedLoopVerifier(crt_target_s=480.0, max_timeout_s=timeout_s, consecutive_confirmations=2)
    stage_ups = [(parse_iso(d["ts"]) - start, d) for d in r.decisions if d["changed"]]
    prev_stage, si, alarms = 0, 0, []
    for v in vis:
        t = v["t"] - start
        b = heat_behaviour(v)
        while si < len(stage_ups) and stage_ups[si][0] <= t:
            ts, d = stage_ups[si]
            si += 1
            if d["stage"] > prev_stage and b is not None and ver.active_event is None:
                ver.on_actuation(d["id"], prev_stage, d["stage"], ts, target_metric="heat_behaviour",
                                 recovery_threshold=max(0.30, b - drop))
            prev_stage = d["stage"]
        if b is None:
            continue
        out = ver.update({"heat_behaviour": b}, t)
        if out and out.get("severity") == "CRITICAL":
            alarms.append(t)
    return alarms


# ----------------------------------------------------------------------------- D4 house twin
def perturbed_params(base: HouseParams, rng: random.Random) -> HouseParams:
    f = lambda: 1.0 + rng.uniform(-PARAM_ERR, PARAM_ERR)  # noqa: E731
    return HouseParams(**{**base.__dict__, "volume_m3": base.volume_m3 * f(), "mass_factor": base.mass_factor * f(),
                          "ua_w_per_k": base.ua_w_per_k * f(), "fan_max_flow_m3s": base.fan_max_flow_m3s * f(),
                          "infiltration_m3s": base.infiltration_m3s * f(),
                          "bird_heat_w": [[a, b * f()] for a, b in base.bird_heat_w]})


def twin_residuals(r, sim, params: HouseParams, start: float) -> list[tuple[float, float]]:
    """(run_s at horizon end, measured - predicted T) for overlapping 15 min horizons."""
    tel = r.telemetry
    dt = 10.0
    times = [parse_iso(t["ts"]) - start for t in tel]
    out = []
    n_h = int(HORIZON_S / dt)
    stride = int(HORIZON_EVERY_S / dt)
    for i0 in range(0, len(tel) - n_h, stride):
        t0 = tel[i0]
        if t0["t_air_c"] is None or t0.get("t_out_c") is None:
            continue
        h = House(params, t0["t_air_c"], t0["rh_pct"])
        h.heater_on = False
        for k in range(i0, i0 + n_h):
            tk = tel[k]
            for _ in range(2):        # 2 x 5 s sub-steps per 10 s sample
                h.step(5.0, fan_cmd_pct=tk["fan_pct"], mains_ok=True, fan_failed=False, heater_failed=False,
                       t_out=tk["t_out_c"], rh_out=60.0, age_days=tk["age_days"], n_birds=sim.n_birds,
                       target_c=tk["target_c"])
        meas = tel[i0 + n_h]["t_air_c"]
        if meas is not None:
            out.append((times[i0 + n_h], meas - h.t))
    return out


def cusum_alarms(res: list[tuple[float, float]], k: float, h: float) -> list[float]:
    s, alarms, armed = 0.0, [], True
    for t, r in res:
        s = max(0.0, s + r - k)
        if s > h and armed:
            alarms.append(t)
            armed = False
        elif s == 0.0:
            armed = True
    return alarms


# ----------------------------------------------------------------------------- campaign
def run_one(seed: int, weather: dict, fault, cfg, twin_seed: int) -> dict:
    sim, vis = build(seed, weather, fault, cfg)
    # the twin's parameters: the NOMINAL house (before any fault), mis-calibrated on purpose
    params = perturbed_params(HouseParams(**copy.deepcopy(sim.house.p.__dict__)), random.Random(twin_seed))
    r = sim.run()
    start = sim.start
    ev = list(r.events.values())

    def first(types):
        return sorted(parse_iso(e["detected_at"]) - start for e in ev if e["type"] in types)

    return {"seed": seed, "weather": weather, "fault": fault, "tach": first({"fan_stopped"}),
            "climate": first({"heat_stress", "heat_emergency"}), "behaviour": behaviour_cl(r, vis, start),
            "residuals": twin_residuals(r, sim, params, start),
            "max_err_c": max((t["t_air_c"] - t["target_c"]) for t in r.telemetry if t["t_air_c"] is not None),
            "mean_fan_pct": r.kpis["operation"]["mean_fan_pct"]}


def detect_after(times: list[float], onset_s: float, window_s: float) -> float | None:
    hits = [t - onset_s for t in times if onset_s <= t <= onset_s + window_s]
    return hits[0] if hits else None


def false_alarms(times: list[float], before_s: float | None = None) -> int:
    return sum(1 for t in times if before_s is None or t < before_s)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="few runs, for a smoke test")
    a = ap.parse_args(argv)
    n_cal, n_test = (3, 3) if a.quick else (12, 12)
    cfg = load_cfg()
    rng = random.Random(2026)
    t_start = time.time()

    # 1) calibration: fault-free days -> residual distribution -> CUSUM k, h
    cal = [run_one(100 + i, random_day(rng), None, cfg, 5000 + i) for i in range(n_cal)]
    all_res = [x for c in cal for _, x in c["residuals"]]
    mu = sum(all_res) / len(all_res)
    sd = (sum((x - mu) ** 2 for x in all_res) / len(all_res)) ** 0.5
    k = mu + 1.0 * sd                       # drift allowance
    # smallest h giving zero alarms over every calibration day, plus 50 % margin
    h = 0.05
    while any(cusum_alarms(c["residuals"], k, h) for c in cal):
        h += 0.05
    h *= 1.5
    print(f"calibration: {n_cal} fault-free days, residual mean {mu:+.3f} K sd {sd:.3f} -> k {k:.3f} h {h:.2f}"
          f" ({time.time() - t_start:.0f} s)", flush=True)

    # 2) test: fault-free days (false alarms) and faulty days (detection), unseen seeds
    tests_ok = [run_one(300 + i, random_day(rng), None, cfg, 7000 + i) for i in range(n_test)]
    hot = [run_one(400 + i, {"t_mean": 25.0 + 2 * i, "t_amp": 7.0, "rh_mean": 45.0, "rh_amp": 15.0,
                             "t_peak_hour": 15}, None, cfg, 7500 + i) for i in range(2 if a.quick else 4)]
    faulty: dict[str, list] = {}
    for name, ff in SEVERITIES.items():
        faulty[name] = []
        for i in range(n_test):
            onset = rng.uniform(10.0, 14.0)
            faulty[name].append(run_one(500 + 100 * list(SEVERITIES).index(name) + i, random_day(rng),
                                        (onset, ff), cfg, 9000 + i))
        print(f"{name}: {n_test} runs ({time.time() - t_start:.0f} s)", flush=True)

    window = FAULT_LEN_H * 3600.0
    detectors = ("tach", "climate", "behaviour", "twin")

    def det_times(run):
        return {"tach": run["tach"], "climate": run["climate"], "behaviour": run["behaviour"],
                "twin": cusum_alarms(run["residuals"], k, h)}

    table = {}
    for name, runs in faulty.items():
        row = {}
        for d in detectors:
            lat = [detect_after(det_times(rn)[d], rn["fault"][0] * 3600, window) for rn in runs]
            hit = [x for x in lat if x is not None]
            row[d] = {"detected_pct": round(100.0 * len(hit) / len(runs), 1),
                      "latency_s": summary(hit)}
        row["max_felt_err_c"] = summary([rn["max_err_c"] for rn in runs])
        table[name] = row

    fa = {}
    for label, runs in (("mild days", tests_ok), ("hot days (fans saturated)", hot)):
        fa[label] = {d: sum(len(det_times(rn)[d]) for rn in runs) for d in detectors}
        fa[label]["days"] = len(runs)
    lo, hi = ASSUMPTIONS["manual_round_interval_h"]
    manual = {"mean_latency_s": round((lo + hi) / 2 / 2 * 3600), "range_s": [0, hi * 3600],
              "model": "next walk-through, uniform phase, interval U(2 h, 6 h): mean = interval/2"}

    out = {"label": "SIMULATION", "experiment": "E1 closed-loop verification under airflow faults",
           "house": "commercial section, 1000 birds (experiments/common.py COMMERCIAL_PER_1000)",
           "fault_duration_h": FAULT_LEN_H, "twin": {"param_error": PARAM_ERR, "horizon_s": HORIZON_S,
                                                      "cusum_k": round(k, 3), "cusum_h": round(h, 3),
                                                      "calibration_days": n_cal,
                                                      "residual_mean": round(mu, 3), "residual_sd": round(sd, 3)},
           "detection": table, "false_alarms": fa, "manual_rounds": manual,
           "runs": {"calibration": n_cal, "test_fault_free": n_test, "hot": len(hot),
                    "faulty_per_severity": n_test}}
    save_json(out, OUT / "e1_results.json")

    # figure 1: detection rate and latency per detector and severity
    plt = mpl()
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    names = list(SEVERITIES)
    w = 0.2
    col = {"tach": COLORS["farm"], "climate": COLORS["staged"], "behaviour": COLORS["spg_l3"], "twin": COLORS["spg"]}
    lab = {"tach": "D1 tachometer", "climate": "D2 climate alarm", "behaviour": "D3 behaviour closed loop",
           "twin": "D4 house-twin residual"}
    for j, d in enumerate(detectors):
        xs = [i + (j - 1.5) * w for i in range(len(names))]
        axes[0].bar(xs, [table[n][d]["detected_pct"] for n in names], w, color=col[d], label=lab[d])
        med = [table[n][d]["latency_s"].get("median") for n in names]
        axes[1].bar(xs, [m / 60 if m is not None else 0 for m in med], w, color=col[d])
    axes[1].axhline(manual["mean_latency_s"] / 60, color=COLORS["bad"], ls="--", lw=1)
    axes[1].text(-0.45, manual["mean_latency_s"] / 60 + 3, "D0 manual rounds (mean)", color=COLORS["bad"],
                 ha="left", fontsize=8)
    for ax in axes:
        ax.set_xticks(range(len(names)))
        ax.set_xticklabels(names, fontsize=8)
    axes[0].set_ylabel("faults detected within 3 h (%)")
    axes[0].set_ylim(0, 105)
    axes[1].set_ylabel("median time to detect (min)")
    axes[0].legend(frameon=False, fontsize=7, loc="upper right")
    fig.suptitle("SIMULATION E1: a fan that spins but moves less air (tachometer-blind fault)", fontsize=10)
    fig.savefig(OUT / "e1_detection.png")
    plt.close(fig)

    # figure 2: residual trace of one faulty run
    ex = faulty[names[0]][0]
    fig, ax = plt.subplots(figsize=(9, 3))
    ts = [t / 3600 for t, _ in ex["residuals"]]
    ax.plot(ts, [x for _, x in ex["residuals"]], color=COLORS["spg"], lw=1.2, label="measured - twin (K)")
    ax.axvspan(ex["fault"][0], ex["fault"][0] + FAULT_LEN_H, color=COLORS["bad"], alpha=0.1, label="fault injected")
    for t in cusum_alarms(ex["residuals"], k, h):
        ax.axvline(t / 3600, color=COLORS["bad"], lw=1.5, label="twin alarm")
    ax.axhline(k, color="#666", ls=":", lw=1, label="CUSUM drift k")
    ax.set_xlabel("hour of the simulated day")
    ax.set_ylabel("residual (K)")
    ax.legend(frameon=False, fontsize=7, ncol=4)
    ax.set_title("SIMULATION: house-twin residual, one belt-snap run", fontsize=10)
    fig.savefig(OUT / "e1_residual_example.png")
    plt.close(fig)

    for n in names:
        print(n, {d: (table[n][d]["detected_pct"], table[n][d]["latency_s"].get("median")) for d in detectors})
    print("false alarms:", fa)
    print(f"-> {OUT} ({time.time() - t_start:.0f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
