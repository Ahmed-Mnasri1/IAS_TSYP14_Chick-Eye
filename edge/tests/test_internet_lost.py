"""The Pi alive but without internet: the farmer's app sees nothing, so the ESP32 texts the farmer."""
import pytest

from spg.config import Config
from spg.schemas import errors


def test_internet_lost_is_texted_at_once_after_its_delay(rig, cfg):
    after = cfg.safety["sms"]["internet_lost_after_s"]
    assert "internet_lost" in cfg.safety["sms"]["alarm_types"]
    r = rig()
    r.set_t(24.0, 55.0)
    r.run(60, agent_pct=40)
    r.run(after - 10, agent_pct=40, cloud_ok=False)
    assert not r.active("internet_lost") and r.sms_out == []     # a short outage is not texted
    r.run(15, agent_pct=40, cloud_ok=False)
    assert r.active("internet_lost")
    sms = [s for s in r.sms_out if s["alarm"] == "internet_lost"]
    assert sms and sms[0]["reason"] == "no_internet"            # no wait for an acknowledgement
    assert len(sms[0]["text"]) <= 160 and "internet_lost" in sms[0]["text"]
    assert all(errors("alarm", a) == [] for a in r.alarms)
    r.run(120, agent_pct=40, cloud_ok=False)
    assert len([s for s in r.sms_out if s["alarm"] == "internet_lost"]) == len(sms)   # once, not every tick
    r.run(10, agent_pct=40, cloud_ok=True)
    assert not r.active("internet_lost")
    assert r.fan.pct == pytest.approx(40)                       # regulation unchanged


def test_a_silent_pi_is_edge_silent_not_internet_lost(rig, cfg):
    r = rig()
    r.set_t(24.0, 55.0)
    r.run(30, agent_pct=40, cloud_ok=False)
    r.run(cfg.safety["sms"]["edge_timeout_s"] + 30, heartbeat=False)
    assert r.active("edge_silent") and not r.active("internet_lost")


def test_the_demo_build_texts_within_seconds():
    demo = Config.load().with_overlay(Config.load().config_dir / "demo.yaml")
    assert demo.safety["sms"]["internet_lost_after_s"] <= 10
