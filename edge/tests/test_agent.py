import copy

import pytest

from spg.agent.monitor import ClimateMonitor, Debounce
from spg.agent.rules import RuleAgent
from spg.config import ConfigError
from spg.schemas import errors

from .conftest import T0

AGE = 21.0


def tel(cfg, t, rh=60.0, age=AGE, mode="AUTO", fan=30.0):
    return {"age_days": age, "t_air_c": t, "rh_pct": rh, "mode": mode, "sensor_status": "ok", "fan_pct": fan}


@pytest.fixture
def agent(cfg, stress):
    return RuleAgent(1, cfg.agent, cfg.age_curve, stress, 120)


def target(cfg, age=AGE):
    return cfg.age_curve.at(age)


def test_in_band_stays_at_minimum_ventilation(cfg, agent):
    tg = target(cfg)
    dec, cmd = agent.step(tel(cfg, tg.target_c), T0)
    assert dec["stage"] == 0 and cmd["fan_pct"] == pytest.approx(tg.min_vent_pct)
    assert "IN_BAND_HOLD" in dec["reasons"]
    assert dec["explanation"]


def test_steps_up_one_stage_at_a_time_with_dwell(cfg, agent):
    tg = target(cfg)
    hot = tg.target_c + tg.band_high_c * 1.5      # far above: wants the top stage
    dec, _ = agent.step(tel(cfg, hot), T0)
    assert dec["stage"] == 1 and dec["desired_stage"] == agent.n_stages
    dec, _ = agent.step(tel(cfg, hot), T0 + 30)   # dwell not elapsed
    assert dec["stage"] == 1 and "DWELL_HOLD" in dec["reasons"]
    dec, _ = agent.step(tel(cfg, hot), T0 + 30 + cfg.agent["staging"]["min_dwell_s"])
    assert dec["stage"] == 2


def test_hysteresis_prevents_oscillation(cfg, agent):
    """Error wobbling around a stage threshold must not toggle the stage."""
    tg = target(cfg)
    thr = cfg.agent["staging"]["up_thresholds"][0] * tg.band_high_c
    now = T0
    agent.step(tel(cfg, tg.target_c + thr + 0.05), now)
    assert agent.stage == 1
    changes = 0
    for i in range(200):
        now += 600   # well past the dwell, so only hysteresis can hold it
        wobble = thr + (0.1 if i % 2 else -0.3)       # stays within the hysteresis band
        dec, _ = agent.step(tel(cfg, tg.target_c + wobble), now)
        changes += dec["changed"]
    assert changes == 0


def test_cold_drops_to_minimum_immediately_and_never_chills(cfg, agent):
    tg = target(cfg)
    hot = tg.target_c + tg.band_high_c * 1.5
    now = T0
    for _ in range(5):
        agent.step(tel(cfg, hot), now)
        now += 600
    assert agent.stage >= 3
    dec, cmd = agent.step(tel(cfg, tg.target_c - tg.band_low_c - 0.5), now + 1)   # no dwell wait
    assert dec["stage"] == 0 and "COLD_MIN_VENT" in dec["reasons"]
    assert cmd["fan_pct"] == pytest.approx(tg.min_vent_pct)


def test_humidity_adds_a_stage_only_when_not_cold(cfg, agent):
    tg = target(cfg)
    dec, _ = agent.step(tel(cfg, tg.target_c - 0.2, rh=tg.rh_max + 10), T0)
    # humid air also raises the felt temperature; with RH extra the stage must be > the temperature-only one
    assert "HUMIDITY_EXTRA_VENT" in dec["reasons"] or dec["desired_stage"] >= 1

    a2 = RuleAgent(1, cfg.agent, cfg.age_curve, agent.stress, 120)
    dec2, _ = a2.step(tel(cfg, tg.target_c - tg.band_low_c - 1.0, rh=tg.rh_max + 10), T0)
    assert dec2["stage"] == 0
    assert "HUMID_BUT_COLD" in dec2["reasons"] and "HUMIDITY_EXTRA_VENT" not in dec2["reasons"]


def test_no_sensor_no_command(cfg, agent):
    dec, cmd = agent.step(tel(cfg, None, rh=None), T0)
    assert cmd is None and dec["fan_pct"] is None and "NO_VALID_SENSOR" in dec["reasons"]


def test_manual_mode_is_advisory(cfg, agent):
    dec, _ = agent.step(tel(cfg, target(cfg).target_c, mode="MANUAL"), T0)
    assert "MANUAL_ACTIVE" in dec["reasons"]


def test_young_chicks_thresholds_scale_with_band(cfg, stress):
    a = RuleAgent(1, cfg.agent, cfg.age_curve, stress, 120)
    tg = cfg.age_curve.at(1)
    dec, _ = a.step(tel(cfg, tg.target_c + 0.5 * tg.band_high_c, age=1), T0)
    assert dec["stage"] == 1   # +0.5 band reacts even though band_high is only 1 C


def test_decision_and_command_match_schemas(cfg, agent):
    dec, cmd = agent.step(tel(cfg, 25.0, rh=75), T0)
    assert errors("decision", dec) == []
    assert errors("agent_command", cmd) == []


def test_bad_staging_config_rejected(cfg, stress):
    bad = copy.deepcopy(cfg.agent)
    bad["staging"]["up_thresholds"] = [0.5, 0.2, 0.6, 0.8, 1.0]
    with pytest.raises(ConfigError):
        RuleAgent(1, bad, cfg.age_curve, stress, 120)


def test_debounce_on_off_delays():
    d = Debounce(60, 120)
    assert d.update(True, 0) is None
    assert d.update(False, 30) is None         # glitch shorter than on-delay: nothing
    assert d.update(True, 40) is None
    assert d.update(True, 100) == "activated" and d.onset == 40
    assert d.update(False, 110) is None
    assert d.update(True, 150) is None         # back before off-delay: stays active
    assert d.update(False, 160) is None
    assert d.update(False, 280) == "cleared"


def test_monitor_reports_heat_with_diagnosis(cfg, stress):
    m = ClimateMonitor(cfg.agent, cfg.age_curve, stress)
    tg = target(cfg)
    hot = tel(cfg, tg.target_c + tg.band_high_c + 2)
    assert m.update(hot, T0) == []
    ch = m.update(hot, T0 + 60)
    assert [c.type for c in ch] == ["heat_stress"] and ch[0].active and ch[0].cause == "hot_air"
    assert ch[0].onset == T0
