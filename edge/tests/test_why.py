"""The "Why?" record saved with each fan decision (spg/agent/why.py): read-only, figures for the app."""
import copy

import pytest

from spg.agent.rules import RuleAgent
from spg.agent.why import RULES, explain, rule_of
from spg.runtime.edge_main import EdgeRuntime
from spg.runtime.bus import LocalBroker
from spg.runtime.topics import Topics
from spg.schemas import errors

from .conftest import T0

AGE = 12.0


def tel(t, rh=60.0, age=AGE, mode="AUTO"):
    return {"age_days": age, "t_air_c": t, "rh_pct": rh, "mode": mode, "sensor_status": "ok", "fan_pct": 30.0}


@pytest.fixture
def agent(cfg, stress):
    return RuleAgent(1, cfg.agent, cfg.age_curve, stress, 120)


def step(agent, t, now, **kw):
    prev = agent.stage
    dec, cmd = agent.step(tel(t, **kw), now)
    return dec, cmd, explain(dec, agent, prev)


def test_hot_names_the_threshold_it_crossed(cfg, agent):
    tg = cfg.age_curve.at(AGE)
    hot = tg.target_c + tg.band_high_c * 1.5
    dec, _, why = step(agent, hot, T0)
    assert why["rule"] == "FELT_T_ABOVE_THRESHOLD"
    assert why["prev_stage"] == 0 and why["stage"] == dec["stage"] == 1
    assert why["fan_pct"] == round(dec["fan_pct"])
    assert why["felt_c"] == pytest.approx(dec["target_c"] + dec["error_c"], abs=0.06)
    assert why["threshold_c"] == pytest.approx(tg.target_c + agent.up[0], abs=0.06)
    assert why["felt_c"] > why["threshold_c"]
    assert why["band_c"] == [round(tg.t_low, 1), round(tg.t_high, 1)]
    assert why["age_days"] == AGE and why["manual"] is False
    assert not errors("decision", {**dec, "why": why})


def test_dwell_hold_wins_over_the_wish_to_go_up(cfg, agent):
    tg = cfg.age_curve.at(AGE)
    hot = tg.target_c + tg.band_high_c * 1.5
    step(agent, hot, T0)
    dec, _, why = step(agent, hot, T0 + 30)
    assert not dec["changed"] and "FELT_T_ABOVE_THRESHOLD" in dec["reasons"]
    assert why["rule"] == "DWELL_HOLD" and why["dwell_s"] == cfg.agent["staging"]["min_dwell_s"]


def test_in_band_cold_humid_and_no_sensor(cfg, agent):
    tg = cfg.age_curve.at(AGE)
    assert step(agent, tg.target_c, T0)[2]["rule"] == "IN_BAND_HOLD"
    assert step(agent, tg.t_low - 2, T0 + 600)[2]["rule"] == "COLD_MIN_VENT"
    a2 = RuleAgent(1, cfg.agent, cfg.age_curve, agent.stress, 120)
    _, _, why = step(a2, tg.target_c + 0.3, T0, rh=tg.rh_max + 15)
    assert why["rule"] in ("HUMIDITY_EXTRA_VENT", "FELT_T_ABOVE_THRESHOLD")
    assert why["rh_max_pct"] == round(tg.rh_max)
    dec, cmd = a2.step({**tel(None), "rh_pct": None}, T0 + 900)
    why = explain(dec, a2, 1)
    assert cmd is None and why["rule"] == "NO_VALID_SENSOR" and why["felt_c"] is None


def test_manual_is_flagged_as_advice(cfg, agent):
    tg = cfg.age_curve.at(AGE)
    assert step(agent, tg.target_c, T0, mode="MANUAL")[2]["manual"] is True


def test_explain_never_changes_the_decision_or_the_agent(cfg, agent):
    tg = cfg.age_curve.at(AGE)
    dec, _ = agent.step(tel(tg.target_c + 3), T0)
    before_dec, before_agent = copy.deepcopy(dec), copy.deepcopy(agent.__dict__)
    explain(dec, agent, 0)
    assert dec == before_dec
    assert {k: v for k, v in agent.__dict__.items() if k not in ("stress", "curve")} == \
        {k: v for k, v in before_agent.items() if k not in ("stress", "curve")}


def test_rule_priority():
    assert rule_of({"reasons": ["FELT_T_ABOVE_THRESHOLD", "HUMIDITY_EXTRA_VENT"], "changed": True}) == \
        "FELT_T_ABOVE_THRESHOLD"
    assert rule_of({"reasons": ["FELT_T_ABOVE_THRESHOLD", "DWELL_HOLD"], "changed": False}) == "DWELL_HOLD"
    assert rule_of({"reasons": [], "changed": True, "l3": {"applied": True, "correction": 1}}) == "L3_BEHAVIOUR"
    assert rule_of({"reasons": ["SOMETHING_NEW"]}) == "HOLD"
    assert len(set(RULES)) == len(RULES)


def test_the_edge_publishes_the_why_with_every_decision(cfg):
    broker = LocalBroker()
    t = Topics(cfg.farm["farm_id"])
    edge = EdgeRuntime(broker.client("edge"), cfg, 1, sim_clock=False)
    got = []
    broker.client("sim").subscribe(t.decision(1), lambda _t, m: got.append(m))
    tg = cfg.age_curve.at(AGE)
    edge.tel = {**tel(tg.target_c + 3), "active_alarms": []}
    edge.step(T0)
    assert got and got[0]["why"]["rule"] == "FELT_T_ABOVE_THRESHOLD"
    assert not errors("decision", got[0])
