"""Step 11: the behaviour correction is bounded, needs the temperature's agreement, and only runs in C half-days."""
import random
from pathlib import Path

import pytest

from spg.agent.l3 import BehaviourLayer
from spg.agent.rules import RuleAgent
from spg.climate import StressIndex
from spg.schemas import errors
from spg.sim.runner import Simulation, load_scenario
from spg.timeutil import iso

SCEN = Path(__file__).resolve().parents[1] / "scenarios"
T0 = 1_796_000_000.0
AGE = 21.0                      # target 22, band 20.5..24


@pytest.fixture
def stress(cfg):
    return StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct)


def snap(p=0.0, d=0.0, h=0.0, a=0.3, status="ok"):
    return {"status": status, "ts": iso(T0), "age_s": 0, "bird_count": 5, "panting_score": p, "at_walls_ratio": d,
            "huddling_index": h, "activity_index": a}


def tel(t, mode="AUTO", rh=50.0, age=AGE):
    return {"t_air_c": t, "rh_pct": rh, "fan_pct": 30.0, "mode": mode, "age_days": age, "sensor_status": "ok"}


class Rig:
    def __init__(self, cfg, stress, mode="active", ac="C"):
        self.agent = RuleAgent(1, cfg.agent, cfg.age_curve, stress, 120)
        self.layer = BehaviourLayer(cfg.agent, cfg.age_curve, mode=mode)
        self.ac, self.now, self.changes = ac, T0, []

    def step(self, t, s, **kw):
        self.now += 30
        tl = tel(t, **kw)
        base_dec, cmd = self.agent.step(tl, self.now)
        base = base_dec["stage"]
        base_dec["ac_mode"] = self.ac
        self.changes += self.layer.step(base_dec, cmd, tl, s, self.agent, self.now)
        return base, base_dec, cmd

    def run(self, n, t, s, **kw):
        out = None
        for _ in range(n):
            out = self.step(t, s, **kw)
        return out


HOT = snap(p=0.9, d=0.9, a=0.6)
SETTLE = 12                     # long enough for the persistence windows


def test_panting_with_warm_air_adds_one_stage(cfg, stress):
    base, dec, cmd = Rig(cfg, stress).run(SETTLE, 25.5, HOT)       # error +3.5
    assert cmd["stage"] == min(base + 1, 5)
    r = Rig(cfg, stress)
    base, dec, cmd = r.run(SETTLE, 23.3, HOT)                      # error +1.3, room for one more stage
    assert base < 5 and cmd["stage"] == base + 1
    assert dec["level"] == "L3-behaviour" and dec["base_stage"] == base and dec["l3"]["applied"] is True
    assert dec["fan_pct"] == cmd["fan_pct"] == r.agent.stage_pct[base + 1]
    assert errors("decision", dec) == []


def test_a_brief_behaviour_does_not_count(cfg, stress):
    base, _, cmd = Rig(cfg, stress).run(2, 23.3, HOT)              # 60 s only
    assert cmd["stage"] == base


def test_behaviour_without_temperature_only_makes_an_observation(cfg, stress):
    r = Rig(cfg, stress)
    base, dec, cmd = r.run(SETTLE, 22.0, HOT)                      # right on target
    assert cmd["stage"] == base and dec["l3"]["correction"] == 0
    assert [c.type for c in r.changes if c.active] == ["behaviour_not_climate"]


def test_never_more_ventilation_below_the_band(cfg, stress):
    r = Rig(cfg, stress)
    for t in (20.3, 19.0, 15.0):
        base, dec, cmd = r.run(SETTLE, t, HOT)
        assert cmd["stage"] == base == 0 and dec["l3"]["correction"] <= 0


def test_never_more_ventilation_just_on_the_cold_side(cfg, stress):
    base, dec, cmd = Rig(cfg, stress).run(SETTLE, 21.4, HOT)       # error -0.6, in the band
    assert cmd["stage"] == base


def test_a_correction_is_dropped_at_once_when_it_turns_cold(cfg, stress):
    r = Rig(cfg, stress)
    r.run(SETTLE, 23.3, HOT)
    base, dec, cmd = r.step(20.0, HOT)
    assert cmd["stage"] == base


def test_huddling_on_the_warm_side_of_comfort_takes_one_stage_off(cfg, stress):
    r = Rig(cfg, stress)
    r.run(4, 22.8, snap())                                         # base climbs a little
    base, dec, cmd = r.run(14, 22.45, snap(h=0.9))                 # error +0.45
    assert base >= 1 and cmd["stage"] == base - 1


def test_huddling_with_warm_air_only_makes_an_observation(cfg, stress):
    r = Rig(cfg, stress)
    base, dec, cmd = r.run(14, 23.5, snap(h=0.9))
    assert cmd["stage"] == base
    assert any(c.active and c.type == "behaviour_not_climate" for c in r.changes)


@pytest.mark.parametrize("status", ["stale", "bad_quality", "no_data", "count_mismatch"])
def test_without_good_vision_there_is_no_correction(cfg, stress, status):
    r = Rig(cfg, stress)
    r.run(SETTLE, 23.3, HOT)
    none = snap(status=status, p=None, d=None, h=None, a=None)
    base, dec, cmd = r.run(8, 23.3, none)
    assert cmd["stage"] == base and dec["l3"]["correction"] == 0


def test_indices_that_are_null_are_no_evidence(cfg, stress):
    base, dec, cmd = Rig(cfg, stress).run(SETTLE, 23.3, snap(p=None, d=None, h=None, a=0.9))
    assert cmd["stage"] == base


@pytest.mark.parametrize("ac, mode", [("A", "active"), (None, "active"), ("C", "shadow")])
def test_it_is_applied_only_in_c_half_days_in_active_mode(cfg, stress, ac, mode):
    r = Rig(cfg, stress, mode=mode, ac=ac)
    base, dec, cmd = r.run(SETTLE, 23.3, HOT)
    assert cmd["stage"] == base and dec["l3"]["applied"] is False and dec["l3"]["proposed"] == 1


def test_manual_mode_is_left_alone(cfg, stress):
    base, dec, cmd = Rig(cfg, stress).run(SETTLE, 23.3, HOT, mode="MANUAL")
    assert cmd["stage"] == base and dec["l3"]["correction"] == 0


def test_no_valid_sensor_means_no_correction(cfg, stress):
    r = Rig(cfg, stress)
    r.now += 30
    tl = {**tel(None), "rh_pct": None}
    dec, cmd = r.agent.step(tl, r.now)
    dec["ac_mode"] = "C"
    assert r.layer.step(dec, cmd, tl, HOT, r.agent, r.now) == [] and cmd is None


def test_property_the_correction_never_exceeds_one_stage(cfg, stress):
    for seed in range(30):
        rng = random.Random(seed)
        r = Rig(cfg, stress)
        t = 22.0
        for _ in range(240):
            t = max(14.0, min(32.0, t + rng.gauss(0, 0.4)))
            s = snap(p=rng.choice([0.0, 0.5, 1.0]), d=rng.choice([0.0, 0.7, 1.0]), h=rng.choice([0.0, 0.7, 1.0]), a=rng.random())
            if rng.random() < 0.05:
                s = snap(status="stale", p=None, d=None, h=None, a=None)
            base, dec, cmd = r.step(t, s, age=rng.choice([3.0, 12.0, 21.0]))
            assert abs(cmd["stage"] - base) <= 1
            target = cfg.age_curve.at(dec["age_days"])
            if t < target.t_low:
                assert cmd["stage"] <= base


def run(name, cfg):
    return Simulation(load_scenario(SCEN / f"{name}.yaml"), cfg).run()


def corrections(r):
    return [d["l3"]["correction"] for d in r.decisions if d["l3"]["applied"]]


def test_heat_panting_scenario_gets_one_more_stage_and_only_in_c(cfg):
    r = run("heat_panting", cfg)
    assert 1 in corrections(r)
    assert all(abs(d["stage"] - d.get("base_stage", d["stage"])) <= 1 for d in r.decisions)
    assert all(d["ac_mode"] == "C" for d in r.decisions if d["l3"]["applied"])
    assert all(errors("decision", d) == [] for d in r.decisions)


def test_false_panting_scenario_only_makes_an_observation(cfg):
    r = run("false_panting", cfg)
    assert not any(corrections(r))
    assert "behaviour_not_climate" in r.kpis["alerting"]["events_by_type"]
    assert r.kpis["alerting"]["events_pushed"] == 0


def test_huddle_cold_scenario_never_adds_ventilation(cfg):
    r = run("huddle_cold", cfg)
    assert 1 not in corrections(r)
    assert any(d["inputs"]["behaviour"].get("huddling_index", 0) and d["inputs"]["behaviour"]["huddling_index"] > 0.6 for d in r.decisions)
    for d in r.decisions:
        assert d["stage"] <= d.get("base_stage", d["stage"])
