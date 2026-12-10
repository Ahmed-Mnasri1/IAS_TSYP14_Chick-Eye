"""Jury demo (config/demo.yaml): the camera's huddling reading drives the fan, end to end on the edge."""
from __future__ import annotations

import pytest

from spg.config import Config, ConfigError
from spg.runtime.bus import LocalBroker
from spg.runtime.edge_main import EdgeRuntime
from spg.runtime.topics import Topics
from spg.schemas import errors
from spg.timeutil import iso

T0 = 1_796_000_000.0
W, H = 1280, 960                                   # the Pi Camera's live-watch frame


@pytest.fixture
def demo_cfg() -> Config:
    return Config.load().with_overlay(Config.load().config_dir / "demo.yaml")


def tel(t=20.0, mode="AUTO", age=26.0):
    return {"t_air_c": t, "rh_pct": 50.0, "fan_pct": 60.0, "mode": mode, "age_days": age, "sensor_status": "ok"}


def figures(huddled: bool) -> list[dict]:
    """The box's 14 printed chickens, 50 px boxes: spread over the mat (~150 px apart, as measured on
    the Pi: 129 px median) or packed in its middle (~60 px apart, measured 66 px)."""
    if huddled == "walls":        # pushed against the mat's edges (pen outline 0.03-0.97 x 0.1-0.97)
        centres = [(120 + 160 * c, 140) for c in range(7)] + [(120 + 160 * c, 890) for c in range(7)]
    elif huddled:
        centres = [(460 + 60 * c, 420 + 60 * r) for r in range(2) for c in range(7)]
    else:
        centres = [(250 + 150 * c, 200 + 150 * r) for r in range(4) for c in range(4)][:14]
    return [{"box": [x - 25, y - 25, 50, 50], "track_id": i + 1, "confidence": 0.8}
            for i, (x, y) in enumerate(centres)]


def vision(now: float, huddled: bool) -> dict:
    det = figures(huddled)
    return {"contract": "v1", "ts": iso(now), "zone": 1, "model": "test", "bird_count": len(det),
            "tracked": len(det), "immobile": None, "image_quality": {"ok": True, "reason": None},
            "activity": 0.2, "regions": None, "frame_wh": [W, H], "detections": det,
            "panting_fraction": None, "health_alerts": []}


class Box:
    """The edge runtime on an in-memory bus, fed like the real ESP32 and camera."""

    def __init__(self, cfg: Config):
        self.broker = LocalBroker()
        self.t = Topics(cfg.farm["farm_id"])
        self.rt = EdgeRuntime(self.broker.client("edge"), cfg, 1)
        self.cmds: list[dict] = []
        self.decisions: list[dict] = []
        self.broker.client("esp").subscribe(self.t.cmd_agent(1), lambda _t, m: self.cmds.append(m))
        self.broker.client("app").subscribe(self.t.decision(1), lambda _t, m: self.decisions.append(m))
        self.now = T0

    def run(self, seconds: float, huddled: bool, **kw) -> dict:
        end = self.now + seconds
        while self.now < end:
            self.now += 1
            self.rt._handle(self.t.telemetry(1), tel(**kw), self.now)
            if int(self.now) % 2 == 0:
                self.rt._handle(self.t.vision(1), vision(self.now, huddled), self.now)
            self.rt.step(self.now)
        return self.cmds[-1]


def test_huddling_on_camera_drops_the_fan_to_minimum_and_spreading_brings_it_back(demo_cfg):
    box = Box(demo_cfg)
    assert box.run(20, huddled=False)["fan_pct"] == 60          # demo baseline, stage 3
    assert box.decisions[-1]["l3"]["scores"]["s_f"] < 0.55

    cmd = box.run(25, huddled=True)                              # 10 s sustain + 10 s dwell, with margin
    assert cmd["stage"] == 0 and cmd["fan_pct"] == 20            # minimum ventilation, never lower
    dec = box.decisions[-1]
    assert "DEMO_VISION_ONLY" in dec["reasons"] and dec["why"]["rule"] == "L3_BEHAVIOUR"
    assert "huddling" in dec["explanation"]
    assert errors("decision", dec) == []

    assert box.run(25, huddled=False)["fan_pct"] == 60


def test_the_demo_reacts_within_about_ten_seconds(demo_cfg):
    box = Box(demo_cfg)
    box.run(20, huddled=False)
    start = box.now
    while box.cmds[-1]["fan_pct"] != 20:
        box.run(1, huddled=True)
        assert box.now - start <= 12                            # jury time is short (2026-12-04)
    assert box.now - start >= 4                                 # a brief cluster does not count


def test_a_short_cluster_does_not_move_the_fan(demo_cfg):
    box = Box(demo_cfg)
    box.run(20, huddled=False)
    box.run(2, huddled=True)
    assert box.run(10, huddled=False)["fan_pct"] == 60


def test_manual_mode_is_left_alone_in_the_demo(demo_cfg):
    box = Box(demo_cfg)
    box.run(20, huddled=False, mode="MANUAL")
    box.run(30, huddled=True, mode="MANUAL")
    dec = box.decisions[-1]
    assert not dec["l3"]["applied"] and "DEMO_BASELINE" not in dec["reasons"]


def test_a_warm_room_still_drops_to_minimum(demo_cfg):
    box = Box(demo_cfg)
    box.run(20, huddled=False, t=25.0)                           # above the day-26 band: base stage > 3
    assert box.cmds[-1]["stage"] >= 3
    assert box.run(30, huddled=True, t=25.0)["fan_pct"] == 20


def test_without_the_overlay_the_camera_never_acts_alone():
    box = Box(Config.load())
    box.run(60, huddled=False)
    before = box.cmds[-1]["fan_pct"]
    assert box.run(400, huddled=True)["fan_pct"] == before       # shadow mode by default


def test_an_overlay_typo_fails_loudly(tmp_path):
    bad = tmp_path / "demo.yaml"
    bad.write_text("agent:\n  l3:\n    huddle_on: 0.5\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        Config.load().with_overlay(bad)


def test_a_fallen_bird_seen_by_the_camera_becomes_a_farmer_alert(demo_cfg):
    box = Box(demo_cfg)
    events, notes = [], []
    box.broker.client("bridge").subscribe(box.t.events, lambda _t, m: events.append(m))
    box.broker.client("bridge").subscribe(box.t.notify, lambda _t, m: notes.append(m))
    box.run(6, huddled=False)
    msg = vision(box.now + 1, huddled=False)
    msg["health_alerts"] = [{"track_id": 3, "bird_box": [610, 330, 60, 60], "type": "fallen", "confidence": 0.8,
                             "clip_url": None, "snapshot_url": None}]
    assert errors("vision", msg) == []
    box.rt._handle(box.t.vision(1), msg, box.now + 1)
    box.run(3, huddled=False)
    ev = [e for e in events if e["type"] == "health_alert"]
    assert ev and ev[-1]["observed"]["alert_type"] == "fallen" and ev[-1]["source"] == "vision"
    assert errors("event", ev[-1]) == []
    assert [n["types"] for n in notes] == [["health_alert"]]          # pushed to the phone
    assert "fallen" in notes[0]["body"]


def _pi_live_watch():
    import importlib.util
    import sys
    from pathlib import Path

    scripts = Path(__file__).resolve().parents[2] / "cv-feasibility/scripts"
    if not (scripts / "pi_live_watch.py").exists():
        pytest.skip("cv-feasibility not in this checkout")
    sys.path.insert(0, str(scripts))
    spec = importlib.util.spec_from_file_location("pi_live_watch", scripts / "pi_live_watch.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _flipped_message(plw, now: float, track: int) -> dict:
    dets = [{**d, "conf": d["confidence"]} for d in figures(huddled=True)[:13]]
    dets.append({"box": [1000, 600, 90, 80], "track_id": track, "conf": 0.9, "_shape": (90, 75, 5000)})
    alert = {"track_id": track, "bird_box": [1000, 600, 90, 80], "type": "fallen", "confidence": 0.88,
             "_signal": "isolated+shape", "_evidence": {"isolated": True}}
    m = plw.vision_message_for_detections(dets, W, H, "printed-figures-colour-v1", 1,
                                          {"ok": True, "reason": None}, health_alerts=[alert])
    m["ts"] = iso(now)
    return m


def test_the_pi_camera_flipped_figure_alert_is_an_urgent_push_at_every_run(demo_cfg):
    plw = _pi_live_watch()
    box = Box(demo_cfg)
    events, notes = [], []
    box.broker.client("bridge").subscribe(box.t.events, lambda _t, m: events.append(m))
    box.broker.client("bridge").subscribe(box.t.notify, lambda _t, m: notes.append(m))
    box.run(6, huddled=True)
    for run in range(4):                              # three rehearsals, then the jury
        msg = _flipped_message(plw, box.now + 1, track=10)
        assert errors("vision", msg) == []
        assert "_signal" not in msg["health_alerts"][0]
        box.rt._handle(box.t.vision(1), msg, box.now + 1)
        box.run(3, huddled=True)
        ev = [e for e in events if e["type"] == "health_alert"][-1]
        assert ev["priority"] == "critical" and ev["observed"]["bird_box"] == [1000, 600, 90, 80]
        box.rt._handle(box.t.feedback(), {"event_id": ev["id"], "action": "ack", "user": "farmer"}, box.now)
        box.run(10, huddled=True)
    pushes = [n for n in notes if "health_alert" in n["types"] and "huddling" not in n["body"]]
    assert len(pushes) == 4                           # never held back, never reopened silently


def test_thirteen_huddled_and_one_taken_away_keep_the_fan_at_minimum(demo_cfg):
    box = Box(demo_cfg)
    box.run(30, huddled=True)
    assert box.cmds[-1]["fan_pct"] == pytest.approx(20)
    away = figures(huddled=True)[:13] + [{"box": [1000, 750, 50, 50], "track_id": 14, "confidence": 0.8}]
    end = box.now + 30
    while box.now < end:
        box.now += 1
        box.rt._handle(box.t.telemetry(1), tel(), box.now)
        if int(box.now) % 2 == 0:
            m = vision(box.now, huddled=True)
            m["detections"] = away
            box.rt._handle(box.t.vision(1), m, box.now)
        box.rt.step(box.now)
    assert box.cmds[-1]["fan_pct"] == pytest.approx(20)


def test_each_huddle_is_one_push_with_the_flock_framed_and_spreading_closes_it(demo_cfg):
    box = Box(demo_cfg)
    events, notes = [], []
    box.broker.client("bridge").subscribe(box.t.events, lambda _t, m: events.append(m))
    box.broker.client("bridge").subscribe(box.t.notify, lambda _t, m: notes.append(m))
    box.run(20, huddled=False)
    assert notes == []
    box.run(6, huddled=True)                          # a short cluster: nothing
    box.run(10, huddled=False)
    assert notes == []
    box.run(40, huddled=True)
    ev = [e for e in events if e["type"] == "health_alert"][-1]
    assert ev["key"] == "flock" and ev["observed"]["alert_type"] == "huddling" and ev["priority"] == "critical"
    assert ev["observed"]["bird_box"] == [435, 395, 410, 110] and ev["observed"]["frame_wh"] == [W, H]
    assert "huddling" in ev["diagnosis"]["text"] and errors("event", ev) == []
    assert len(notes) == 1                            # once, not every report
    assert any("fan stage 0" in a["action"] for a in ev["actions"]) or "20 %" in ev["diagnosis"]["text"]
    box.run(25, huddled=False)
    assert [e for e in events if e["id"] == ev["id"]][-1]["cleared_at"] is not None
    box.run(30, huddled=True)                         # the next huddle is a new push
    assert len(notes) == 2


def test_huddle_alert_without_a_temperature_says_the_fan_was_not_touched(demo_cfg):
    box = Box(demo_cfg)
    events = []
    box.broker.client("bridge").subscribe(box.t.events, lambda _t, m: events.append(m))
    box.cmds.append({})                               # no temperature: the edge sends no fan command
    box.run(30, huddled=True, t=None)
    assert box.cmds == [{}]
    ev = [e for e in events if e["type"] == "health_alert"][-1]
    assert "no temperature reading" in ev["diagnosis"]["text"]


def test_no_huddle_push_outside_the_demo():
    box = Box(Config.load())
    notes = []
    box.broker.client("bridge").subscribe(box.t.notify, lambda _t, m: notes.append(m))
    box.run(400, huddled=True)
    assert not [n for n in notes if "huddling" in n.get("body", "")]


def test_a_flipped_chick_is_pushed_at_once_and_the_title_says_so(demo_cfg):
    box = Box(demo_cfg)
    notes = []
    box.broker.client("bridge").subscribe(box.t.notify, lambda _t, m: notes.append(m))
    box.run(6, huddled=False)
    msg = vision(box.now + 0.3, huddled=False)
    msg["health_alerts"] = [{"track_id": 3, "bird_box": [610, 330, 60, 60], "type": "flipped", "confidence": 0.97,
                             "clip_url": None, "snapshot_url": None}]
    box.rt._handle(box.t.vision(1), msg, box.now + 0.3)          # no step(): the push is already out
    assert len(notes) == 1 and notes[0]["title"].endswith("chick flipped")


def test_the_huddle_push_title_says_flock_huddling(demo_cfg):
    box = Box(demo_cfg)
    notes = []
    box.broker.client("bridge").subscribe(box.t.notify, lambda _t, m: notes.append(m))
    box.run(30, huddled=True)
    assert notes and notes[0]["title"].endswith("flock huddling")


# ---------------------------------------------------------------------------------- cooling direction
def test_birds_against_the_walls_put_the_fan_to_full_and_spreading_brings_it_back(demo_cfg):
    """The other half of the closed loop: birds escaping heat press against the walls."""
    box = Box(demo_cfg)
    assert box.run(20, huddled=False)["fan_pct"] == 60
    assert box.decisions[-1]["inputs"]["behaviour"]["at_walls_ratio"] < 0.3   # spread over the mat: not at walls
    cmd = box.run(16, huddled="walls")                           # 4 s sustain + the 10 s dwell, with margin
    assert cmd["fan_pct"] == 100
    dec = box.decisions[-1]
    assert "L3_SPREAD_SEEN" in dec["reasons"] and "walls" in dec["explanation"]
    assert errors("decision", dec) == []
    assert box.run(15, huddled=False)["fan_pct"] == 60          # back on the mat: the baseline again


def test_the_walls_never_drive_the_fan_alone_outside_the_demo():
    box = Box(Config.load())
    box.run(60, huddled="walls")
    assert all("L3_SPREAD_SEEN" not in d["reasons"] for d in box.decisions)


def test_the_lcd_names_the_camera_reason():
    from spg.runtime.edge_main import _reason_words

    assert _reason_words({"reasons": ["COLD_MIN_VENT", "DEMO_BASELINE", "L3_HUDDLING_SEEN"]}) == "flock huddling"
    assert _reason_words({"reasons": ["DEMO_BASELINE", "L3_SPREAD_SEEN"]}) == "birds at the walls"
    assert _reason_words({"reasons": ["COLD_MIN_VENT", "DEMO_BASELINE"]}) == "flock normal"
