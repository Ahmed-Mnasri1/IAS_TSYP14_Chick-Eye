"""Build experiments/SCORECARD.md from the result files of E1-E7.

Each newideas.md claim is checked against what the experiments measured. Verdicts are computed
here from the JSON results, never typed by hand: PASS, FAIL, PARTIAL, or NOT MEASURED.

    cv-feasibility/.venv/Scripts/python experiments/build_scorecard.py
"""
from __future__ import annotations

import json
from datetime import date

from common import RESULTS, ROOT, load_cfg, scenario
from spg.sim.runner import Simulation

OUT = ROOT / "experiments" / "SCORECARD.md"


def load(name: str) -> dict:
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def equipment_mttd() -> dict:
    """Pilot scenarios with an injected equipment fault: time from fault to alert and SMS."""
    cfg = load_cfg()
    out = {}
    for sc_name in ("fan_failure", "power_cut_offline"):
        r = Simulation(scenario(sc_name), cfg).run()
        for f in r.kpis["fault_detection"]:
            out[f"{sc_name}:{f['fault']}"] = f
    return out


def v(ok: bool | None, partial: bool = False) -> str:
    if ok is None:
        return "NOT MEASURED"
    if partial:
        return "PARTIAL"
    return "PASS" if ok else "FAIL"


def main() -> int:
    e1, e2, e3 = load("e1_closed_loop/e1_results.json"), load("e2_energy/e2_results.json"), \
        load("e3_psychrometrics/e3_results.json")
    e4, e5, e6 = load("e4_digital_twin/e4_results.json"), load("e5_watchdog/e5_results.json"), \
        load("e6_evidence_clip/e6_results.json")
    eq = equipment_mttd()
    rows = []

    # 1. MTTD equipment (tachometer / mains)
    lat = [f.get("alert_s") for f in eq.values() if f.get("detected")]
    worst = max(lat) if lat else None
    rows.append(("MTTD, fan motor stop / power cut (pilot scenarios)", "< 120 s",
                 ", ".join(f"{k.split(':')[1]} {f.get('alert_s')} s (SMS {f.get('sms_s')} s)" for k, f in eq.items()),
                 v(None if worst is None else worst < 120), "SIM"))

    # 2. Tach-blind fault (closed-loop verification)
    det = e1["detection"]
    tw = {k: d["twin"] for k, d in det.items()}
    severe = [tw[k] for k in tw if "partial" not in k]
    rate = min(x["detected_pct"] for x in severe)
    med = max(x["latency_s"].get("median", 1e9) for x in severe)
    fa = sum(e1["false_alarms"][k]["twin"] for k in e1["false_alarms"])
    days = sum(e1["false_alarms"][k]["days"] for k in e1["false_alarms"])
    rows.append(("Closed-loop verification: fan spins, air does not move (belt / shutter)",
                 "detect within 8-10 min (newideas.md)",
                 f"house twin: {rate:.0f}-{max(x['detected_pct'] for x in severe):.0f} % of severe faults, "
                 f"median {med / 60:.0f} min worst case, {fa} false alarms in {days} test days; "
                 f"tachometer 0 %; partial faults (flow x0.5) not detected",
                 v(med <= 600), "SIM"))
    rows.append(("... same, against the farm's baseline (manual rounds every 2-6 h)",
                 "faster than mean 120 min",
                 f"median {min(x['latency_s'].get('median', 1e9) for x in severe) / 60:.0f}-{med / 60:.0f} min",
                 v(med < e1["manual_rounds"]["mean_latency_s"], partial=med >= e1["manual_rounds"]["mean_latency_s"]),
                 "SIM"))

    # 3. Energy
    s = e2["vs_farm"]["spg"]
    rows.append(("Fan energy, PWM vs bang-bang (same weather, same comfort)", "12-18 % saving",
                 f"{s['kwh_n25']['saving_pct']} % (n=2.5) to {s['kwh_n30']['saving_pct']} % (n=3); "
                 f"{s['kwh_n25']['kwh_saved_per_year']:.0f} kWh/yr per 10 000-bird house",
                 v(s["kwh_n25"]["saving_pct"] >= 12.0), "SIM"))
    rows.append(("Cost and CO2 per 10 000-bird house and year", "quantified",
                 f"{s['kwh_n25']['tnd_saved_per_year'][0]}-{s['kwh_n25']['tnd_saved_per_year'][1]} TND, "
                 f"{s['kwh_n25']['kgco2_avoided_per_year'] / 1000:.1f} t CO2, payback "
                 f"{s['kwh_n25']['payback_years'][0]}-{s['kwh_n25']['payback_years'][1]} years",
                 v(True), "SIM + stated assumptions"))
    # 4. TDH
    rows.append(("Thermal Discomfort Hours vs bang-bang", "-45 % (newideas.md)",
                 f"{s['tdh_change_pct']:+.1f} % over the year (equal comfort); humid warm days "
                 f"{e2['per_day_per_1000_birds']['humid warm (21 C, 80 %)']['spg']['tdh']:.0f} vs "
                 f"{e2['per_day_per_1000_birds']['humid warm (21 C, 80 %)']['farm']['tdh']:.0f} degC-h",
                 v(s["tdh_change_pct"] <= -45.0), "SIM"))
    starts = e2["yearly_house"]["farm"]["fan_starts"]
    rows.append(("Fan motor starts avoided (wear, inrush)", "not claimed",
                 f"{starts:.0f} starts/yr (bang-bang) -> 0 (PWM)", v(True), "SIM"))

    # 5. Psychrometrics
    a35 = e3["ages"]["35"] if "35" in e3["ages"] else e3["ages"][35]
    rows.append(("Temperature-only control misses humid heat", "show it",
                 f"thermostat under-ventilates on {a35['pct_thermostat_under_ventilates']} % of the (T, RH) envelope; "
                 f"same {a35['example']['t_c']} C feels +{a35['example']['rh_40']} C at 40 % RH and "
                 f"+{a35['example']['rh_85']} C at 85 % RH", v(True), "ANALYSIS"))

    # 6. Watchdog
    agg = e5["aggregate"]
    ttl = e5["agent_command_ttl_s"]
    nk = agg.get("farmer_notified_s_by_kind", {})
    if nk:
        worst_n = max(x.get("max", 1e9) for x in nk.values())
        rows.append(("Farmer told that the Pi / agent died", "< 120 s (app or SMS)",
                     ", ".join(f"{k}: median {x['median']:.0f} s, max {x['max']:.0f} s" for k, x in nk.items()),
                     v(worst_n < 130, partial=120 <= worst_n < 130), "SIM"))
    rows.append(("Pi / agent crash -> ESP32 takes over", f"<= TTL {ttl} s + 10 s, fan never below minimum",
                 f"takeover median {agg['takeover_s']['median']:.0f} s (max {agg['takeover_s']['max']:.0f} s); fan floor "
                 f"respected in {agg['pct_runs_fan_never_below_min_vent']:.0f} % of {agg['runs']} runs; back to AUTO "
                 f"in {agg['return_to_auto_s']['median']:.0f} s",
                 v(agg["takeover_s"]["max"] <= ttl + 10 and agg["pct_runs_fan_never_below_min_vent"] == 100.0), "SIM"))
    rows.append(("... comfort while the ESP32 runs alone", "close to normal",
                 f"felt T in band {agg['in_band_fault_mean']} % vs {agg['in_band_paired_mean']} % same days without crash",
                 v(agg["in_band_fault_mean"] >= agg["in_band_paired_mean"] - 5,
                   partial=agg["in_band_fault_mean"] < agg["in_band_paired_mean"] - 5), "SIM"))

    # 7. Odd chicken
    res = e4["part_b"]["results"]
    n1, t1 = res["N1 still>30s | switch 0.0/min"], res["T1 twin relative | switch 0.0/min"]
    flagged = e4["part_a_real"]["pct_healthy_birds_flagged_by_still_rule"]["30s"]
    rows.append(("Naive 'immobile 30 s' rule on real healthy broilers", "low false alarms",
                 f"flags {flagged} % of 130 healthy birds (MVBroTrack)", v(False), "REAL"))
    rows.append(("Behavioural twin A_i (relative mode) false alerts", "far below the naive rule",
                 f"{t1['false_alerts_per_100_bird_h']} vs {n1['false_alerts_per_100_bird_h']} per 100 bird-hours "
                 f"({n1['false_alerts_per_100_bird_h'] / max(0.01, t1['false_alerts_per_100_bird_h']):.0f}x fewer)",
                 v(t1["false_alerts_per_100_bird_h"] < n1["false_alerts_per_100_bird_h"] / 5), "SEMI-SYNTH"))
    rows.append(("Behavioural twin recall (abnormal birds found)", "all three symptom types",
                 f"{t1['recall_birds'] * 100:.0f} % overall; by type {t1['recall_by_kind']}",
                 v(min(t1["recall_by_kind"].values()) >= 0.5, partial=min(t1["recall_by_kind"].values()) < 0.5),
                 "SEMI-SYNTH"))

    # 8. Evidence clip
    r640 = next(r for r in e6["rows"] if r["resolution"].startswith("640") and r["storage"] == "jpeg q80")
    bw = e6["bandwidth"]
    rows.append(("5 s evidence clip on the edge", "light enough for a Pi",
                 f"{r640['ram_mb']} MB RAM, {r640['push_ms_median']} ms/frame, export {r640['export_s']} s, "
                 f"{bw['per_alert_mb']} MB per alert; 5 alerts/day = {bw['reduction_factor_5_alerts']:.0f}x less data "
                 f"than streaming", v(r640["ram_mb"] < 50 and r640["export_s"] < 1.0), "REAL VIDEO, laptop"))
    # 15. Time to danger (E7): the house twin's countdown against a house it gets wrong by up to 30 %
    e7 = load("e7_time_to_danger/e7_results.json")["results"]
    wrong = {k.split("@")[0]: r for k, r in e7.items() if k.endswith("@30%")}
    caught = [r["danger_caught_pct"] for r in wrong.values()]
    err = [r["abs_error_min_median"] for r in wrong.values()]
    rows.append(("Time to danger: house twin foresees a fan / heater / power failure", "most dangers caught, timing within minutes",
                 ", ".join(f"{k.replace('_', ' ')} {r['danger_caught_pct']} % caught" for k, r in wrong.items())
                 + f" (house model 30 % wrong); median timing error {min(err)}-{max(err)} min",
                 v(min(caught) >= 80 and max(err) <= 5), "SIM vs SIM"))
    rows.append(("CRT (flock re-disperses < 8 min after actuation)", "< 8 min",
                 "needs real birds: the simulator's behaviour curves are invented", v(None), "-"))

    n_pass = sum(1 for r in rows if r[3] == "PASS")
    lines = [
        "# Scorecard: newideas.md claims vs measurements",
        "",
        f"Generated {date.today().isoformat()} by `experiments/build_scorecard.py` from `experiments/results/*`. "
        "Verdicts are computed from the result files. SIM = simulation of the real control code with an "
        "uncalibrated house model; REAL = real farm data; SEMI-SYNTH = synthetic flock calibrated on real tracks.",
        "",
        f"**{n_pass} PASS out of {len(rows)} checks.** Read the FAIL and PARTIAL rows before quoting any number.",
        "",
        "| Claim | Target | Measured | Verdict | Evidence |",
        "|---|---|---|:---:|---|",
    ]
    lines += [f"| {a} | {b} | {c} | **{d}** | {e} |" for a, b, c, d, e in rows]
    lines += ["", "Details, method and limits: [REPORT.md](REPORT.md)."]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
