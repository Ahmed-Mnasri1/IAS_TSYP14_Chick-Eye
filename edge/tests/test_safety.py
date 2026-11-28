"""Safety layer: the properties that must hold whatever the agent, the farmer or the sensors do."""
import pytest

from spg.controller.safety import Mode
from spg.schemas import errors


def test_starts_in_fallback_then_follows_fresh_agent(rig):
    r = rig()
    r.run(10)
    assert r.ctl.mode == Mode.FALLBACK
    r.run(90, agent_pct=40)
    assert r.ctl.mode == Mode.AUTO
    r.run(120, agent_pct=40)          # slew limit ramps the fan
    assert r.fan.pct == pytest.approx(40)


def test_agent_command_clamped_to_age_limits(rig):
    r = rig(age=1.0)                         # chicks: low max_fan
    r.run(300, agent_pct=100)
    assert r.fan.pct == pytest.approx(r.tgt.max_fan_pct)
    assert "CLAMP_MAX_FAN" in r.last["overrides"]
    r.run(300, agent_pct=0)
    assert r.fan.pct == pytest.approx(r.tgt.min_vent_pct)


def test_stale_agent_falls_back_to_thermostat_and_returns(rig):
    r = rig()
    r.run(120, agent_pct=40)
    assert r.ctl.mode == Mode.AUTO
    r.run(200)                                # agent silent > TTL
    assert r.ctl.mode == Mode.FALLBACK and r.active("fallback_mode")
    r.run(90, agent_pct=40)
    assert r.ctl.mode == Mode.AUTO and not r.active("fallback_mode")


def test_fallback_thermostat_ventilates_when_hot(rig):
    r = rig()
    r.set_t(r.tgt.target_c + 3.5)
    r.run(600)                                # no agent at all
    assert r.ctl.mode == Mode.FALLBACK
    assert r.fan.pct > r.tgt.min_vent_pct + 20


def test_cold_lockout_beats_agent_and_manual(rig):
    r = rig()
    r.run(120, agent_pct=80)
    r.set_t(r.tgt.target_c - 2.0)
    r.run(300, agent_pct=80)
    assert r.fan.pct == pytest.approx(r.tgt.min_vent_pct)
    assert "COLD_LOCKOUT" in r.last["overrides"]
    r.ctl.on_manual_command({"zone": 1, "mode": "MANUAL", "fan_pct": 90, "user": "farmer"}, r.now)
    r.run(300)
    assert r.fan.pct == pytest.approx(r.tgt.min_vent_pct)


def test_heat_emergency_overrides_everything(rig):
    r = rig(age=1.0)                          # chicks, max_fan 30 %
    r.ctl.on_manual_command({"zone": 1, "mode": "MANUAL", "fan_pct": 10, "user": "farmer"}, r.now)
    r.set_t(r.tgt.target_c + 6.0)
    r.run(10)
    assert r.fan.pct == 100.0 and r.active("heat_emergency")


def test_manual_holds_until_explicit_auto(rig):
    r = rig()
    r.run(120, agent_pct=40)
    r.ctl.on_manual_command({"zone": 1, "mode": "MANUAL", "fan_pct": 70, "user": "farmer"}, r.now)
    r.run(3600, agent_pct=40)                 # agent keeps talking: ignored
    assert r.ctl.mode == Mode.MANUAL and r.fan.pct == pytest.approx(70)
    assert r.active("manual_override")
    r.ctl.on_manual_command({"zone": 1, "mode": "AUTO", "user": "farmer"}, r.now)
    r.run(300, agent_pct=40)
    assert r.ctl.mode == Mode.AUTO and r.fan.pct == pytest.approx(40)
    assert not r.active("manual_override")


def test_slew_limit(rig, cfg):
    r = rig()
    r.run(120, agent_pct=20)
    before = r.fan.pct
    r.agent_cmd(100)
    r.run(5)
    assert r.fan.pct - before <= cfg.safety["limits"]["slew_pct_per_min"] * 5 / 60 + 1e-9
    assert "SLEW_LIMIT" in r.last["overrides"]


def test_fan_stopped_alarm_and_sms(rig, cfg):
    r = rig()
    r.run(120, agent_pct=60)
    r.tach.broken = True
    r.run(cfg.safety["fan_monitor"]["fault_delay_s"] - 5, agent_pct=60)
    assert not r.active("fan_stopped")
    r.run(10, agent_pct=60)
    assert r.active("fan_stopped")
    r.run(cfg.safety["sms"]["if_unacked_after_s"], agent_pct=60)
    assert any(s["alarm"] == "fan_stopped" for s in r.sms_out)


def test_a_slow_fan_counts_as_stopped(rig, cfg):
    fm = cfg.safety["fan_monitor"]
    r = rig()
    r.run(120, agent_pct=60)
    pct = r.fan.pct
    r.tach.value = fm["rpm_per_pct"] * pct * (fm["min_rpm_ratio"] - 0.1)      # turning, far too slowly
    r.run(fm["fault_delay_s"] + 10, agent_pct=60)
    assert r.active("fan_stopped") and r.last["fan_running"] is False


def test_no_tachometer_signal_counts_as_stopped(rig, cfg):
    r = rig()
    r.run(120, agent_pct=60)
    r.tach.read_rpm = lambda: None
    r.run(cfg.safety["fan_monitor"]["fault_delay_s"] + 10, agent_pct=60)
    assert r.active("fan_stopped") and r.last["fan_rpm"] is None


def test_two_wire_fan_without_tachometer_raises_no_fan_alarm(rig, cfg):
    """A 2-wire fan (no tachometer fitted, hal.tach None): its speed cannot be checked, so no fan_stopped
    or fan_stuck_on, and it counts as running while commanded on. Power loss still counts."""
    r = rig()
    r.hal.tach = None
    r.run(cfg.safety["fan_monitor"]["fault_delay_s"] * 3, agent_pct=60)
    assert not r.active("fan_stopped") and not r.active("fan_stuck_on")
    assert r.last["fan_rpm"] is None and r.last["fan_running"] is True
    assert not any(s["alarm"] == "fan_stopped" for s in r.sms_out)


def test_healthy_fan_reports_rpm(rig):
    r = rig()
    r.run(120, agent_pct=60)
    assert r.last["fan_rpm"] == pytest.approx(30 * r.fan.pct, abs=1) and r.last["fan_running"] is True
    assert not r.active("fan_stopped")


def test_fan_turning_while_commanded_off_raises_stuck_on(rig, cfg):
    fm = cfg.safety["fan_monitor"]
    r = rig()
    for s in (0, fm["fault_delay_s"] + 1):
        r.ctl._supervise_fan(0.0, fm["stuck_on_rpm"] + 100, True, None, r.now + s)
    assert r.active("fan_stuck_on")


def edge_silent_sms(r):
    return [s for s in r.sms_out if s["alarm"] == "edge_silent"]


def test_silent_edge_box_sends_an_sms_at_the_timeout(rig, cfg):
    sms = cfg.safety["sms"]
    r = rig()
    r.run(120, agent_pct=40)
    r.run(sms["edge_timeout_s"] - 10, heartbeat=False)
    assert not r.active("edge_silent") and not r.sms_out
    r.run(20, heartbeat=False)
    assert r.active("edge_silent")
    assert [s["reason"] for s in edge_silent_sms(r)] == ["edge_down"] * len(sms["recipients"])


def test_silent_edge_box_repeats_the_sms_and_clears_when_it_returns(rig, cfg):
    sms = cfg.safety["sms"]
    r = rig()
    r.run(sms["edge_timeout_s"] + 10, heartbeat=False)
    first = len(edge_silent_sms(r))
    r.run(sms["repeat_s"] - 60, heartbeat=False)
    assert len(edge_silent_sms(r)) == first
    r.run(120, heartbeat=False)
    assert len(edge_silent_sms(r)) == 2 * first
    r.run(10)
    assert not r.active("edge_silent")


def test_edge_box_never_heard_since_boot_counts_as_silent(rig, cfg):
    r = rig()
    r.run(cfg.safety["sms"]["edge_timeout_s"] + 10, heartbeat=False)
    assert r.active("edge_silent") and edge_silent_sms(r)


def test_agent_crash_with_a_live_edge_box_is_not_edge_silent(rig):
    r = rig()
    r.run(400)                                 # heartbeat alive, no agent command
    assert r.active("fallback_mode") and not r.active("edge_silent")


def test_power_cut_is_one_alarm_and_the_pi_gets_time_to_boot(rig, cfg):
    timeout = cfg.safety["sms"]["edge_timeout_s"]
    r = rig()
    r.run(120, agent_pct=40)
    r.power.ok, r.tach.broken = False, True
    r.run(600, heartbeat=False)                # the Pi has no backup battery: it is off too
    assert r.active("power_loss") and not r.active("edge_silent")
    r.power.ok, r.tach.broken = True, False
    r.run(timeout - 10, heartbeat=False)       # mains back, the Pi is booting
    assert not r.active("edge_silent")
    r.run(20, heartbeat=False)
    assert r.active("edge_silent")


def test_ack_stops_sms(rig, cfg):
    r = rig()
    r.run(120, agent_pct=60)
    r.tach.broken = True
    r.run(30, agent_pct=60)
    r.ctl.on_alarm_ack("fan_stopped", r.now)
    r.run(600, agent_pct=60)
    assert not any(s["alarm"] == "fan_stopped" for s in r.sms_out)


def test_power_loss_offline_sends_sms_fast_and_suppresses_fan_alarm(rig, cfg):
    r = rig()
    r.run(120, agent_pct=60)
    r.power.ok = False
    r.tach.broken = True
    r.run(cfg.safety["sms"]["if_app_unreachable_after_s"] + 10, agent_pct=60, cloud_ok=False)
    assert r.active("power_loss") and not r.active("fan_stopped")
    assert [s["reason"] for s in r.sms_out if s["alarm"] == "power_loss"] == ["no_internet"]


def test_sms_sent_when_edge_box_is_dead(rig, cfg):
    r = rig()
    r.run(120, agent_pct=60)
    r.tach.broken = True
    r.run(cfg.safety["sms"]["edge_timeout_s"] + 60, heartbeat=False)
    assert any(s["alarm"] == "fan_stopped" and s["reason"] == "edge_down" for s in r.sms_out)


def test_sensor_spike_rejected(rig):
    r = rig()
    r.run(120, agent_pct=30)
    r.sensors[1].t += 25                       # sustained wrong step on one probe
    r.run(30, agent_pct=30)
    assert r.last["t_air_c"] == pytest.approx(r.tgt.target_c, abs=0.1)
    assert not r.active("heat_emergency")
    r.run(60, agent_pct=30)
    assert r.active("sensor_degraded")


def test_one_dead_probe_degrades_two_fail(rig):
    r = rig()
    r.run(120, agent_pct=40)
    r.sensors[0].dead = True
    r.run(130, agent_pct=40)
    assert r.last["sensor_status"] == "degraded" and r.active("sensor_degraded")
    applied = r.fan.pct
    r.sensors[1].dead = True
    r.run(120)
    assert r.last["sensor_status"] == "failed" and r.active("sensor_failure")
    assert "NO_SENSOR_HOLD" in r.last["overrides"]
    assert r.fan.pct == pytest.approx(max(applied, r.tgt.min_vent_pct))
    assert not r.active("fallback_mode")      # consequential alarm suppressed


def test_stuck_probe_detected(rig, cfg):
    r = rig()
    r.sensors[0].read = lambda: __import__("spg.controller.hal", fromlist=["THReading"]).THReading(22.0, 60.0)
    r.run(cfg.safety["sensors"]["stuck_after_s"] + 120, agent_pct=30)
    assert r.last["sensors"][0]["valid"] is False and r.last["sensors"][0]["fault"] == "stuck"


def test_cold_emergency_alarm(rig, cfg):
    r = rig(age=2.0)
    r.set_t(r.tgt.target_c - cfg.safety["limits"]["cold_emergency_margin_c"] - 0.5)
    r.run(10)
    assert r.active("cold_emergency") and r.fan.pct == pytest.approx(r.tgt.min_vent_pct)


def test_telemetry_and_alarms_match_schemas(rig):
    r = rig()
    r.run(60, agent_pct=40)
    r.tach.broken = True
    r.run(60, agent_pct=40)
    assert errors("telemetry", r.last) == []
    assert r.alarms and all(errors("alarm", a) == [] for a in r.alarms)


def test_ignores_old_or_foreign_commands(rig):
    r = rig()
    r.run(120, agent_pct=40)
    r.ctl.on_agent_command({"zone": 1, "seq": 1, "fan_pct": 90, "stage": 4, "ttl_s": 120,
                            "decision_id": "replay", "ts": "x"}, r.now)
    r.ctl.on_agent_command({"zone": 2, "seq": 999, "fan_pct": 90, "stage": 4, "ttl_s": 120,
                            "decision_id": "other-zone", "ts": "x"}, r.now)
    r.run(60)
    assert r.fan.pct == pytest.approx(40)


def test_sms_unavailable_after_the_delay_and_the_loop_goes_on(rig, cfg):
    r = rig()
    delay = cfg.safety["sms"]["unavailable_alarm_after_s"]
    r.run(60, agent_pct=40)
    r.sms.up = False                      # phone gateway unreachable, or modem not registered
    r.run(delay - 10, agent_pct=40)
    assert not r.active("sms_unavailable")
    r.run(20, agent_pct=40)
    assert r.active("sms_unavailable")
    assert r.fan.pct == pytest.approx(40) and r.last["mode"] == "AUTO"   # regulation unchanged
    assert errors("alarm", [a for a in r.alarms if a["type"] == "sms_unavailable"][0]) == []
    r.sms.up = True
    r.run(10, agent_pct=40)
    assert not r.active("sms_unavailable")


def test_sms_unavailable_is_never_texted(cfg):
    assert "sms_unavailable" not in cfg.safety["sms"]["alarm_types"]
    assert cfg.alarms["priorities"]["sms_unavailable"] == "high"   # pushed to the app instead
