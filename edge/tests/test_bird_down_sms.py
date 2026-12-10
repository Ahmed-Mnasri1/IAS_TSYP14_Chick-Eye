"""A chick flipped and the farmer's phone cannot be reached: the edge flags it in its heartbeat and
the ESP32 texts it (alarm bird_down), unless the alert is acknowledged in the app first."""
import pytest

from spg.config import Config
from spg.events import EventManager
from spg.runtime.edge_main import EdgeRuntime
from spg.schemas import errors


def demo_cfg():
    return Config.load().with_overlay(Config.load().config_dir / "demo.yaml")


def test_unacknowledged_chick_down_is_texted(rig, cfg):
    unacked = cfg.safety["sms"]["if_unacked_after_s"]
    assert "bird_down" in cfg.safety["sms"]["alarm_types"]
    r = rig()
    r.set_t(24.0, 55.0)
    r.run(30, agent_pct=40)
    r.run(10, agent_pct=40, bird_down=True)
    assert r.active("bird_down") and r.sms_out == []          # the farmer still has time to open the app
    r.run(unacked, agent_pct=40, bird_down=True)
    sms = [s for s in r.sms_out if s["alarm"] == "bird_down"]
    assert sms and sms[0]["reason"] == "unacked" and len(sms[0]["text"]) <= 160
    assert all(errors("alarm", a) == [] for a in r.alarms)
    r.run(10, agent_pct=40, bird_down=False)                    # acknowledged in the app
    assert not r.active("bird_down")
    assert r.fan.pct == pytest.approx(40)                     # regulation unchanged


def test_failed_sms_is_retried_soon_not_after_repeat_s(rig, cfg):
    """The phone gateway was not reachable at the first attempt (ESP32 not yet on the hotspot):
    the SMS goes out about a minute later, not repeat_s (30 min) later."""
    from spg.controller.safety import SMS_RETRY_S
    unacked = cfg.safety["sms"]["if_unacked_after_s"]
    r = rig()
    r.set_t(24.0, 55.0)
    r.run(30, agent_pct=40)
    r.sms.up = False
    r.run(unacked + 10, agent_pct=40, bird_down=True)
    tried = [s for s in r.sms_out if s["alarm"] == "bird_down"]
    assert tried and not any(s["ok"] for s in tried) and r.sms.sent == []
    r.sms.up = True
    r.run(SMS_RETRY_S + 5, agent_pct=40, bird_down=True)
    assert len(r.sms.sent) == 1                                # delivered, once
    r.run(120, agent_pct=40, bird_down=True)
    assert len(r.sms.sent) == 1                                # then back to repeat_s

def test_acknowledged_in_time_sends_no_sms(rig):
    r = rig()
    r.set_t(24.0, 55.0)
    r.run(30, agent_pct=40)
    r.run(10, agent_pct=40, bird_down=True)
    r.run(200, agent_pct=40, bird_down=False)
    assert [s for s in r.sms_out if s["alarm"] == "bird_down"] == []


def test_without_internet_it_is_texted_sooner(rig, cfg):
    r = rig()
    r.set_t(24.0, 55.0)
    r.run(30, agent_pct=40)
    r.run(cfg.safety["sms"]["if_app_unreachable_after_s"] + 10, agent_pct=40, cloud_ok=False, bird_down=True)
    sms = [s for s in r.sms_out if s["alarm"] == "bird_down"]
    assert sms and sms[0]["reason"] == "no_internet"


def test_demo_texts_only_the_two_demo_alerts_and_ignores_temperature():
    d = demo_cfg()
    assert set(d.safety["sms"]["alarm_types"]) == {"bird_down", "internet_lost"}
    assert d.safety["sms"]["if_unacked_after_s"] <= 30
    lim = d.safety["limits"]
    assert lim["cold_lockout_margin_c"] >= 30 and lim["heat_emergency_margin_c"] >= 30
    for t in ("heat_stress", "cold_stress", "high_humidity", "low_humidity"):
        assert d.alarms["priorities"][t] == "low"            # logged, never pushed


class _Bus:
    def __init__(self):
        self.out = []

    def subscribe(self, *a, **k):
        pass

    def publish(self, topic, msg, **k):
        self.out.append((topic, msg))


def _fallen(track=7):
    return {"type": "fallen", "bird_box": [0.4, 0.4, 0.5, 0.5], "confidence": 0.9, "track_id": track}


def test_edge_flags_a_fallen_chick_in_its_heartbeat_until_acked(tmp_path):
    bus = _Bus()
    edge = EdgeRuntime(bus, demo_cfg(), zone=1, db_path=str(tmp_path / "e.db"))
    edge.vision_ingest.update = lambda msg, now: True          # accept the message as fresh
    edge._on_vision({"health_alerts": [_fallen()]}, 1000.0)
    assert edge.bird_down
    edge.step(1000.5)
    hb = [m for t, m in bus.out if t == edge.t.heartbeat]
    assert hb and hb[-1]["bird_down"] is True and errors("edge_heartbeat", hb[-1]) == []
    ev = next(e for e in edge.em.events.values() if e["type"] == "health_alert")
    edge._on_feedback({"event_id": ev["id"], "action": "ack", "user": "farmer"}, 1005.0)
    assert not edge.bird_down
    edge.step(1005.5)
    assert [m for t, m in bus.out if t == edge.t.heartbeat][-1]["bird_down"] is False


def _edge(tmp_path):
    bus = _Bus()
    edge = EdgeRuntime(bus, demo_cfg(), zone=1, db_path=str(tmp_path / "e.db"))
    edge.vision_ingest.update = lambda msg, now: True
    return bus, edge


def _report(red: bool, alerts=()):
    return {"detections": [{"box": [0.4, 0.4, 0.1, 0.1], "track_id": 7, "confidence": 0.9,
                            **({"hot": True} if red else {})}], "health_alerts": list(alerts)}


def _lcd(bus, edge):
    return [m for t, m in bus.out if t == edge.t.display(edge.zone)]


def test_lcd_and_chick_down_clear_as_soon_as_the_bird_looks_normal(tmp_path):
    bus, edge = _edge(tmp_path)
    edge._on_vision(_report(True, [_fallen()]), 1000.0)
    assert edge.bird_down and _lcd(bus, edge)[-1]["l1"] == "CHICK DOWN!"
    edge._on_vision(_report(True), 1001.0)
    assert edge.bird_down and len(_lcd(bus, edge)) == 1          # still red: nothing new on the LCD
    edge._on_vision(_report(False), 1002.0)                       # stood back up
    assert not edge.bird_down and _lcd(bus, edge)[-1]["ttl_s"] == 0
    edge.step(1002.5)
    assert [m for t, m in bus.out if t == edge.t.heartbeat][-1]["bird_down"] is False


def test_lcd_clears_on_ack_while_the_bird_is_still_down(tmp_path):
    bus, edge = _edge(tmp_path)
    edge._on_vision(_report(True, [_fallen()]), 1000.0)
    ev = next(e for e in edge.em.events.values() if e["type"] == "health_alert")
    edge._on_feedback({"event_id": ev["id"], "action": "ack", "user": "farmer"}, 1003.0)
    assert not edge.bird_down and _lcd(bus, edge)[-1]["ttl_s"] == 0
    edge._on_vision(_report(True), 1004.0)                        # still red, but acknowledged
    assert not edge.bird_down and _lcd(bus, edge)[-1]["ttl_s"] == 0


def test_a_hand_over_an_unacked_bird_clears_then_shows_it_again(tmp_path):
    bus, edge = _edge(tmp_path)
    edge._on_vision(_report(True, [_fallen()]), 1000.0)
    edge._on_vision(_report(False), 1001.0)                       # a hand in the pen: nothing judged
    assert not edge.bird_down
    edge._on_vision(_report(True), 1003.0)                        # still on its back, still not acked
    assert edge.bird_down and _lcd(bus, edge)[-1]["l1"] == "CHICK DOWN!"
