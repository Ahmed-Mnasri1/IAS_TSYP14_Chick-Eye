"""SIMULATION ONLY: thermostat vs L1 vs L1+L3 on every scenario, checked against the D9 criteria.

    edge/.venv/Scripts/python edge/tools/compare_modes.py [--out "livrable 2/data"] [scenarios ...]

Each scenario runs three times on the same seed, weather and faults:
  thermostat  the agent never answers (an `agent_crash` fault over the whole run), so the ESP32 safety
              controller runs its plain FALLBACK thermostat: air temperature only, same age curve
              (config/safety.yaml `fallback.thermostat`). This is our baseline "thermostat".
  L1          the rules agent (agent.level L1), L3 in shadow mode (logged, never applied).
  L1+L3       L1 with the behaviour layer active, every decision counted as a C period. The flock's
              behaviour comes from the simulator (sim/birds.py), whose curves are INVENTED: a gain here
              is no evidence for real birds.

D9 (ROADMAP.md, decided 2026-11-09, before any trial), applied to each pair (candidate vs base):
  time in band  candidate >= base - 5 percentage points (felt temperature in the age band; the reference
                probe when the scenario has one, else the control probes, as the KPI reports)
  alerts        candidate <= base, on PUSHED alerts (priority medium or above in config/alarms.yaml; low ones
                are only logged). fallback_mode / edge_silent are left out: they come from the way the
                thermostat run is made. The thermostat run has no edge, so it raises no climate alert
                (heat_stress, cold_stress...) at all: against it, more alerts means earlier warnings, not
                false ones. The real false-alert rate needs the farmer's verdicts (the simulated farmer
                confirms everything).
  fan           candidate at most +10 % over base, on fan running time and on mean fan % (energy proxy)
Results are described, without statistical tests (D9).

Writes comparison.json, comparison.csv and comparison_time_in_band.png to --out.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "edge"))

from spg.config import Config  # noqa: E402
from spg.sim.runner import Simulation, load_scenario  # noqa: E402

VARIANTS = ("thermostat", "L1", "L1+L3")
ARTEFACT_ALARMS = {"fallback_mode", "edge_silent"}
D9_TIB_MARGIN_PP = 5.0
D9_FAN_MAX_INCREASE = 0.10


class AlwaysC:
    """Every decision belongs to a C period (L3 may act), with no transition minutes."""
    enabled = False

    def label(self, _ts: float) -> dict:
        return {"ac_mode": "C", "ac_period": None, "ac_transition": False}


def variant_scenario(sc: dict, variant: str) -> dict:
    s = copy.deepcopy(sc)
    s["agent_level"] = "L1"
    s.pop("comparison", None)
    if variant == "thermostat":
        s["faults"] = list(s.get("faults", [])) + [{"kind": "agent_crash", "at_h": 0.0}]
        s["l3_mode"] = "shadow"
    elif variant == "L1":
        s["l3_mode"] = "shadow"
    else:
        s["l3_mode"] = "active"
    return s


def pushed(alerts: dict, cfg: Config) -> int:
    prio = cfg.alarms["priorities"]
    return sum(n for t, n in alerts.items() if prio.get(t, "low") in ("critical", "high", "medium"))


def run_variant(sc: dict, variant: str, cfg: Config) -> dict:
    sim = Simulation(variant_scenario(sc, variant), cfg)
    if variant == "L1+L3":
        sim.schedule = AlwaysC()
    res = sim.run()
    k = res.kpis
    reg, al, op = k["regulation"], k["alerting"], k["operation"]
    alerts = {t: n for t, n in al["events_by_type"].items() if t not in ARTEFACT_ALARMS}
    l3_applied = sum(1 for d in res.decisions if (d.get("l3") or {}).get("applied"))
    return {
        "pct_time_felt_t_in_band": reg["pct_time_felt_t_in_band"],
        "pct_time_rh_in_band": reg["pct_time_rh_in_band"],
        "mean_abs_error_c": reg["mean_abs_error_c"],
        "temperature_source": reg.get("temperature_source"),
        "alerts_raised": sum(alerts.values()),
        "alerts_pushed": pushed(alerts, cfg),
        "alerts_by_type": alerts,
        "sms_sent": al["sms_sent"],
        "fan_runtime_h": op["fan_runtime_h"],
        "mean_fan_pct": op["mean_fan_pct"],
        "stage_changes_per_h": op["agent_stage_changes_per_h"],
        "pct_time_by_mode": op["pct_time_by_mode"],
        "l3_corrections_applied": l3_applied,
        "decisions": len(res.decisions),
    }


def d9(cand: dict, base: dict) -> dict:
    def within(c, b):
        if c is None or b is None:
            return None
        return c <= b * (1 + D9_FAN_MAX_INCREASE) + 1e-9
    tib_c, tib_b = cand["pct_time_felt_t_in_band"], base["pct_time_felt_t_in_band"]
    return {
        "delta_time_in_band_pp": None if tib_c is None or tib_b is None else round(tib_c - tib_b, 1),
        "time_in_band_not_inferior": None if tib_c is None or tib_b is None else tib_c >= tib_b - D9_TIB_MARGIN_PP,
        "pushed_alerts_not_more": cand["alerts_pushed"] <= base["alerts_pushed"],
        "fan_runtime_within_10pct": within(cand["fan_runtime_h"], base["fan_runtime_h"]),
        "mean_fan_within_10pct": within(cand["mean_fan_pct"], base["mean_fan_pct"]),
    }


def plot(rows: list[dict], out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    names = [r["scenario"] for r in rows]
    colors = {"thermostat": "#9CA3AF", "L1": "#0F766E", "L1+L3": "#F59E0B"}
    fig, ax = plt.subplots(figsize=(11, 5.2), dpi=160)
    w = 0.27
    for i, v in enumerate(VARIANTS):
        ys = [r["variants"][v]["pct_time_felt_t_in_band"] or 0 for r in rows]
        ax.bar([x + (i - 1) * w for x in range(len(rows))], ys, w, label=v, color=colors[v])
    ax.axhline(90, color="#DC2626", lw=1, ls="--")
    ax.text(len(rows) - 0.5, 91, "target 90 %", color="#DC2626", ha="right", fontsize=8)
    ax.set_xticks(range(len(rows)))
    ax.set_xticklabels(names, rotation=35, ha="right", fontsize=8)
    ax.set_ylabel("felt temperature in the age band (% of time)")
    ax.set_ylim(0, 105)
    ax.set_title("SIMULATION: time in band, thermostat vs L1 vs L1+L3 (same seed, weather, faults)", fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, ncol=3, loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenario", nargs="*", help="default: every edge/scenarios/*.yaml")
    ap.add_argument("--out", default=str(ROOT / "livrable 2" / "data"))
    ap.add_argument("--hours", type=float, help="override duration_h (tests)")
    a = ap.parse_args(argv)
    paths = [Path(p) for p in a.scenario] or sorted((ROOT / "edge" / "scenarios").glob("*.yaml"))
    cfg = Config.load()
    rows = []
    for p in paths:
        sc = load_scenario(p)
        if a.hours:
            sc["duration_h"] = a.hours
        t0 = time.time()
        res = {v: run_variant(sc, v, cfg) for v in VARIANTS}
        rows.append({"scenario": sc["name"], "duration_h": sc["duration_h"], "variants": res,
                     "d9": {"L1_vs_thermostat": d9(res["L1"], res["thermostat"]),
                            "L1+L3_vs_L1": d9(res["L1+L3"], res["L1"]),
                            "L1+L3_vs_thermostat": d9(res["L1+L3"], res["thermostat"])}})
        print(f"{sc['name']:24s} TIB thermostat {res['thermostat']['pct_time_felt_t_in_band']:>5} | "
              f"L1 {res['L1']['pct_time_felt_t_in_band']:>5} | L1+L3 {res['L1+L3']['pct_time_felt_t_in_band']:>5}"
              f"  ({time.time() - t0:.0f} s)", flush=True)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    meta = {"label": "SIMULATION", "generated": datetime.now().isoformat(timespec="seconds"),
            "tool": "edge/tools/compare_modes.py", "d9": {"time_in_band_margin_pp": D9_TIB_MARGIN_PP,
                                                          "fan_max_increase": D9_FAN_MAX_INCREASE},
            "note": "Simulated pen and flock; behaviour curves invented; no farm data."}
    (out / "comparison.json").write_text(json.dumps({"meta": meta, "rows": rows}, indent=1), encoding="utf-8")
    with open(out / "comparison.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["label", "scenario", "duration_h", "variant", "pct_time_felt_t_in_band", "pct_time_rh_in_band",
                    "mean_abs_error_c", "alerts_raised", "alerts_pushed", "sms_sent", "fan_runtime_h", "mean_fan_pct",
                    "stage_changes_per_h", "l3_corrections_applied"])
        for r in rows:
            for v in VARIANTS:
                x = r["variants"][v]
                w.writerow(["SIMULATION", r["scenario"], r["duration_h"], v, x["pct_time_felt_t_in_band"],
                            x["pct_time_rh_in_band"], x["mean_abs_error_c"], x["alerts_raised"], x["alerts_pushed"], x["sms_sent"],
                            x["fan_runtime_h"], x["mean_fan_pct"], x["stage_changes_per_h"],
                            x["l3_corrections_applied"]])
    plot(rows, out / "comparison_time_in_band.png")
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
