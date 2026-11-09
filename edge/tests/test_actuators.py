"""Actuator layer: one fan today, extensible later, and nothing in our system heats."""
import pytest

from spg.agent.monitor import ClimateMonitor
from spg.controller.hal import ACTUATOR_KINDS, ControllerHal
from spg.controller.safety import SafetyController

from .conftest import T0, FakeCurrent, FakeFan, FakePower, FakeSensor, FakeSms


def _hal(**kw):
    fan = FakeFan()
    return ControllerHal([FakeSensor("s1"), FakeSensor("s2")], fan, FakeCurrent(fan), FakePower(), FakeSms(), **kw)


def test_only_the_fan_kind_is_supported():
    assert ACTUATOR_KINDS == ("fan",)


def test_fan_is_registered():
    hal = _hal()
    assert hal.actuators_of("fan") == [hal.fan]
    assert hal.actuators_of("heater") == []


def test_unknown_actuator_kind_is_rejected():
    for kind in ("heater", "pads", "inlet"):
        with pytest.raises(ValueError, match="no safety rules"):
            _hal(actuators=[(kind, FakeFan())])


def test_safety_drives_every_registered_fan_and_nothing_else(cfg):
    second, stray = FakeFan(), FakeFan()
    hal = _hal(actuators=[("fan", second)])
    ctl = SafetyController(1, cfg.safety, cfg.timing, cfg.age_curve, hal, lambda now: 21.0)
    out = ctl.tick(T0)
    assert hal.fan.pct == second.pct == out.telemetry["fan_pct"]
    assert stray.pct is None


def test_cold_alarm_text_does_not_claim_we_control_heating(rig):
    r = rig(age=3.0)
    r.set_t(r.tgt.target_c - 6.0)
    r.run(60)
    detail = next(a["detail"] for a in r.alarms if a["type"] == "cold_emergency" and a["active"])
    assert "check heater" not in detail
    assert "outside this system" in detail


def test_cold_stress_text_says_heating_is_outside_the_system(cfg, stress):
    _, text = ClimateMonitor._diagnose("cold_stress", 24.0, 60.0, -4.0, cfg.age_curve.at(3.0))
    assert "outside this system" in text
    _, text = ClimateMonitor._diagnose("low_humidity", 30.0, 40.0, 0.0, cfg.age_curve.at(3.0))
    assert "heater setpoint" not in text
