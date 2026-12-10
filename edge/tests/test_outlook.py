"""Time to danger (spg/agent/outlook.py): the house twin replays each failure from the current reading."""
from __future__ import annotations

import pytest

from spg.agent.outlook import DangerTwin, outside_from_forecast, perturbed
from spg.climate import StressIndex
from spg.config import Config


@pytest.fixture(scope="module")
def twin() -> DangerTwin:
    cfg = Config.load()
    return DangerTwin.from_config(cfg, 1, StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct))


def case(out: dict, scenario: str) -> dict:
    return next(c for c in out["cases"] if c["scenario"] == scenario)


def tel(t, rh=60.0, fan=60.0, age=26.0):
    return {"t_air_c": t, "rh_pct": rh, "fan_pct": fan, "age_days": age}


def test_a_fan_failure_on_a_mild_day_lets_the_birds_own_heat_build_up(twin):
    """26-day birds in the small pen: the running fan holds them, a stopped one does not."""
    out = twin.outlook(tel(21.0, fan=40.0), t_out=19.0, source="test")
    fan = case(out, "fan_fails")
    assert fan["kind"] == "heat" and 10 < fan["minutes"] < 120
    assert case(out, "as_is")["minutes"] is None                    # the fan was holding it
    assert out["cases"][0]["scenario"] in ("fan_fails", "power_cut") and "now: heat stress in" in out["text"]


def test_air_hotter_outside_than_inside_brings_heat_in_with_the_fan_running(twin):
    """Physics, not a bug: with 29 C outside, ventilating with outside air warms the pen faster."""
    out = twin.outlook(tel(22.0), t_out=29.0, source="test")
    assert case(out, "as_is")["kind"] == "heat"
    assert case(out, "as_is")["minutes"] <= case(out, "fan_fails")["minutes"]


def test_a_heater_failure_on_a_cold_night_with_young_chicks_is_cold_danger(twin):
    out = twin.outlook(tel(28.0, rh=65.0, fan=20.0, age=3.0), t_out=6.0, source="test")
    heater = case(out, "heater_fails")
    assert heater["kind"] == "cold" and 0 < heater["minutes"] < 120
    assert case(out, "fan_fails")["kind"] != "heat"
    assert "heater fails" in out["text"] and "cold stress" in out["text"]


def test_young_chicks_at_target_on_a_mild_night_are_safe_whatever_fails(twin):
    tg = twin.curve.at(7).target_c
    out = twin.outlook(tel(tg, fan=30.0, age=7), t_out=tg - 4, source="test")
    assert all(c["minutes"] is None for c in out["cases"])
    assert out["text"].startswith("Safe for 120 min")


def test_wetter_air_means_less_time_after_a_fan_failure(twin):
    """With the fan stopped, the birds' moisture drives the felt temperature: humid air leaves less time."""
    times = [case(twin.outlook(tel(21.0, rh=rh, fan=40.0), t_out=19.0, source="test"), "fan_fails")["minutes"]
             for rh in (60, 65, 70)]
    assert times[0] > times[1] > times[2]


def test_the_outside_humidity_is_worked_out_from_the_inside_reading(twin):
    """Inside = outside air + the birds' water at the current airflow: the outside is drier than inside."""
    out = twin.outlook(tel(21.0, rh=70.0, fan=60.0), t_out=21.0, source="test")
    assert 40.0 < out["rh_out_pct"] < 70.0


def test_a_reading_already_in_danger_is_zero_minutes(twin):
    out = twin.outlook(tel(30.0, rh=80.0), t_out=30.0, source="test")
    assert out["cases"][0]["minutes"] == 0 and "already" in out["text"]


def test_no_outside_air_and_no_assumption_means_no_outlook(twin):
    assert twin.outlook(tel(22.0), t_out=None) is None                 # assumed_t_out_c is null
    assert twin.outlook({"t_air_c": None, "rh_pct": 60, "age_days": 20}, t_out=20.0) is None


def test_outside_air_follows_the_forecast_day(twin):
    assert outside_from_forecast(10.0, 20.0, 15.0) == pytest.approx(20.0)
    assert outside_from_forecast(10.0, 20.0, 3.0) == pytest.approx(10.0)
    assert 10.0 < outside_from_forecast(10.0, 20.0, 9.0) < 20.0


def test_less_litter_to_buffer_moisture_means_danger_sooner(twin):
    """With the fan stopped, the birds' moisture drives the felt temperature up faster than their heat."""
    dry = perturbed(twin.house, {"moisture_buffer": 0.5})
    kw = dict(t_air=21.0, rh=60.0, fan_pct=40.0, age_days=26.0, t_out=23.0, rh_out=60.0)
    assert twin.run("fan_fails", house=dry, **kw).minutes < twin.run("fan_fails", **kw).minutes


# ---------------------------------------------------------------------------------- on the edge
def test_the_edge_puts_the_outlook_in_its_decisions_and_the_minutes_in_a_fan_alarm():
    from spg.runtime.bus import LocalBroker
    from spg.runtime.edge_main import EdgeRuntime
    from spg.runtime.topics import Topics
    from spg.schemas import errors
    from spg.timeutil import iso

    cfg = Config.load()
    broker, t = LocalBroker(), Topics(cfg.farm["farm_id"])
    rt = EdgeRuntime(broker.client("edge"), cfg, 1)
    rt.outside = lambda now: 19.0                      # the forecast's air at this hour
    decisions, events = [], []
    broker.client("app").subscribe(t.decision(1), lambda _t, m: decisions.append(m))
    broker.client("app2").subscribe(t.events, lambda _t, m: events.append(m))
    now = 1_796_000_000.0
    tel = {"t_air_c": 21.0, "rh_pct": 62.0, "fan_pct": 40.0, "mode": "AUTO", "age_days": 26.0, "sensor_status": "ok"}
    for _ in range(40):
        now += 1
        rt._handle(t.telemetry(1), tel, now)
        rt.step(now)
    dec = decisions[-1]
    assert dec["outlook"]["t_out_source"] == "forecast" and errors("decision", dec) == []
    fan = next(c for c in dec["outlook"]["cases"] if c["scenario"] == "fan_fails")
    assert fan["kind"] == "heat"
    rt._handle(t.alarm(1), {"type": "fan_stopped", "active": True, "ts": iso(now), "detail": "Fan asked 40 %, 0 rpm."},
               now)
    rt.step(now + 1)
    ev = [e for e in rt.em.events.values() if e["type"] == "fan_stopped"][0]
    assert f"heat stress in about {max(1, round(fan['minutes']))} min" in ev["diagnosis"]["text"]


def test_no_forecast_and_no_probe_means_no_outlook_and_a_plain_alarm():
    from spg.runtime.bus import LocalBroker
    from spg.runtime.edge_main import EdgeRuntime
    from spg.runtime.topics import Topics

    cfg = Config.load()
    broker, t = LocalBroker(), Topics(cfg.farm["farm_id"])
    rt = EdgeRuntime(broker.client("edge"), cfg, 1)
    decisions = []
    broker.client("app").subscribe(t.decision(1), lambda _t, m: decisions.append(m))
    tel = {"t_air_c": 21.0, "rh_pct": 62.0, "fan_pct": 40.0, "mode": "AUTO", "age_days": 26.0, "sensor_status": "ok"}
    now = 1_796_000_000.0
    for _ in range(40):
        now += 1
        rt._handle(t.telemetry(1), tel, now)
        rt.step(now)
    assert "outlook" not in decisions[-1]
    assert rt._minutes_left("fan_stopped") == ""
