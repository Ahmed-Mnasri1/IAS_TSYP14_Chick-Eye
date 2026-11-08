"""KPIs on the reference probe and per trial mode (A vs C), transitions excluded."""
import copy
from pathlib import Path

import pytest

from spg.agent.scheduler import ModeScheduler
from spg.kpi import compute_kpis, compute_kpis_by_mode
from spg.schemas import errors
from spg.sim.runner import Simulation, load_scenario
from spg.timeutil import iso, parse_iso

from .conftest import T0

SCEN = Path(__file__).resolve().parents[1] / "scenarios"
TRIAL = {"enabled": True, "start_date": "2026-11-21", "days": 2, "half_day_start_h": [8, 20],
         "utc_offset_h": 1, "first_mode": "A", "transition_exclude_min": 30}
START = parse_iso("2026-11-21T07:00:00Z")      # 08:00 local


def sample(ts, cfg, err_c=0.0, t_ref=None, t_out=None, age=8.0):
    tgt = cfg.age_curve.at(age)
    rh = cfg.age_curve.reference_rh_pct            # at the reference RH, felt error == air error
    return {"ts": iso(ts), "zone": 1, "mode": "AUTO", "age_days": age, "target_c": tgt.target_c,
            "t_air_c": tgt.target_c + err_c, "rh_pct": rh, "t_ref_c": t_ref, "t_out_c": t_out,
            "fan_pct": 20.0, "fan_running": True}


# ----------------------------------------------------------------------------- reference probe
def test_kpis_use_the_reference_probe_when_present(cfg, stress):
    tgt = cfg.age_curve.at(8.0)
    # control probe reads 3 C too warm, the independent reference says the birds are on target
    tel = [sample(T0 + 10 * i, cfg, err_c=3.0, t_ref=tgt.target_c) for i in range(10)]
    k = compute_kpis(tel, [], [], stress, 10, cfg.age_curve)
    assert k["regulation"]["pct_time_felt_t_in_band"] == 100.0
    assert k["regulation"]["mean_error_c"] == 0.0
    assert k["regulation"]["temperature_source"] == {"reference": 10, "control": 0}


def test_without_reference_the_control_probe_is_used(cfg, stress):
    tel = [sample(T0 + 10 * i, cfg, err_c=3.0) for i in range(4)] + \
          [sample(T0 + 50, cfg, err_c=3.0, t_ref=cfg.age_curve.at(8.0).target_c)]
    k = compute_kpis(tel, [], [], stress, 10, cfg.age_curve)
    assert k["regulation"]["temperature_source"] == {"reference": 1, "control": 4}
    assert k["regulation"]["pct_time_felt_t_in_band"] == 20.0


# ----------------------------------------------------------------------------- per mode
@pytest.fixture
def two_days(cfg):
    """Every 10 s over the 2-day trial plus 1 h before: A periods on target, C periods 2 C warm."""
    s = ModeScheduler.from_config(TRIAL)
    tel = []
    for i in range(int((48 + 1) * 360)):
        ts = START - 3600 + 10 * i
        mode = s.mode_at(ts)
        tel.append(sample(ts, cfg, err_c=2.0 if mode == "C" else 0.0, t_out=15.0 if mode == "A" else 25.0))
    return s, tel


def test_per_mode_kpis_split_and_exclude_correctly(cfg, stress, two_days):
    s, tel = two_days
    k = compute_kpis_by_mode(tel, [], [], stress, 10, cfg.age_curve, s)
    assert k["enabled"]
    # transitions: start of trial (A), A->C, (C->C none), C->A: 3 x 30 min of 10 s samples
    assert k["excluded"]["transition_samples"] == 3 * 180
    assert k["excluded"]["outside_trial_samples"] == 360            # the hour before the trial
    assert k["by_mode"]["A"]["samples"] == 2 * 4320 - 2 * 180       # 2 periods, 2 with a transition
    assert k["by_mode"]["C"]["samples"] == 2 * 4320 - 180           # C->C boundary keeps its samples
    assert k["by_mode"]["A"]["regulation"]["mean_error_c"] == 0.0
    assert k["by_mode"]["C"]["regulation"]["mean_error_c"] == 2.0
    assert k["difference_c_minus_a"]["mean_error_c"] == 2.0          # error vs the age target, not raw T


def test_per_period_lines_carry_outdoor_temperature(cfg, stress, two_days):
    s, tel = two_days
    ps = compute_kpis_by_mode(tel, [], [], stress, 10, cfg.age_curve, s)["periods"]
    assert [p["mode"] for p in ps] == ["A", "C", "C", "A"]
    assert [p["transition_samples_excluded"] for p in ps] == [180, 180, 0, 180]
    assert [p["t_out_mean_c"] for p in ps] == [15.0, 25.0, 25.0, 15.0]


def test_events_in_a_transition_are_excluded(cfg, stress, two_days):
    s, tel = two_days
    ev = lambda ts: {"type": "heat_stress", "source": "agent", "onset_at": iso(ts), "detected_at": iso(ts),  # noqa
                     "alerted_at": iso(ts), "delivered_at": None, "verdict": {"value": "none"},
                     "outcome": {"status": "recovered"}, "occurrences": 1}
    events = [ev(START + 600), ev(START + 2 * 3600), ev(START + 13 * 3600)]   # transition, A, C
    k = compute_kpis_by_mode(tel, events, [], stress, 10, cfg.age_curve, s)
    assert k["excluded"]["transition_events"] == 1
    assert k["by_mode"]["A"]["alerting"]["events_by_type"] == {"heat_stress": 1}
    assert k["by_mode"]["C"]["alerting"]["events_by_type"] == {"heat_stress": 1}


def test_disabled_schedule_reports_nothing(cfg, stress, two_days):
    _, tel = two_days
    assert compute_kpis_by_mode(tel, [], [], stress, 10, cfg.age_curve, ModeScheduler.from_config(None)) == \
        {"enabled": False}


# ----------------------------------------------------------------------------- closed loop
_run: dict = {}


def trial_run(cfg):
    if "r" not in _run:
        _run["r"] = Simulation(load_scenario(SCEN / "ac_comparison.yaml"), cfg).run()
    return _run["r"]


def test_trial_scenario_reports_per_mode_kpis_on_the_reference_probe(cfg):
    r = trial_run(cfg)
    k = r.kpis["by_mode"]
    assert k["enabled"] and [p["mode"] for p in k["periods"]] == ["A", "C", "C", "A"]
    for m in ("A", "C"):
        src = k["by_mode"][m]["regulation"]["temperature_source"]
        assert src["control"] == 0 and src["reference"] > 0
    assert all(p["t_out_mean_c"] is not None for p in k["periods"])
    # until L3 (Step 11) C behaves like A
    assert abs(k["difference_c_minus_a"]["pct_time_felt_t_in_band"]) <= 15


def test_decisions_are_labelled_and_messages_valid(cfg):
    r = trial_run(cfg)
    end = parse_iso("2026-11-23T07:00:00Z")          # trial end; the run's last instant is exactly there
    assert {d["ac_mode"] for d in r.decisions if parse_iso(d["ts"]) < end} == {"A", "C"}
    assert all(d["ac_mode"] is None for d in r.decisions if parse_iso(d["ts"]) >= end)
    assert any(d["ac_transition"] for d in r.decisions)
    for kind, recs in (("telemetry", r.telemetry), ("decision", r.decisions)):
        for rec in recs[:200]:
            assert errors(kind, rec) == [], (kind, rec)
    assert all(t["t_ref_c"] is not None and t["t_out_c"] is not None for t in r.telemetry)


def test_probes_never_change_the_control(cfg):
    sc = load_scenario(SCEN / "ac_comparison.yaml")
    sc["duration_h"] = 6
    with_p = Simulation(copy.deepcopy(sc), cfg).run()
    sc.pop("probes")
    without = Simulation(sc, cfg).run()
    assert [t["fan_pct"] for t in with_p.telemetry] == [t["fan_pct"] for t in without.telemetry]
    assert all(t["t_ref_c"] is None and t["t_out_c"] is None for t in without.telemetry)


@pytest.mark.parametrize("fault", ["dropout", "power_on_reset"])
def test_bad_ds18b20_readings_become_null(rig, fault):
    from spg.sim.hal_sim import SimTempProbe
    import random
    r = rig(age=8.0)
    probe = SimTempProbe("ref", lambda: 26.0, random.Random(0))
    r.ctl.hal.ref_probe = probe
    assert r.run(10)["t_ref_c"] is not None
    probe.fault = fault                    # 85.0 C after a power-on reset must not count
    assert r.run(10)["t_ref_c"] is None
