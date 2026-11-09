"""Runtime over the in-memory bus (no broker needed): same results as the in-process simulator,
within tolerance, for every scenario. The MQTT test (test_mqtt_runtime.py) repeats the
comparison over a real Mosquitto broker."""
from pathlib import Path

import pytest

from spg.runtime.bus import LocalBroker, topic_matches
from spg.runtime.replay import replay_local
from spg.schemas import errors
from spg.sim.runner import Simulation, load_scenario

SCEN = Path(__file__).resolve().parents[1] / "scenarios"
NAMES = sorted(p.stem for p in SCEN.glob("*.yaml"))

# Event types that must match exactly. Not compared: health_alert (random camera draws happen in
# another order) and the RH advisories, which sit on a threshold the 1-tick bus delay can cross.
COMPARED_EVENT_TYPES = {"heat_stress", "cold_stress", "heat_emergency", "cold_emergency", "fan_stopped",
                        "fan_stuck_on", "power_loss", "sensor_failure", "sensor_degraded", "fallback_mode",
                        "manual_override"}
TOL_PCT_POINTS = 2.0       # % time in band, mean fan %
TOL_STAGE_CHANGES_H = 0.5
TOL_EXTRA_LATENCY_S = 30.0  # bus adds about one controller tick per hop

_cache: dict = {}


def both(name, cfg):
    if name not in _cache:
        sc = load_scenario(SCEN / f"{name}.yaml")
        _cache[name] = (Simulation(sc, cfg).run(), replay_local(sc, cfg))
    return _cache[name]


def compare_kpis(ref: dict, got: dict) -> None:
    for k in ("pct_time_felt_t_in_band", "pct_time_air_t_in_band"):
        assert abs(ref["regulation"][k] - got["regulation"][k]) <= TOL_PCT_POINTS, k
    assert abs(ref["operation"]["mean_fan_pct"] - got["operation"]["mean_fan_pct"]) <= TOL_PCT_POINTS
    a, b = ref["operation"]["agent_stage_changes_per_h"], got["operation"]["agent_stage_changes_per_h"]
    assert (a is None) == (b is None) and (a is None or abs(a - b) <= TOL_STAGE_CHANGES_H)
    pick = lambda k: {t for t in k["alerting"]["events_by_type"] if t in COMPARED_EVENT_TYPES}  # noqa: E731
    assert pick(ref) == pick(got)
    assert len(ref["fault_detection"]) == len(got["fault_detection"])
    for f_ref, f_got in zip(ref["fault_detection"], got["fault_detection"]):
        assert f_ref["detected"] == f_got["detected"], f_ref["fault"]
        for key in ("alert_s", "sms_s"):
            if f_ref.get(key) is not None:
                assert f_got.get(key) is not None, (f_ref["fault"], key)
                assert f_got[key] - f_ref[key] <= TOL_EXTRA_LATENCY_S, (f_ref["fault"], key)


def test_topic_wildcards():
    assert topic_matches("farm/+/zone/1/telemetry", "farm/z/zone/1/telemetry")
    assert topic_matches("farm/z/events/+/feedback", "farm/z/events/ev-1/feedback")
    assert topic_matches("farm/#", "farm/z/zone/1/alarm")
    assert not topic_matches("farm/z/events", "farm/z/events/ev-1/feedback")
    assert not topic_matches("farm/+/zone/1/telemetry", "farm/z/zone/2/telemetry")


def test_local_broker_keeps_order_and_retained():
    broker, got, depth = LocalBroker(), [], [0]
    a, b = broker.client("a"), broker.client("b")
    a.publish("x/retained", {"n": 0}, retain=True)

    def handler(topic, m):
        depth[0] += 1
        got.append((m["n"], depth[0]))
        if m["n"] == 1:
            b.publish("x/y", {"n": 3})     # queued: delivered after this handler returns
        depth[0] -= 1

    b.subscribe("x/#", handler)
    a.publish("x/y", {"n": 1})
    a.publish("x/y", {"n": 2})
    assert got == [(0, 1), (1, 1), (3, 1), (2, 1)]   # publish order, never re-entered


@pytest.mark.parametrize("name", NAMES)
def test_runtime_matches_in_process(cfg, name):
    ref, got = both(name, cfg)
    compare_kpis(ref.kpis, got.kpis)


def test_controller_falls_back_when_agent_goes_silent_over_the_bus(cfg):
    _, got = both("agent_crash", cfg)
    modes = [t["mode"] for t in got.telemetry]
    assert "FALLBACK" in modes and modes[-1] == "AUTO"
    ttl = cfg.timing["agent_command_ttl_s"]
    sc = got.scenario
    crash = next(f for f in sc["faults"] if f["kind"] == "agent_crash")
    from spg.timeutil import parse_iso
    t0 = parse_iso(sc["start"]) + crash["at_h"] * 3600
    first_fb = next(parse_iso(t["ts"]) for t in got.telemetry if parse_iso(t["ts"]) > t0 and t["mode"] == "FALLBACK")
    assert first_fb - t0 <= ttl + cfg.timing["telemetry_period_s"] + cfg.timing["agent_period_s"]


def test_alarms_raised_while_edge_down_reach_the_edge_later(cfg):
    _, got = both("power_cut_offline", cfg)
    assert any(e["type"] == "power_loss" for e in got.events.values())


@pytest.mark.parametrize("name", ["fan_failure", "manual_override", "sensor_faults"])
def test_every_bus_message_matches_its_schema(cfg, name):
    _, got = both(name, cfg)
    for kind, recs in [("telemetry", got.telemetry), ("decision", got.decisions), ("agent_command", got.commands),
                       ("alarm", got.alarms), ("event", got.event_updates), ("vision", got.vision)]:
        assert recs or kind in ("alarm", "vision"), kind
        for rec in recs:
            assert errors(kind, rec) == [], (kind, rec)
