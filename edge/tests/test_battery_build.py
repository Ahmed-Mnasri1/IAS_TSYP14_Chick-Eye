"""The battery-only pilot (materiels/, 2026-11-20): no mains sense, no relay, no DS18B20, a 3S pack
whose voltage the ESP32 measures. What the safety layer does without the optional parts."""
import pytest

from spg.controller.hal import ControllerHal
from spg.schemas import errors

from .conftest import Rig


class FakeBattery:
    def __init__(self, v=12.4):
        self.v = v

    def read_v(self):
        return self.v


def battery_rig(cfg, v=12.4, **kw):
    r = Rig(cfg, **kw)
    r.battery = FakeBattery(v)
    r.hal = ControllerHal(r.sensors, r.fan, r.tach, None, r.sms, battery=r.battery)   # no mains sense
    r.ctl.hal = r.hal
    return r


def test_without_mains_sense_mains_ok_is_unknown_and_never_alarms(cfg):
    r = battery_rig(cfg)
    tel = r.run(300, agent_pct=40)
    assert tel["mains_ok"] is None and tel["battery_v"] == pytest.approx(12.4)
    assert not r.active("power_loss")
    assert errors("telemetry", tel) == []


def test_without_any_power_input_the_loop_still_regulates(cfg):
    r = Rig(cfg)
    r.hal = ControllerHal(r.sensors, r.fan, r.tach, None, r.sms)
    r.ctl.hal = r.hal
    tel = r.run(300, agent_pct=40)
    assert tel["mains_ok"] is None and tel["battery_v"] is None
    assert r.fan.pct == pytest.approx(40) and tel["mode"] == "AUTO"
    assert errors("telemetry", tel) == []


def test_battery_low_is_pushed_and_critical_is_texted(cfg):
    bc = cfg.safety["power"]["battery"]
    r = battery_rig(cfg)
    r.run(60, agent_pct=40)
    r.battery.v = bc["low_v"] - 0.1
    r.run(bc["debounce_s"] - 10, agent_pct=40)
    assert not r.active("battery_low")                  # a short dip (fan start) is ignored
    r.run(20, agent_pct=40)
    assert r.active("battery_low") and not r.active("battery_critical")
    assert cfg.alarms["priorities"]["battery_low"] == "high"
    assert "battery_low" not in cfg.safety["sms"]["alarm_types"]
    r.battery.v = bc["critical_v"] - 0.1
    r.run(bc["debounce_s"] + 10, agent_pct=40, cloud_ok=False)
    assert r.active("battery_critical")
    assert "battery_critical" in cfg.safety["sms"]["alarm_types"]
    r.run(60, agent_pct=40, cloud_ok=False)             # app unreachable: SMS after 30 s
    assert any(s["alarm"] == "battery_critical" for s in r.sms_out)
    assert all(errors("alarm", a) == [] for a in r.alarms)
    assert r.fan.pct == pytest.approx(40)               # regulation unchanged


def test_battery_alarm_has_hysteresis(cfg):
    bc = cfg.safety["power"]["battery"]
    r = battery_rig(cfg, v=bc["low_v"] - 0.1)
    r.run(bc["debounce_s"] + 10, agent_pct=40)
    assert r.active("battery_low")
    r.battery.v = bc["low_v"] + bc["clear_margin_v"] / 2   # back above the limit, inside the margin
    r.run(60, agent_pct=40)
    assert r.active("battery_low")
    r.battery.v = bc["low_v"] + bc["clear_margin_v"] + 0.1
    r.run(10, agent_pct=40)
    assert not r.active("battery_low")


def test_twelve_volt_line_lost_is_a_power_loss_not_a_fan_fault(cfg):
    """Fuse blown or BMS cut-off while the ESP32 stays up on the Pi's USB: one cause, one alarm."""
    bc = cfg.safety["power"]["battery"]
    r = battery_rig(cfg)
    r.run(120, agent_pct=40)
    r.battery.v = 0.3
    r.tach.broken = True                                 # no 12 V, so the fan stops
    r.run(60, agent_pct=40)
    assert r.active("power_loss") and not r.active("fan_stopped")
    assert "12 V supply lost" in r.ctl.alarms["power_loss"].detail
    assert not r.active("battery_critical")              # power_loss already says it
    assert bc["supply_lost_below_v"] < bc["critical_v"]
    r.battery.v, r.tach.broken = 12.3, False
    r.run(30, agent_pct=40)
    assert not r.active("power_loss")


def test_implausible_battery_reading_is_ignored(cfg):
    r = battery_rig(cfg, v=45.0)                         # broken divider
    tel = r.run(120, agent_pct=40)
    assert tel["battery_v"] is None and not r.active("battery_low") and not r.active("power_loss")
