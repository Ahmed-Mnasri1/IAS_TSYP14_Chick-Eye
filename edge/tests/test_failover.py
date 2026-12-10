"""Backup server (tools/backup_server.py): the switching rule of the camera and the ESP32 link, and what the
edge does in backup role (tell the farmer once the bridge is up, LCD messages), plus the camera-blocked
alert and the LCD messages of the Pi's own edge."""
from __future__ import annotations

import pytest

from spg.config import Config
from spg.runtime.bus import LocalBroker
from spg.runtime.edge_main import EdgeRuntime
from spg.runtime.failover import FailoverPolicy
from spg.runtime.serial_link import SerialBridge, decode_frame
from spg.runtime.topics import Topics
from spg.schemas import errors
from spg.timeutil import iso

T0 = 1_796_000_000.0


# ----------------------------------------------------------------------------- switching rule
def test_stays_on_the_pi_while_its_edge_beats():
    p = FailoverPolicy(now=0)
    p.on_primary_connection(True, 0.5)
    for t in range(1, 60, 3):
        p.on_heartbeat(True, t)
        assert p.decide(t + 1) == "primary"


def test_last_will_switches_at_once_even_during_the_boot_grace():
    p = FailoverPolicy(now=0)
    p.on_primary_connection(True, 0.5)
    p.on_heartbeat(True, 1)
    p.on_heartbeat(False, 2)            # the edge process died: Mosquitto sends its will
    assert p.decide(2) == "backup" and "last will" in p.reason


def test_broker_gone_switches_after_down_after_s():
    p = FailoverPolicy(down_after_s=3, now=0)
    p.on_primary_connection(True, 0.5)
    p.on_heartbeat(True, 11)
    p.on_primary_connection(False, 12)  # broker stopped with the brain
    assert p.decide(14) == "primary"
    assert p.decide(15.1) == "backup" and "unreachable" in p.reason


def test_a_hung_edge_switches_after_silent_after_s():
    p = FailoverPolicy(silent_after_s=10, now=0)
    p.on_primary_connection(True, 0.5)
    p.on_heartbeat(True, 11)
    assert p.decide(20) == "primary"
    assert p.decide(21.5) == "backup" and "silent" in p.reason


def test_back_to_the_pi_after_back_after_s_of_heartbeats():
    p = FailoverPolicy(back_after_s=5, now=0)
    p.on_primary_connection(True, 0.5)
    p.on_heartbeat(False, 1)
    assert p.decide(1) == "backup"
    p.on_heartbeat(True, 30)
    assert p.decide(33) == "backup"     # not yet: one heartbeat is not a running edge
    p.on_heartbeat(True, 33)
    p.on_heartbeat(True, 36)
    assert p.decide(36) == "primary" and p.reason == "Pi edge back"


def test_no_edge_at_boot_goes_to_the_backup_after_the_grace():
    p = FailoverPolicy(start_grace_s=10, now=0)
    p.on_primary_connection(True, 0.5)
    assert p.decide(9) == "primary"
    assert p.decide(10.5) == "backup"


# ----------------------------------------------------------------------------- the edge, in both roles
@pytest.fixture
def demo_cfg() -> Config:
    return Config.load().with_overlay(Config.load().config_dir / "demo.yaml")


def vision(now: float, quality=None) -> dict:
    det = [{"box": [100 + 80 * i, 100, 50, 50], "track_id": i + 1, "confidence": 0.8} for i in range(14)]
    return {"contract": "v1", "ts": iso(now), "zone": 1, "model": "test", "bird_count": len(det),
            "tracked": len(det), "immobile": None, "image_quality": quality or {"ok": True, "reason": None},
            "activity": 0.2, "regions": None, "frame_wh": [1280, 960], "detections": det,
            "panting_fraction": None, "health_alerts": []}


class Box:
    def __init__(self, cfg: Config, role: str = "pi"):
        self.broker = LocalBroker()
        self.t = Topics(cfg.farm["farm_id"])
        self.rt = EdgeRuntime(self.broker.client("edge"), cfg, 1, role=role)
        self.lcd: list[dict] = []
        self.notes: list[dict] = []
        self.hb: list[dict] = []
        app = self.broker.client("app")
        app.subscribe(self.t.display(1), lambda _t, m: self.lcd.append(m))
        app.subscribe(self.t.notify, lambda _t, m: self.notes.append(m))
        app.subscribe(self.t.heartbeat, lambda _t, m: self.hb.append(m))
        self.now = T0

    def send(self, topic: str, msg: dict) -> None:
        self.broker.client("dev").publish(topic, msg)

    def run(self, seconds: float, every=None) -> None:
        end = self.now + seconds
        while self.now < end:
            if every:
                every(self.now)
            self.rt.step(self.now)
            self.now += 1

    def pushed(self, type_: str) -> list[dict]:
        return [n for n in self.notes if type_ in (n.get("types") or [])]


def test_backup_waits_in_standby(demo_cfg, monkeypatch):
    b = Box(demo_cfg, role="backup")
    b.run(30)
    assert not b.notes and not b.lcd
    assert b.hb[-1]["role"] == "backup" and not errors("edge_heartbeat", b.hb[-1])


def test_takeover_lcd_at_once_push_when_the_bridge_is_up(demo_cfg, monkeypatch):
    import spg.runtime.edge_main as em

    clock = {"t": T0}
    monkeypatch.setattr(em.time, "time", lambda: clock["t"])
    b = Box(demo_cfg, role="backup")
    b.run(5)
    b.rt._handle(b.t.vision(1), vision(b.now), b.now)          # the Pi's camera switched here
    assert b.lcd[-1]["l1"] == "BACKUP SERVER ON"
    cam = lambda now: b.rt._handle(b.t.vision(1), vision(now), now)   # the camera reports every step
    b.run(5, every=cam)
    assert not b.pushed("backup_in_charge")                    # no bridge yet: a push now would be lost
    clock["t"] = b.now
    b.send(b.t.bridge_status, {"ts": iso(b.now), "cloud_ok": True})
    b.run(2, every=cam)
    [n] = b.pushed("backup_in_charge")
    assert n["priority"] == "critical"
    b.run(30, every=cam)
    assert len(b.pushed("backup_in_charge")) == 1              # once per takeover
    assert sum(m["l1"] == "BACKUP SERVER ON" for m in b.lcd) >= 3   # reminded on the LCD


def test_takeover_push_leaves_after_25_s_without_a_bridge(demo_cfg):
    b = Box(demo_cfg, role="backup")
    tel = lambda now: b.rt._handle(b.t.telemetry(1), {"t_air_c": 22.0, "rh_pct": 50.0, "fan_pct": 60.0,
                                                      "mode": "AUTO", "age_days": 26.0, "sensor_status": "ok"}, now)
    tel(b.now)
    b.run(20, every=tel)
    assert not b.pushed("backup_in_charge")
    b.run(10, every=tel)
    assert len(b.pushed("backup_in_charge")) == 1


def test_the_pi_edge_never_announces_a_takeover(demo_cfg):
    b = Box(demo_cfg, role="pi")
    b.rt._handle(b.t.vision(1), vision(b.now), b.now)
    b.run(40)
    assert not b.pushed("backup_in_charge")
    assert not any(m["l1"] == "BACKUP SERVER ON" for m in b.lcd)


def test_camera_blocked_alert_lcd_and_clear(demo_cfg):
    b = Box(demo_cfg)
    b.rt._handle(b.t.vision(1), vision(b.now, {"ok": False, "reason": "dusty"}), b.now)
    [n] = b.pushed("camera_blocked")
    assert n["priority"] == "high" and "dusty" in n["body"]
    assert n["title"].endswith("camera blocked, no vision for now")
    assert b.lcd[-1]["l1"] == "CAMERA BLOCKED" and b.lcd[-1]["l2"] == "no vision for now"
    b.run(30, every=lambda now: b.rt._handle(b.t.vision(1), vision(now, {"ok": False, "reason": "dusty"}), now))
    assert len(b.pushed("camera_blocked")) == 1                # one alert, reminders on the LCD only
    assert sum(m["l1"] == "CAMERA BLOCKED" for m in b.lcd) >= 2
    b.rt._handle(b.t.vision(1), vision(b.now), b.now)
    assert b.lcd[-1]["l1"] == "Camera sees again"
    ev = [e for e in b.rt.em.events.values() if e["type"] == "camera_blocked"][0]
    assert ev["state"] in ("RTN_UNACK", "CLEARED", "RTN_ACK")


def test_a_lighting_event_is_not_a_blocked_camera(demo_cfg):
    b = Box(demo_cfg)
    b.rt._handle(b.t.vision(1), vision(b.now, {"ok": False, "reason": "lighting_event"}), b.now)
    assert not b.pushed("camera_blocked")


def test_fallen_chick_on_the_lcd(demo_cfg):
    b = Box(demo_cfg)
    msg = vision(b.now)
    msg["health_alerts"] = [{"track_id": 3, "bird_box": [10, 10, 50, 50], "type": "fallen", "confidence": 0.9,
                             "clip_url": None, "snapshot_url": None}]
    b.rt._handle(b.t.vision(1), msg, b.now)
    assert b.lcd[-1] == {"l1": "CHICK DOWN!", "l2": "see the app now", "ttl_s": 10}


def test_lcd_lines_fit_20_columns(demo_cfg):
    b = Box(demo_cfg)
    b.rt.lcd("x" * 40, "y" * 40)
    assert len(b.lcd[-1]["l1"]) == 20 and len(b.lcd[-1]["l2"]) == 20


# ----------------------------------------------------------------------------- serial link
class FakeSerial:
    def __init__(self):
        self.out: list[bytes] = []

    def write(self, data: bytes) -> int:
        self.out.append(data)
        return len(data)

    def readline(self) -> bytes:
        return b""


def test_serial_link_forwards_lcd_messages_to_the_esp32(demo_cfg):
    broker = LocalBroker()
    t = Topics(demo_cfg.farm["farm_id"])
    ser = FakeSerial()
    SerialBridge(ser, broker.client("esp32-z1"), t, 1)
    broker.client("edge").publish(t.display(1), {"l1": "Fan 60% > 20%", "l2": "flock huddling", "ttl_s": 8})
    env = decode_frame(ser.out[-1])
    assert env == {"t": "display", "m": {"l1": "Fan 60% > 20%", "l2": "flock huddling", "ttl_s": 8}}


def test_takeover_alert_returns_when_the_pi_is_back(demo_cfg, monkeypatch):
    """Left active, the app would show "backup in charge" after the Pi took over again."""
    import spg.runtime.edge_main as em

    clock = {"t": T0}
    monkeypatch.setattr(em.time, "time", lambda: clock["t"])
    b = Box(demo_cfg, role="backup")
    b.run(2)
    clock["t"] = b.now
    b.send(b.t.bridge_status, {"ts": iso(b.now), "cloud_ok": True})
    b.run(20, every=lambda now: b.rt._handle(b.t.vision(1), vision(now), now))   # the PC is in charge
    assert len(b.pushed("backup_in_charge")) == 1
    b.run(5)                                                  # camera and link went back to the Pi
    ev = [e for e in b.rt.em.events.values() if e["type"] == "backup_in_charge"][0]
    assert ev["state"] == "ACTIVE_UNACK"                      # a short gap is not the Pi coming back
    b.run(5)
    assert ev["state"] in ("RTN_UNACK", "CLEARED", "RTN_ACK")
    shown = len(b.lcd)
    b.run(15)
    assert not any(m["l1"] == "BACKUP SERVER ON" for m in b.lcd[shown:])   # LCD reminders stopped
    b.rt._handle(b.t.vision(1), vision(b.now), b.now)          # the Pi's brain stops again
    b.run(2)
    assert b.lcd[-1]["l1"] == "BACKUP SERVER ON"
