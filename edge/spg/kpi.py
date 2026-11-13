"""Pilot KPIs computed only from logs (telemetry + events + SMS), so the same code runs on
simulated runs and on the real pilot data. Reports regulation quality, response time and
alerting only: the pilot cannot show growth or mortality effects."""
from __future__ import annotations

import statistics

from .climate import StressIndex
from .config import AgeCurve
from .timeutil import iso, parse_iso

ALERT_TARGET_S = 120.0

FAULT_EXPECTED_EVENTS = {
    "fan_failure": ("fan_stopped",),
    "power_cut": ("power_loss",),
    "heater_failure": ("cold_stress", "cold_emergency"),
    "agent_crash": ("fallback_mode",),
    "edge_down": ("edge_silent", "fallback_mode"),
    "sensor_stuck": ("sensor_degraded", "sensor_failure"),
    "sensor_dropout": ("sensor_degraded", "sensor_failure"),
    "sensor_spike": ("sensor_degraded", "sensor_failure"),
    "tach_dead": ("fan_stopped",),
    "gsm_down": ("sms_unavailable",),
}


def _kpi_t(t: dict) -> float | None:
    """Temperature for the KPIs: the independent reference probe (t_ref_c) when it is present
    and valid, else the fused control probes. Error is always taken against the age target."""
    ref = t.get("t_ref_c")
    return ref if ref is not None else t.get("t_air_c")


def _stats(xs: list[float]) -> dict:
    if not xs:
        return {"n": 0}
    xs = sorted(xs)
    p95 = xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]
    return {"n": len(xs), "median": round(statistics.median(xs), 1), "p95": round(p95, 1),
            "max": round(xs[-1], 1), "mean": round(statistics.fmean(xs), 1)}


def compute_kpis(telemetry: list[dict], events: list[dict], sms: list[dict], stress: StressIndex,
                 sample_period_s: float, curve: AgeCurve, decisions: list[dict] | None = None) -> dict:
    n = len(telemetry)
    valid = [t for t in telemetry if _kpi_t(t) is not None and t["rh_pct"] is not None]
    n_ref = sum(1 for t in valid if t.get("t_ref_c") is not None)
    idx_in = t_in = rh_in = both_in = 0
    errs, abs_errs = [], []
    for t in valid:
        tgt = curve.at(t["age_days"])
        temp = _kpi_t(t)
        _, e = stress.error(temp, t["rh_pct"], tgt.target_c)
        i_ok = -tgt.band_low_c <= e <= tgt.band_high_c
        r_ok = tgt.rh_min <= t["rh_pct"] <= tgt.rh_max
        idx_in += i_ok
        t_in += tgt.t_low <= temp <= tgt.t_high
        rh_in += r_ok
        both_in += i_ok and r_ok
        errs.append(e)
        abs_errs.append(abs(e))
    hours = n * sample_period_s / 3600.0
    pct = lambda k: round(100.0 * k / len(valid), 1) if valid else None  # noqa: E731

    modes = {m: sum(1 for t in telemetry if t["mode"] == m) for m in ("AUTO", "MANUAL", "FALLBACK")}
    alerted = [e for e in events if e.get("alerted_at")]
    det_to_alert = [parse_iso(e["alerted_at"]) - parse_iso(e["onset_at"]) for e in alerted]
    alert_to_phone = [parse_iso(e["delivered_at"]) - parse_iso(e["alerted_at"])
                      for e in alerted if e.get("delivered_at")]
    verdicts = [e["verdict"]["value"] for e in events]
    by_type: dict[str, int] = {}
    for e in events:
        by_type[e["type"]] = by_type.get(e["type"], 0) + e.get("occurrences", 1)
    outcomes = [e["outcome"]["status"] for e in events if e["source"] in ("agent", "controller")]

    return {
        "samples": n,
        "samples_without_valid_sensor": n - len(valid),
        "regulation": {
            "pct_time_felt_t_in_band": pct(idx_in),
            "pct_time_air_t_in_band": pct(t_in),
            "pct_time_rh_in_band": pct(rh_in),
            "pct_time_in_band_felt_t_and_rh": pct(both_in),
            "target_pct_time_in_band": 90.0,
            "mean_error_c": round(statistics.fmean(errs), 2) if errs else None,
            "mean_abs_error_c": round(statistics.fmean(abs_errs), 2) if abs_errs else None,
            # which probe the temperature KPIs used: the independent reference when present
            "temperature_source": {"reference": n_ref, "control": len(valid) - n_ref},
        },
        "alerting": {
            "detection_to_alert_s": _stats(det_to_alert),
            "pct_alerts_under_2_min": round(100.0 * sum(x < ALERT_TARGET_S for x in det_to_alert) / len(det_to_alert), 1)
            if det_to_alert else None,
            "alert_to_phone_s": _stats(alert_to_phone),
            "events_by_type": by_type,
            "events_pushed": len(alerted),
            "verdicts": {v: verdicts.count(v) for v in ("confirmed", "rejected", "none")},
            "false_alarms_rejected": verdicts.count("rejected"),
            "missed_reported_by_farmer": by_type.get("farmer_reported", 0),
            "climate_or_fault_events_not_recovered": outcomes.count("not_recovered"),
            "sms_sent": len(sms),
        },
        "operation": {
            "fan_runtime_h": round(sum(1 for t in telemetry if t["fan_running"]) * sample_period_s / 3600, 2),
            "mean_fan_pct": round(statistics.fmean(t["fan_pct"] for t in telemetry), 1) if telemetry else None,
            "pct_time_by_mode": {m: round(100.0 * c / n, 1) if n else None for m, c in modes.items()},
            "agent_stage_changes_per_h": round(sum(d["changed"] for d in decisions) / hours, 2)
            if decisions and hours else None,
            "fallback_entries": by_type.get("fallback_mode", 0),
            "manual_interventions": by_type.get("manual_override", 0),
        },
    }


def fault_detection(faults: list[dict], start_ts: float, events: list[dict], sms: list[dict]) -> list[dict]:
    """Simulation only: latency from the injected fault (ground truth) to detection, alert, SMS."""
    out = []
    for f in faults:
        expected = FAULT_EXPECTED_EVENTS.get(f["kind"])
        if not expected:
            continue
        t0 = start_ts + f["at_h"] * 3600
        cands = sorted((e for e in events if e["type"] in expected and parse_iso(e["detected_at"]) >= t0 - 1),
                       key=lambda e: e["detected_at"])
        first_sms = sorted(parse_iso(s["ts"]) for s in sms if s["alarm"] in expected and parse_iso(s["ts"]) >= t0)
        rec = {"fault": f["kind"], "at_h": f["at_h"], "expected": list(expected), "detected": bool(cands)}
        if cands:
            e = cands[0]
            rec["event_type"] = e["type"]
            rec["detect_s"] = round(parse_iso(e["detected_at"]) - t0, 1)
            rec["alert_s"] = round(parse_iso(e["alerted_at"]) - t0, 1) if e["alerted_at"] else None
            rec["phone_s"] = round(parse_iso(e["delivered_at"]) - t0, 1) if e["delivered_at"] else None
        rec["sms_s"] = round(first_sms[0] - t0, 1) if first_sms else None
        out.append(rec)
    return out


def compute_kpis_by_mode(telemetry: list[dict], events: list[dict], sms: list[dict], stress: StressIndex,
                         sample_period_s: float, curve: AgeCurve, schedule, decisions: list[dict] | None = None
                         ) -> dict:
    """KPIs per trial mode (A, C) with transition minutes and out-of-trial data excluded, plus one
    line per half-day period (with the outdoor temperature, as the note asks). Describes the
    results only: 5 birds over ~10 days allow no statistical test, and the success thresholds
    are fixed with the partner before the trials (D9), not here."""
    if not getattr(schedule, "enabled", False):
        return {"enabled": False}
    decisions = decisions or []

    def split(recs, ts_key):
        out = {"A": [], "C": []}
        excluded = outside = 0
        for r in recs:
            lab = schedule.label(parse_iso(r[ts_key]))
            if lab["ac_mode"] is None:
                outside += 1
            elif lab["ac_transition"]:
                excluded += 1
            else:
                out[lab["ac_mode"]].append(r)
        return out, excluded, outside

    tel, tel_excl, tel_out = split(telemetry, "ts")
    evs, ev_excl, _ = split(events, "detected_at")
    sm, _, _ = split(sms, "ts")
    dec, _, _ = split(decisions, "ts")
    by_mode = {m: compute_kpis(tel[m], evs[m], sm[m], stress, sample_period_s, curve, decisions=dec[m])
               for m in ("A", "C")}

    periods = []
    for p in schedule.periods():
        in_p = [t for t in telemetry if p.start <= parse_iso(t["ts"]) < p.end]
        kept = [t for t in in_p if parse_iso(t["ts"]) >= p.transition_end]
        outs = [t["t_out_c"] for t in in_p if t.get("t_out_c") is not None]
        k = compute_kpis(kept, [], [], stress, sample_period_s, curve) if kept else None
        periods.append({
            "index": p.index, "day": p.day, "mode": p.mode, "start": iso(p.start), "end": iso(p.end),
            "samples": len(kept), "transition_samples_excluded": len(in_p) - len(kept),
            "pct_time_felt_t_in_band": k["regulation"]["pct_time_felt_t_in_band"] if k else None,
            "mean_error_c": k["regulation"]["mean_error_c"] if k else None,
            "t_out_mean_c": round(statistics.fmean(outs), 2) if outs else None,
        })

    def delta(key):
        a, c = by_mode["A"]["regulation"][key], by_mode["C"]["regulation"][key]
        return None if a is None or c is None else round(c - a, 2)

    return {
        "enabled": True,
        "by_mode": by_mode,
        "difference_c_minus_a": {k: delta(k) for k in ("pct_time_felt_t_in_band", "pct_time_air_t_in_band",
                                                       "mean_error_c", "mean_abs_error_c")},
        "excluded": {"transition_samples": tel_excl, "outside_trial_samples": tel_out,
                     "transition_events": ev_excl},
        "periods": periods,
        "note": "descriptive only (n = 5 birds); success thresholds are fixed before the trials (D9)",
    }
