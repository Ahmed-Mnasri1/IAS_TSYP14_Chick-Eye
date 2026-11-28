"""E2 - Energy, cost and CO2: SPG variable-speed control vs the farm's bang-bang thermostat.

newideas.md idea 5 ("PWM modulated variable ventilation vs crude bang-bang saves 12-18 %").
SIMULATION. The claim is tested, not assumed: every controller runs on the SAME weather, seed and
house, and energy is only counted next to comfort (a controller that saves energy by letting the
birds overheat does not win).

Controllers (commercial-house section, 1000 birds, common.commercial):
  farm      single-speed fans: ON above target + 1 C, OFF below target, minimum ventilation by a
            10-min cycle timer (common.make_bang_bang). What most Tunisian houses have.
  staged    SPG's own ESP32 fallback thermostat: 5 PWM stages (config/safety.yaml fallback).
  spg       SPG edge agent L1 (felt temperature = T and RH), PWM.
  spg+L3    L1 plus the behaviour layer applied (vision in the loop; simulated, invented curves).

Fan electrical power: P = P_rated * speed^n (affinity law). n = 2.5 (conservative, drive losses)
and n = 3.0 (ideal). The farm fans run at 0 or 100 %, so n hardly changes their energy.

Day types and their share of a production year are ASSUMPTIONS (common.ASSUMPTIONS and DAY_TYPES).

    cv-feasibility/.venv/Scripts/python experiments/e2_energy_economics.py [--quick]
"""
from __future__ import annotations

import argparse
import time

from common import (ASSUMPTIONS, COLORS, RESULTS, commercial, discomfort_degree_hours, fan_energy_kwh, load_cfg,
                    make_bang_bang, make_sim, mpl, save_json, scenario, summary)

OUT = RESULTS / "e2_energy"

# Representative days for Zaghouan (assumed shapes; share of the 252 production days per year)
DAY_TYPES = {
    "cool (12+-5 C)": ({"t_mean": 12.0, "t_amp": 5.0, "rh_mean": 70.0, "rh_amp": 12.0}, 0.25),
    "mild (16+-6 C)": ({"t_mean": 16.0, "t_amp": 6.0, "rh_mean": 60.0, "rh_amp": 15.0}, 0.30),
    "warm (21+-6 C)": ({"t_mean": 21.0, "t_amp": 6.0, "rh_mean": 55.0, "rh_amp": 15.0}, 0.25),
    "humid warm (21 C, 80 %)": ({"t_mean": 21.0, "t_amp": 5.0, "rh_mean": 80.0, "rh_amp": 8.0}, 0.05),
    "hot (28+-7 C)": ({"t_mean": 28.0, "t_amp": 7.0, "rh_mean": 45.0, "rh_amp": 15.0}, 0.15),
}
VARIANTS = ("farm", "staged", "spg", "spg+L3")


class AlwaysC:
    enabled = False

    def label(self, _ts):
        return {"ac_mode": "C", "ac_period": None, "ac_transition": False}


def run(variant: str, weather: dict, seed: int, cfg, hours: float) -> dict:
    sc = commercial(scenario("warm_day_regulation"))
    sc.update(seed=seed, duration_h=hours, weather={**weather, "t_peak_hour": 15}, faults=[], agent_level="L1")
    sc.pop("comparison", None)
    sc["initial"] = {"t_c": weather["t_mean"] + 2.0, "rh_pct": weather["rh_mean"]}
    sc["l3_mode"] = "active" if variant == "spg+L3" else "shadow"
    if variant in ("farm", "staged"):
        sc["faults"] = [{"kind": "agent_crash", "at_h": 0.0}]
    sim = make_sim(sc, cfg)
    if variant == "farm":
        make_bang_bang(sim)
    if variant == "spg+L3":
        sim.schedule = AlwaysC()
    r = sim.run()
    tel = r.telemetry
    fan = [t["fan_pct"] for t in tel]
    dt = cfg.timing["telemetry_period_s"]
    rated_kw = ASSUMPTIONS["house_fans"] * ASSUMPTIONS["house_fan_kw"] * sim.n_birds / ASSUMPTIONS["house_birds"]
    starts = sum(1 for a, b in zip(fan, fan[1:]) if a <= 0.5 < b)
    reg = r.kpis["regulation"]
    return {
        "kwh_n25": fan_energy_kwh(fan, dt, rated_kw, ASSUMPTIONS["affinity_exponent_conservative"]),
        "kwh_n30": fan_energy_kwh(fan, dt, rated_kw, ASSUMPTIONS["affinity_exponent_ideal"]),
        "tdh": discomfort_degree_hours(tel, sim.stress, cfg.age_curve, dt),
        "pct_in_band": reg["pct_time_felt_t_in_band"],
        "mean_abs_err": reg["mean_abs_error_c"],
        "max_err": max(t["t_air_c"] - t["target_c"] for t in tel if t["t_air_c"] is not None),
        "mean_fan_pct": r.kpis["operation"]["mean_fan_pct"],
        "fan_starts": starts,
        "rated_kw": rated_kw,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args(argv)
    seeds = (11,) if a.quick else (11, 12)
    hours = 12.0 if a.quick else 24.0
    cfg = load_cfg()
    t0 = time.time()
    rows: dict[str, dict] = {}
    for name, (w, share) in DAY_TYPES.items():
        rows[name] = {"share": share}
        for v in VARIANTS:
            rs = [run(v, w, s, cfg, hours) for s in seeds]
            rows[name][v] = {k: round(sum(x[k] for x in rs) / len(rs), 3) for k in rs[0]}
        f, s = rows[name]["farm"], rows[name]["spg"]
        print(f"{name:26s} kWh farm {f['kwh_n25']:6.2f} staged {rows[name]['staged']['kwh_n25']:6.2f} "
              f"spg {s['kwh_n25']:6.2f} | TDH farm {f['tdh']:5.2f} spg {s['tdh']:5.2f} | starts farm "
              f"{f['fan_starts']:.0f} ({time.time() - t0:.0f} s)", flush=True)

    # ---- yearly, commercial house (10 000 birds), weighted by day share
    A = ASSUMPTIONS
    scale = A["house_birds"] / 1000.0 * (24.0 / hours)
    prod_days = A["house_flocks_per_year"] * A["house_days_per_flock"]
    yearly = {}
    for v in VARIANTS:
        yearly[v] = {}
        for n in ("kwh_n25", "kwh_n30"):
            yearly[v][n] = round(sum(rows[d][v][n] * rows[d]["share"] for d in DAY_TYPES) * scale * prod_days, 0)
        yearly[v]["tdh"] = round(sum(rows[d][v]["tdh"] * rows[d]["share"] for d in DAY_TYPES) * (24.0 / hours)
                                 * prod_days, 1)
        yearly[v]["fan_starts"] = round(sum(rows[d][v]["fan_starts"] * rows[d]["share"] for d in DAY_TYPES)
                                        * (24.0 / hours) * prod_days, 0)
    econ = {}
    for v in ("staged", "spg", "spg+L3"):
        e = {}
        for n in ("kwh_n25", "kwh_n30"):
            saved = yearly["farm"][n] - yearly[v][n]
            e[n] = {"kwh_saved_per_year": saved,
                    "saving_pct": round(100.0 * saved / yearly["farm"][n], 1) if yearly["farm"][n] else None,
                    "tnd_saved_per_year": [round(saved * A["tariff_tnd_per_kwh_low"]),
                                           round(saved * A["tariff_tnd_per_kwh_cost"])],
                    "kgco2_avoided_per_year": round(saved * A["grid_kgco2_per_kwh"])}
            tnd_lo = saved * A["tariff_tnd_per_kwh_low"]
            e[n]["payback_years"] = ([round(A["retrofit_cost_tnd"][0] / tnd_lo, 1),
                                      round(A["retrofit_cost_tnd"][1] / tnd_lo, 1)] if tnd_lo > 0 else None)
        e["tdh_change_pct"] = (round(100.0 * (yearly[v]["tdh"] - yearly["farm"]["tdh"]) / yearly["farm"]["tdh"], 1)
                               if yearly["farm"]["tdh"] else None)
        econ[v] = e

    out = {"label": "SIMULATION", "experiment": "E2 energy / cost / CO2 vs bang-bang",
           "house": "commercial section 1000 birds, scaled to 10 000 birds and 252 production days/year",
           "assumptions": {k: A[k] for k in ("affinity_exponent_conservative", "affinity_exponent_ideal",
                                             "grid_kgco2_per_kwh", "tariff_tnd_per_kwh_low",
                                             "tariff_tnd_per_kwh_cost", "house_birds", "house_fans", "house_fan_kw",
                                             "house_flocks_per_year", "house_days_per_flock", "retrofit_cost_tnd")},
           "day_types": {d: {"weather": w, "share": s} for d, (w, s) in DAY_TYPES.items()},
           "per_day_per_1000_birds": rows, "yearly_house": yearly, "vs_farm": econ,
           "seeds": list(seeds), "hours_per_day_run": hours}
    save_json(out, OUT / "e2_results.json")

    plt = mpl()
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8))
    names = list(DAY_TYPES)
    col = {"farm": COLORS["farm"], "staged": COLORS["staged"], "spg": COLORS["spg"], "spg+L3": COLORS["spg_l3"]}
    w = 0.2
    for j, v in enumerate(VARIANTS):
        xs = [i + (j - 1.5) * w for i in range(len(names))]
        axes[0].bar(xs, [rows[n][v]["kwh_n25"] for n in names], w, color=col[v], label=v)
        axes[1].bar(xs, [rows[n][v]["tdh"] for n in names], w, color=col[v])
        axes[2].bar(xs, [rows[n][v]["fan_starts"] for n in names], w, color=col[v])
    titles = ("fan energy per day, 1000 birds (kWh, n=2.5)", "thermal discomfort (degC-h outside band)",
              "fan motor starts per day")
    for ax, t in zip(axes, titles):
        ax.set_xticks(range(len(names)))
        ax.set_xticklabels([n.split(" (")[0] for n in names], fontsize=8, rotation=20)
        ax.set_title(t, fontsize=9)
    axes[0].legend(frameon=False, fontsize=7)
    fig.suptitle("SIMULATION E2: same weather, same house, four controllers", fontsize=10)
    fig.savefig(OUT / "e2_energy_comfort.png")
    plt.close(fig)
    print("yearly:", yearly)
    print("vs farm:", {v: econ[v]["kwh_n25"]["saving_pct"] for v in econ})
    print(f"-> {OUT} ({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
