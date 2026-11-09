"""L2 predictive agent: the fit, the prediction, the replay against L1, and every fallback to L1."""
import random
import sqlite3
from pathlib import Path

import pytest

from spg.agent.l2 import PredictiveAgent, make_agent, sqlite_loader
from spg.agent.l2_model import L2Model, fit_model
from spg.agent.rules import RuleAgent
from spg.climate import StressIndex
from spg.schemas import errors
from spg.sim.house import House, HouseParams
from spg.sim.runner import Simulation, load_scenario
from spg.timeutil import iso

SCEN = Path(__file__).resolve().parents[1] / "scenarios"
T0 = 1_796_000_100.0       # on a 5-minute boundary, like the fit's time bins
AGE = 21.0                 # target 22 C: the pen sits above it, with the farm's heater off


@pytest.fixture
def stress(cfg):
    return StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct)


def tel(ts, t, fan=20.0, rh=50.0, mode="AUTO", age=AGE):
    return {"ts": iso(ts), "t_air_c": t, "rh_pct": rh, "fan_pct": fan, "mode": mode, "age_days": age,
            "sensor_status": "ok"}


def open_loop_telemetry(cfg, hours=36, seed=1):
    """The real pen model with the fan changed at random, sampled like the controller's telemetry."""
    p = HouseParams(**{**cfg.zone(1)["house"], "farm_heater": "none"})
    house, rng = House(p, 30.0, 40.0), random.Random(seed)
    out, fan, t_out = [], 20.0, 34.0
    for i in range(int(hours * 360)):
        if i % 360 == 0:                   # every hour: the fit needs a steady fan over three samples
            fan = rng.choice([20.0, 40.0, 60.0, 80.0, 100.0])
        # The air around the pen must move, or the pen simply sits at its temperature and nothing
        # shows the time constants. Warm and dry, so that the felt temperature is the air temperature.
        if i % 720 == 0:                   # every 2 h, together with a fan change: the fit skips those samples
            t_out = rng.choice([26.0, 30.0, 34.0, 38.0])
        house.step(10.0, fan_cmd_pct=fan, mains_ok=True, fan_failed=False, heater_failed=False,
                   t_out=t_out, rh_out=25.0, age_days=AGE, n_birds=0, target_c=22.0)
        out.append(tel(T0 + i * 10, round(house.t + rng.gauss(0, 0.04), 2), fan=fan, rh=round(house.rh, 1)))
    return out, p


def true_rates(p):
    c = 1.2 * 1005.0 * p.volume_m3 * p.mass_factor
    return (p.ua_w_per_k + 1.2 * 1005.0 * p.infiltration_m3s) / c, 1.2 * 1005.0 * p.fan_max_flow_m3s / c


def agent(cfg, stress, model=None, load=None):
    a = PredictiveAgent(1, cfg.agent, cfg.age_curve, stress, 120, load_telemetry=load or (lambda start, end: []))
    a.model = model
    if model:
        a.model_at = T0
        a.last_refit = T0
    return a


GOOD = L2Model(k0_per_s=4e-4, k1_per_s=8e-4, r2=0.9, pairs=100)


def test_fit_recovers_the_simulator_parameters(cfg, stress):
    data, p = open_loop_telemetry(cfg)
    k0, k1 = true_rates(p)
    m = fit_model(data, stress, cfg.age_curve, cfg.agent["l2"])
    assert m is not None
    assert m.k0_per_s == pytest.approx(k0, rel=0.25)
    assert m.k1_per_s == pytest.approx(k1, rel=0.25)


def test_fit_refuses_missing_data(cfg, stress):
    assert fit_model([], stress, cfg.age_curve, cfg.agent["l2"]) is None
    data, _ = open_loop_telemetry(cfg, hours=1)
    assert fit_model(data, stress, cfg.age_curve, cfg.agent["l2"]) is None


def test_fit_refuses_data_where_the_fan_never_moved(cfg, stress):
    data = [tel(T0 + i * 10, 26.0 + (i % 720) / 720.0, fan=30.0) for i in range(36 * 360)]
    assert fit_model(data, stress, cfg.age_curve, cfg.agent["l2"]) is None


def test_fit_refuses_noise(cfg, stress):
    rng = random.Random(3)
    data = [tel(T0 + i * 10, round(27.0 + rng.gauss(0, 1.5), 2), fan=rng.choice([20.0, 60.0, 100.0]))
            for i in range(36 * 360)]
    assert fit_model(data, stress, cfg.age_curve, cfg.agent["l2"]) is None


def test_fit_ignores_samples_where_the_farm_heater_may_be_on(cfg, stress):
    data = [tel(T0 + i * 10, 21.0 - (i % 90) / 90.0, fan=20.0 + (i % 3) * 20) for i in range(36 * 360)]   # below target
    assert fit_model(data, stress, cfg.age_curve, cfg.agent["l2"]) is None


def test_prediction_steps_up_before_l1_on_a_rising_temperature(cfg, stress):
    l1 = RuleAgent(1, cfg.agent, cfg.age_curve, stress, 120)
    l2 = agent(cfg, stress, GOOD)
    first = {}
    for i in range(60):
        now = T0 + 30 * i
        t = tel(now, 22.0 + 0.0005 * 30 * i)
        for name, a in (("l1", l1), ("l2", l2)):
            dec, _ = a.step(t, now)
            if dec["stage"] > 0 and name not in first:
                first[name] = i
                if name == "l2":
                    assert dec["level"] == "L2-predictive"
                    assert "L2_PREDICTED_RISE" in dec["reasons"]
    assert first["l2"] < first["l1"]


def test_prediction_never_acts_on_the_cold_side(cfg, stress):
    l1 = RuleAgent(1, cfg.agent, cfg.age_curve, stress, 120)
    l2 = agent(cfg, stress, GOOD)
    for i in range(60):                     # rising fast, but still below the target
        now = T0 + 30 * i
        t = tel(now, 18.0 + 0.002 * 30 * i)
        assert l2.step(t, now)[0]["stage"] == l1.step(t, now)[0]["stage"]


def same_as_l1(cfg, stress, l2, *, mode="AUTO", steps=80):
    l1 = RuleAgent(1, cfg.agent, cfg.age_curve, stress, 120)
    decisions = []
    for i in range(steps):
        now = T0 + 30 * i
        t = tel(now, 22.0 + 0.005 * 30 * i, mode=mode)
        a, b = l1.step(t, now), l2.step(t, now)
        assert (b[0]["stage"], b[1]["fan_pct"]) == (a[0]["stage"], a[1]["fan_pct"])
        assert errors("decision", b[0]) == []
        decisions.append(b[0])
    return decisions


def test_without_a_model_it_is_exactly_l1(cfg, stress):
    decisions = same_as_l1(cfg, stress, agent(cfg, stress))
    assert {d["level"] for d in decisions} == {"L1-rules"}
    assert all("L2_FALLBACK_L1" in d["reasons"] for d in decisions)


def test_a_failing_log_falls_back_to_l1(cfg, stress):
    def broken(start, end):
        raise sqlite3.OperationalError("database is locked")
    assert all(d["level"] == "L1-rules" for d in same_as_l1(cfg, stress, agent(cfg, stress, load=broken)))


def test_an_old_model_falls_back_to_l1(cfg, stress):
    a = agent(cfg, stress, GOOD)
    a.model_at = T0 - cfg.agent["l2"]["max_model_age_h"] * 3600 - 1
    assert all(d["level"] == "L1-rules" for d in same_as_l1(cfg, stress, a))


def test_manual_mode_is_left_to_l1(cfg, stress):
    assert all(d["level"] == "L1-rules" for d in same_as_l1(cfg, stress, agent(cfg, stress, GOOD), mode="MANUAL"))


def test_too_short_a_trend_is_left_to_l1(cfg, stress):
    a = agent(cfg, stress, GOOD)
    assert a.step(tel(T0, 25.0), T0)[0]["level"] == "L1-rules"


def test_refit_is_daily_and_replaces_the_model(cfg, stress):
    data, _ = open_loop_telemetry(cfg)
    calls = []

    def load(start, end):
        calls.append((start, end))
        return data
    a = agent(cfg, stress, load=load)
    a.step(tel(T0, 25.0), T0)
    a.step(tel(T0 + 30, 25.0), T0 + 30)
    assert len(calls) == 1 and a.model is not None
    assert calls[0][1] - calls[0][0] == pytest.approx(cfg.agent["l2"]["fit_window_h"] * 3600)
    a.step(tel(T0 + 86401, 25.0), T0 + 86401)
    assert len(calls) == 2


def test_a_failed_refit_drops_the_old_model(cfg, stress):
    a = agent(cfg, stress, GOOD)
    a.last_refit = T0 - 2 * 86400
    a.step(tel(T0, 25.0), T0)
    assert a.model is None


def test_sqlite_loader_reads_the_edge_log(tmp_path):
    path = tmp_path / "edge.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE telemetry (ts REAL NOT NULL, zone INTEGER NOT NULL, mode TEXT, json TEXT NOT NULL)")
        db.execute("INSERT INTO telemetry (ts, zone, mode, json) VALUES (100, 1, 'AUTO', '{\"t_air_c\": 25.0}')")
        db.execute("INSERT INTO telemetry (ts, zone, mode, json) VALUES (101, 2, 'AUTO', '{\"t_air_c\": 26.0}')")
        db.execute("INSERT INTO telemetry (ts, zone, mode, json) VALUES (500, 1, 'AUTO', '{\"t_air_c\": 27.0}')")
    load = sqlite_loader(str(path), zone=1)
    assert load(50, 200) == [{"t_air_c": 25.0}]


def test_level_comes_from_the_config(cfg, stress):
    assert isinstance(make_agent(1, {**cfg.agent, "level": "L1"}, cfg.age_curve, stress, 120), RuleAgent)
    a = make_agent(1, {**cfg.agent, "level": "L2"}, cfg.age_curve, stress, 120)
    assert isinstance(a, PredictiveAgent)
    with pytest.raises(Exception):
        make_agent(1, {**cfg.agent, "level": "L9"}, cfg.age_curve, stress, 120)


_replays: dict = {}
# Eight-day-old chicks on warm days: the narrow band is left often, so the log supports a model.
YOUNG_WARM = {"name": "young_warm", "start": "2026-11-24T00:00:00Z", "duration_h": 96, "placement_date": "2026-11-16",
              "seed": 5, "initial": {"t_c": 26.0, "rh_pct": 55},
              "weather": {"t_mean": 25.0, "t_amp": 6.0, "rh_mean": 45.0, "rh_amp": 10.0, "t_peak_hour": 15}}


def replay(name, level, cfg):
    if (name, level) not in _replays:
        sc = YOUNG_WARM if name == "young_warm" else load_scenario(SCEN / f"{name}.yaml")
        _replays[name, level] = Simulation({**sc, "agent_level": level}, cfg).run()
    return _replays[name, level]


@pytest.mark.parametrize("name", ["warm_day_regulation", "ac_comparison", "fan_failure", "young_warm"])
def test_replay_l2_matches_or_beats_l1_with_no_more_stage_changes(cfg, name):
    l1, l2 = replay(name, "L1", cfg).kpis, replay(name, "L2", cfg).kpis
    assert l2["regulation"]["pct_time_felt_t_in_band"] >= l1["regulation"]["pct_time_felt_t_in_band"]
    assert l2["operation"]["agent_stage_changes_per_h"] <= l1["operation"]["agent_stage_changes_per_h"]


def test_replay_really_used_the_prediction(cfg):
    r = replay("young_warm", "L2", cfg)
    assert any(d["level"] == "L2-predictive" for d in r.decisions)
    assert all(errors("decision", d) == [] for d in r.decisions)
