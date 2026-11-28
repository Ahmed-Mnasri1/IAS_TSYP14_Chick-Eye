"""E5 - Dual-tier safety: what happens to the birds when the Raspberry Pi dies?

newideas.md idea 3 (Pi intelligence + ESP32 deterministic safety, heartbeat watchdog).
SIMULATION of the real control code: the Python SafetyController is the reference the ESP32
firmware is tested against (firmware/test/test_vectors, edge/tools/export_vectors.py).

Fault injection campaign on the pilot pen: the agent process (agent_crash) or the whole edge
box (edge_down) dies at a random time for a random 1-3 h, on a random spring/autumn day.
Each faulty run is paired with the same day without the fault. Measured:
  takeover_s      crash -> controller in FALLBACK (thermostat) mode
  alarm_s         crash -> fallback_mode / edge_silent event on the edge (logged when the edge is up)
  sms_s           crash -> SMS sent by the ESP32 itself (edge_silent: the app cannot be reached)
  return_s        recovery -> back in AUTO
  fan floor       lowest fan % during the outage (must never drop below minimum ventilation)
  comfort cost    time in band and discomfort degree-hours in the outage window, vs the paired run

    cv-feasibility/.venv/Scripts/python experiments/e5_watchdog_failover.py [--quick]
"""
from __future__ import annotations

import argparse
import random
import time

from common import (COLORS, RESULTS, discomfort_degree_hours, load_cfg, mpl, parse_iso, save_json, scenario,
                    summary)
from spg.sim.runner import Simulation

OUT = RESULTS / "e5_watchdog"


def window(tel, start, a_h, b_h):
    return [t for t in tel if a_h * 3600 <= parse_iso(t["ts"]) - start < b_h * 3600]


def in_band(tel, stress, curve):
    n = ok = 0
    for t in tel:
        if t["t_air_c"] is None:
            continue
        tgt = curve.at(t["age_days"])
        _, e = stress.error(t["t_air_c"], t["rh_pct"], tgt.target_c)
        n += 1
        ok += -tgt.band_low_c <= e <= tgt.band_high_c
    return round(100.0 * ok / n, 1) if n else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args(argv)
    n = 4 if a.quick else 20
    cfg = load_cfg()
    rng = random.Random(77)
    t0 = time.time()
    runs = []
    for i in range(n):
        kind = "agent_crash" if i % 2 == 0 else "edge_down"
        at_h = rng.uniform(2.0, 18.0)
        dur = rng.uniform(1.0, 3.0)
        w = {"t_mean": rng.uniform(14, 22), "t_amp": rng.uniform(5, 8), "rh_mean": rng.uniform(50, 75),
             "rh_amp": rng.uniform(10, 20), "t_peak_hour": 15}
        res = {}
        for variant in ("fault", "paired"):
            sc = scenario("warm_day_regulation")
            sc.update(seed=900 + i, duration_h=24.0, weather=w,
                      faults=[{"kind": kind, "at_h": at_h, "until_h": at_h + dur}] if variant == "fault" else [])
            sim = Simulation(sc, cfg)
            r = sim.run()
            res[variant] = (sim, r)
        sim, r = res["fault"]
        _, rp = res["paired"]
        start = sim.start
        tel = r.telemetry
        crash_s, rec_s = at_h * 3600, (at_h + dur) * 3600
        modes = [(parse_iso(t["ts"]) - start, t["mode"]) for t in tel]
        take = next((s - crash_s for s, m in modes if s >= crash_s and m == "FALLBACK"), None)
        back = next((s - rec_s for s, m in modes if s >= rec_s and m == "AUTO"), None)
        ev = [e for e in r.events.values() if e["type"] in ("fallback_mode", "edge_silent")]
        alarm = min((parse_iso(e["detected_at"]) - start - crash_s for e in ev
                     if parse_iso(e["detected_at"]) - start >= crash_s - 1), default=None)
        sms = [parse_iso(m["ts"]) - start - crash_s for m in r.sms
               if m.get("alarm") in ("edge_silent", "fallback_mode") and parse_iso(m["ts"]) - start >= crash_s - 1]
        first_sms = min(sms, default=None)
        notified = min([x for x in (alarm, first_sms) if x is not None], default=None)
        wf = window(tel, start, at_h, at_h + dur)
        wp = window(rp.telemetry, start, at_h, at_h + dur)
        floor = min(t["fan_pct"] for t in wf)
        min_vent = min(cfg.age_curve.at(t["age_days"]).min_vent_pct for t in wf)
        runs.append({"kind": kind, "at_h": round(at_h, 2), "dur_h": round(dur, 2), "takeover_s": take,
                     "alarm_s": alarm, "sms_s": first_sms, "farmer_notified_s": notified, "return_s": back, "fan_floor_pct": floor, "min_vent_pct": min_vent,
                     "fan_never_below_min_vent": floor >= min_vent - 1e-6,
                     "in_band_fault": in_band(wf, sim.stress, cfg.age_curve),
                     "in_band_paired": in_band(wp, sim.stress, cfg.age_curve),
                     "tdh_fault": round(discomfort_degree_hours(wf, sim.stress, cfg.age_curve, 10.0), 3),
                     "tdh_paired": round(discomfort_degree_hours(wp, sim.stress, cfg.age_curve, 10.0), 3),
                     "max_err_fault": round(max(t["t_air_c"] - t["target_c"] for t in wf), 2),
                     "max_err_paired": round(max(t["t_air_c"] - t["target_c"] for t in wp), 2)})
        print(f"{i:2d} {kind:11s} at {at_h:5.1f} h for {dur:.1f} h: takeover {take} s, alarm {alarm} s, "
              f"back {back} s, fan floor {floor} ({time.time() - t0:.0f} s)", flush=True)

    agg = {"runs": len(runs),
           "takeover_s": summary([x["takeover_s"] for x in runs]),
           "alarm_s": summary([x["alarm_s"] for x in runs]),
           "farmer_notified_s_by_kind": {k: summary([x["farmer_notified_s"] for x in runs if x["kind"] == k])
                                         for k in ("agent_crash", "edge_down")},
           "return_to_auto_s": summary([x["return_s"] for x in runs]),
           "pct_runs_fan_never_below_min_vent": round(100.0 * sum(x["fan_never_below_min_vent"] for x in runs)
                                                      / len(runs), 1),
           "in_band_fault_mean": round(sum(x["in_band_fault"] for x in runs) / len(runs), 1),
           "in_band_paired_mean": round(sum(x["in_band_paired"] for x in runs) / len(runs), 1),
           "tdh_fault_total": round(sum(x["tdh_fault"] for x in runs), 2),
           "tdh_paired_total": round(sum(x["tdh_paired"] for x in runs), 2)}
    out = {"label": "SIMULATION", "experiment": "E5 Pi / agent crash -> ESP32 takeover", "house": "pilot pen",
           "aggregate": agg, "runs": runs,
           "agent_command_ttl_s": cfg.timing["agent_command_ttl_s"]}
    save_json(out, OUT / "e5_results.json")

    plt = mpl()
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    axes[0].hist([x["takeover_s"] for x in runs if x["takeover_s"] is not None], bins=10, color=COLORS["spg"])
    axes[0].axvline(cfg.timing["agent_command_ttl_s"], color=COLORS["bad"], ls="--", lw=1)
    axes[0].text(cfg.timing["agent_command_ttl_s"], axes[0].get_ylim()[1] * 0.9, " command TTL", color=COLORS["bad"],
                 fontsize=8)
    axes[0].set_xlabel("crash -> ESP32 thermostat in charge (s)")
    axes[0].set_ylabel("runs")
    xs = range(len(runs))
    axes[1].bar([x - 0.2 for x in xs], [r["in_band_paired"] for r in runs], 0.4, color=COLORS["farm"],
                label="same day, no crash")
    axes[1].bar([x + 0.2 for x in xs], [r["in_band_fault"] for r in runs], 0.4, color=COLORS["spg"],
                label="crash, ESP32 alone")
    axes[1].set_xlabel("run (outage window of each run)")
    axes[1].set_ylabel("felt T in band during the outage (%)")
    axes[1].legend(frameon=False, fontsize=7)
    fig.suptitle("SIMULATION E5: ESP32 takeover after a Pi / agent crash (20 runs)", fontsize=10)
    fig.savefig(OUT / "e5_failover.png")
    plt.close(fig)
    print(agg)
    print(f"-> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
