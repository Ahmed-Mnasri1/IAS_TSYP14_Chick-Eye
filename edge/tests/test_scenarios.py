"""Closed-loop scenario tests on the simulator: system-level properties, not exact numbers."""
from pathlib import Path

import pytest

from spg.schemas import errors
from spg.sim.runner import Simulation, load_scenario

SCEN = Path(__file__).resolve().parents[1] / "scenarios"
_cache: dict = {}


def run(name, cfg):
    if name not in _cache:
        _cache[name] = Simulation(load_scenario(SCEN / f"{name}.yaml"), cfg).run()
    return _cache[name]


def first(events, type_):
    return next((e for e in events.values() if e["type"] == type_), None)


def test_all_scenarios_load():
    names = [p.stem for p in SCEN.glob("*.yaml")]
    assert len(names) >= 9


def test_warm_day_meets_band_target_without_oscillation(cfg):
    r = run("warm_day_regulation", cfg)
    assert r.kpis["regulation"]["pct_time_felt_t_in_band"] >= 90
    assert r.kpis["operation"]["agent_stage_changes_per_h"] < 2
    assert r.kpis["alerting"]["events_pushed"] == 0


def test_winter_chicks_are_never_chilled(cfg):
    r = run("winter_brooding", cfg)
    margin = cfg.safety["limits"]["cold_lockout_margin_c"]
    for t in r.telemetry:
        tgt = cfg.age_curve.at(t["age_days"])
        if t["t_air_c"] < tgt.target_c - margin:
            assert t["fan_pct"] <= tgt.min_vent_pct + 0.05 or "SLEW_LIMIT" in t["overrides"]
        assert t["fan_pct"] <= tgt.max_fan_pct + 0.05
    for d in r.decisions:     # agent side: felt cold -> minimum ventilation
        if d["error_c"] is not None and d["error_c"] < -(d["target_c"] - d["band_c"][0]):
            assert d["stage"] == 0
    assert r.kpis["regulation"]["pct_time_air_t_in_band"] >= 90
    assert "cold_stress" not in r.kpis["alerting"]["events_by_type"]


def test_fan_failure_detected_and_alerted_under_2_min(cfg):
    r = run("fan_failure", cfg)
    f = r.kpis["fault_detection"][0]
    assert f["detected"] and f["alert_s"] < 120 and f["phone_s"] < 120
    assert f["sms_s"] is not None      # farmer acks after 10 min -> SMS went out


def test_power_cut_offline_reaches_farmer_by_sms(cfg):
    r = run("power_cut_offline", cfg)
    f = r.kpis["fault_detection"][0]
    assert f["detected"] and f["sms_s"] < 60
    assert first(r.events, "power_loss")["delivered_at"] is not None   # app catches up when internet returns


def test_agent_crash_falls_back_and_returns_to_auto(cfg):
    r = run("agent_crash", cfg)
    modes = [t["mode"] for t in r.telemetry]
    assert "FALLBACK" in modes and modes[-1] == "AUTO"
    assert r.kpis["fault_detection"][0]["detected"]


def test_sensor_faults_never_leave_fan_below_min_vent(cfg):
    r = run("sensor_faults", cfg)
    for t in r.telemetry:
        assert t["fan_pct"] >= cfg.age_curve.at(t["age_days"]).min_vent_pct - 0.05   # telemetry rounds to 0.1
    assert all(f["detected"] for f in r.kpis["fault_detection"])
    assert "heat_emergency" not in r.kpis["alerting"]["events_by_type"]   # spike must not trigger it


def test_manual_override_is_logged_and_released(cfg):
    r = run("manual_override", cfg)
    ev = first(r.events, "manual_override")
    assert ev and ev["cleared_at"]
    assert r.telemetry[-1]["mode"] == "AUTO"


def test_heater_failure_raises_cold_alarms_and_sms(cfg):
    r = run("heater_failure_night", cfg)
    types = r.kpis["alerting"]["events_by_type"]
    assert "cold_stress" in types and "cold_emergency" in types
    assert any(s["alarm"] == "cold_emergency" for s in r.sms)


def test_cold_without_farm_heater_keeps_min_vent_and_alerts(cfg):
    r = run("cold_no_heater", cfg)
    for t in r.telemetry:
        assert t["fan_pct"] <= cfg.age_curve.at(t["age_days"]).min_vent_pct + 0.05
    assert "cold_emergency" in r.kpis["alerting"]["events_by_type"]
    assert any(s["alarm"] == "cold_emergency" for s in r.sms)
    assert r.kpis["farm_heater_runtime_h"] == 0


def test_heat_wave_goes_full_fan_and_escalates(cfg):
    r = run("heat_wave", cfg)
    assert r.kpis["operation"]["mean_fan_pct"] > 90
    assert r.kpis["alerting"]["climate_or_fault_events_not_recovered"] >= 1


@pytest.mark.parametrize("name", ["fan_failure", "sensor_faults", "manual_override"])
def test_every_message_matches_its_schema(cfg, name):
    r = run(name, cfg)
    for kind, recs in [("telemetry", r.telemetry), ("decision", r.decisions), ("agent_command", r.commands),
                       ("alarm", r.alarms), ("event", r.event_updates), ("vision", r.vision)]:
        for rec in recs:
            assert errors(kind, rec) == [], (kind, rec)


def test_every_decision_is_explained(cfg):
    r = run("fan_failure", cfg)
    assert all(d["reasons"] and d["explanation"] for d in r.decisions)
