"""Firebase bridge logic on the simulated farm, with an in-memory cloud. The real Firestore client
is covered by test_bridge_emulator.py and the security rules by firebase/tests/rules.test.js."""
from __future__ import annotations

import pytest

from bridge.firebase_bridge import FirebaseBridge
from bridge.outbox import CloudRejected, CloudUnavailable, Outbox
from spg.config import Config
from spg.runtime.bus import LocalBroker
from spg.runtime.edge_main import EdgeRuntime
from spg.runtime.esp32_sim_main import SimWorld
from spg.runtime.topics import Topics
from spg.sim.runner import load_scenario
from spg.timeutil import iso

from .conftest import SCEN

FARM = "zaghouan-01"
F = f"farms/{FARM}"


class FakeCloud:
    def __init__(self):
        self.docs: dict[str, dict] = {}
        self.online = True
        self.writes = 0
        self.members = {"farmer1": "farmer", "team1": "team"}
        self.tokens = ["tok-a", "tok-b"]
        self.reject_paths: set[str] = set()

    def _check(self, path=""):
        if not self.online:
            raise CloudUnavailable("offline")
        if path in self.reject_paths:
            raise CloudRejected("bad document")

    def set_doc(self, path, doc):
        self._check(path)
        self.writes += 1
        self.docs[path] = doc

    def update_doc(self, path, fields):
        self._check(path)
        self.writes += 1
        self.docs.setdefault(path, {}).update(fields)

    def member_role(self, farm, uid):
        self._check()
        return self.members.get(uid)

    def member_tokens(self, farm):
        self._check()
        return list(self.tokens)


class FakeMessenger:
    def __init__(self, cloud):
        self.cloud, self.sent = cloud, []

    def send(self, tokens, title, body, data):
        if not self.cloud.online:
            raise CloudUnavailable("offline")
        self.sent.append((tokens, title, body, data))
        return len(tokens)


class Rig:
    def __init__(self, scenario, outbox=None):
        self.cfg = Config.load()
        self.broker = LocalBroker()
        sc = load_scenario(SCEN / f"{scenario}.yaml")
        self.edge = EdgeRuntime(self.broker.client("edge"), self.cfg, 1, sim_clock=True)
        self.world = SimWorld(sc, self.cfg, self.broker.client("esp32-z1"), self.broker.client("sim"))
        self.world.now = self.world.sim.start
        self.steps = self.world.steps()
        self.cloud = FakeCloud()
        self.fcm = FakeMessenger(self.cloud)
        self.outbox = outbox or Outbox()
        self.bridge = FirebaseBridge(self.broker.client("bridge"), self.cloud, self.fcm, self.outbox, self.cfg,
                                     clock=lambda: self.world.now)
        self.state = f"{F}/zones/1/state/current"

    def advance(self, hours=None):
        end = None if hours is None else self.world.now + hours * 3600
        for _ in self.steps:
            self.bridge.step(self.world.now)
            if end is not None and self.world.now >= end:
                return

    def command(self, cid, **d):
        doc = {"status": "pending", "created_at": iso(self.world.now), **d}
        self.bridge.handle_command(cid, doc)
        self.bridge.step(self.world.now)

    def status(self, cid):
        return self.cloud.docs[f"{F}/commands/{cid}"]["status"]

    def manual(self, cid="c1", uid="farmer1", fan_pct=70, mode="MANUAL"):
        d = {"type": "manual", "uid": uid, "zone": 1, "mode": mode}
        if mode == "MANUAL":
            d["fan_pct"] = fan_pct
        self.command(cid, **d)


@pytest.fixture(scope="module")
def day():
    rig = Rig("warm_day_regulation")
    rig.advance(24)
    return rig


# ----------------------------------------------------------------------------- mirror
def test_state_history_stay_under_the_spark_quota(day):
    assert day.cloud.writes < 2000            # free quota: 20k/day; the design target is about 2k
    state = day.cloud.docs[day.state]
    assert state["zone"] == 1 and "edge_seen_at" in state and "explanation" in state["decision"]
    assert isinstance(state["decision"]["error_c"], float)     # the app shows the felt temperature from it


def test_history_is_five_minute_aggregates(day):
    hist = {k: v for k, v in day.cloud.docs.items() if "/history/" in k}
    assert 285 <= len(hist) <= 289
    h = hist[sorted(hist)[10]]
    assert h["bucket_s"] == 300 and h["n"] == 30                         # 10 s telemetry
    assert h["t_min"] <= h["t_mean"] <= h["t_max"] and h["fan_min"] <= h["fan_max"]
    assert len(h["band_c"]) == 2 and h["band_c"][0] < h["band_c"][1]   # shaded on the app's chart


def test_bridge_never_mirrors_raw_telemetry(day):
    assert not any("/telemetry" in k for k in day.cloud.docs)


def test_state_is_written_at_once_when_the_mode_changes():
    rig = Rig("warm_day_regulation")
    rig.advance(0.2)
    before = rig.cloud.docs[rig.state]["edge_seen_at"]
    rig.manual()
    rig.advance(20 / 3600)
    st = rig.cloud.docs[rig.state]
    assert st["mode"] == "MANUAL" and st["edge_seen_at"] != before


def test_fan_speed_is_mirrored_before_the_periodic_refresh():
    rig = Rig("warm_day_regulation")
    rig.advance(0.2)
    telemetry = rig.bridge.tel.copy()
    fan_pct = 100 if telemetry["fan_pct"] != 100 else 75
    rig.world.now += 10
    rig.broker.client("controller").publish(rig.bridge.t.telemetry(1), {
        **telemetry, "ts": iso(rig.world.now), "fan_pct": fan_pct,
    })
    rig.bridge.step(rig.world.now)
    assert rig.cloud.docs[rig.state]["fan_pct"] == fan_pct


def test_events_are_mirrored_once_per_id_with_their_latest_state():
    rig = Rig("fan_failure")
    rig.advance()
    mirrored = {k.split("/")[-1]: v for k, v in rig.cloud.docs.items() if "/events/" in k}
    assert mirrored.keys() == rig.edge.em.events.keys()
    for eid, ev in rig.edge.em.events.items():
        assert mirrored[eid]["state"] == ev["state"]


# ----------------------------------------------------------------------------- push
def test_alert_to_fcm_latency_is_logged():
    rig = Rig("fan_failure")
    rig.advance()
    assert rig.fcm.sent, "no push was sent"
    tokens, title, body, data = rig.fcm.sent[0]
    assert tokens == ["tok-a", "tok-b"] and title and all(isinstance(v, str) for v in data.values())
    log = rig.outbox.push_log()
    assert len(log) == len(rig.fcm.sent)
    assert all(0 <= r["latency_s"] <= 10 and r["success"] == 2 and r["event_ids"] for r in log)


def test_tokens_are_cached_between_pushes():
    rig = Rig("fan_failure")
    calls = []
    orig = rig.cloud.member_tokens
    rig.cloud.member_tokens = lambda f: (calls.append(1), orig(f))[1]
    rig.advance()
    assert 1 <= len(calls) <= len(rig.fcm.sent)
    assert len(calls) < len(rig.fcm.sent) or len(rig.fcm.sent) == 1


# ----------------------------------------------------------------------------- outage
def test_outbox_flushes_after_an_internet_cut():
    rig = Rig("fan_failure")
    fault_h = next(f["at_h"] for f in rig.world.sc["faults"] if f["kind"] == "fan_failure")
    rig.advance(fault_h - 0.2)
    rig.cloud.online = False
    writes = rig.cloud.writes
    rig.advance(0.5)                                     # the fan fails during the outage
    assert rig.cloud.writes == writes and len(rig.outbox) > 0 and rig.bridge.cloud_ok is False
    queued = len(rig.outbox)
    assert not any(e["type"] == "fan_stopped" for k, e in rig.cloud.docs.items() if "/events/" in k)
    rig.cloud.online = True
    rig.advance(30 / 3600)
    assert len(rig.outbox) == 0 and rig.bridge.cloud_ok is True and queued > 0
    assert any(e["type"] == "fan_stopped" for k, e in rig.cloud.docs.items() if "/events/" in k)
    assert rig.fcm.sent                                  # the alert is pushed after the outage
    assert max(r["latency_s"] for r in rig.outbox.push_log()) > 60     # and the delay is on record


def test_outage_coalesces_state_writes():
    rig = Rig("warm_day_regulation")
    rig.advance(0.1)
    rig.cloud.online = False
    rig.advance(1.0)
    state_items = rig.outbox._db.execute("SELECT COUNT(*) FROM outbox WHERE key='state'").fetchone()[0]
    assert state_items == 1
    assert len(rig.outbox) < 20                           # 1 h offline: 1 state + 12 history + events


def test_outbox_survives_a_restart(tmp_path):
    db = tmp_path / "outbox.sqlite"
    o = Outbox(db)
    o.put("set", "a/b", {"x": 1}, 1.0, key="k")
    o.put("set", "a/c", {"x": 2}, 2.0)
    o.close()
    again = Outbox(db)
    got = []
    assert again.flush(lambda kind, path, doc, created: got.append((path, doc))) == 2
    assert got == [("a/b", {"x": 1}), ("a/c", {"x": 2})]


def test_outbox_keeps_order_stops_on_failure_and_drops_rejected_items():
    o = Outbox()
    for i in range(3):
        o.put("set", f"p{i}", {}, i)
    seen = []

    def deliver(kind, path, doc, created):
        if path == "p0":
            raise CloudRejected("bad")
        if path == "p2":
            raise CloudUnavailable("net")
        seen.append(path)

    with pytest.raises(CloudUnavailable):
        o.flush(deliver)
    assert seen == ["p1"] and len(o) == 1 and o.dropped_rejected == 1


def test_a_full_outbox_drops_old_mirrors_but_keeps_pushes():
    o = Outbox(max_items=3)
    o.put("fcm", "", {"n": 1}, 1)
    for i in range(5):
        o.put("set", f"p{i}", {}, i)
    kinds = [r[0] for r in o._db.execute("SELECT kind FROM outbox ORDER BY id")]
    assert "fcm" in kinds and len(o) == 3 and o.dropped_full == 3


def test_edge_learns_that_the_cloud_is_unreachable():
    cfg = Config.load()
    broker = LocalBroker()
    t = Topics(FARM)
    edge = EdgeRuntime(broker.client("edge"), cfg, 1, sim_clock=False)
    beats = []
    broker.client("x").subscribe(t.heartbeat, lambda _t, m: beats.append(m))
    assert edge.cloud_ok is False                         # unknown: the safe assumption
    cloud = FakeCloud()
    br = FirebaseBridge(broker.client("bridge"), cloud, FakeMessenger(cloud), Outbox(), cfg, clock=lambda: 1000.0)
    br.step(1000.0)
    assert edge.cloud_ok is True
    edge.step(1000.0)
    assert beats[-1]["cloud_ok"] is True
    cloud.online = False
    br.outbox.put("set", "a/b", {}, 1000.0)
    br.step(1001.0)
    assert edge.cloud_ok is False
    edge.step(1020.0)
    assert beats[-1]["cloud_ok"] is False
    cloud.online = True
    br.step(1010.0)
    assert edge.cloud_ok is True


def test_an_internet_cut_is_noticed_in_seconds_even_with_nothing_to_write():
    cfg = Config.load()
    broker = LocalBroker()
    edge = EdgeRuntime(broker.client("edge"), cfg, 1, sim_clock=False)
    cloud = FakeCloud()
    online = {"v": True}
    br = FirebaseBridge(broker.client("bridge"), cloud, FakeMessenger(cloud), Outbox(), cfg,
                        clock=lambda: 1000.0, reach=lambda: online["v"])
    period = cfg.farm["cloud"]["reachability_check_s"]
    assert 0 < period <= 5
    br.step(1000.0)
    assert edge.cloud_ok is True
    online["v"] = False                                  # the Pi's internet is pulled
    t = 1000.0
    while edge.cloud_ok and t < 1060:
        t += 1
        br.step(t)
    assert edge.cloud_ok is False and t - 1000.0 <= 2 * period + 1
    online["v"] = True
    while not edge.cloud_ok and t < 1120:
        t += 1
        br.step(t)
    assert edge.cloud_ok is True


# ----------------------------------------------------------------------------- commands
def test_manual_round_trip_is_applied_only_when_telemetry_confirms():
    rig = Rig("warm_day_regulation")
    rig.advance(1.0)
    rig.manual(fan_pct=70)
    assert rig.status("c1") == "sent"                     # published, not yet seen by the controller
    rig.advance(30 / 3600)
    doc = rig.cloud.docs[f"{F}/commands/c1"]
    assert doc["status"] == "applied" and doc["mode"] == "MANUAL"
    assert rig.cloud.docs[rig.state]["mode"] == "MANUAL"
    rig.manual("c2", mode="AUTO")
    rig.advance(30 / 3600)
    assert rig.status("c2") == "applied"
    assert rig.cloud.docs[rig.state]["mode"] in ("AUTO", "FALLBACK")


def test_manual_above_the_age_limit_is_reported_as_clamped():
    rig = Rig("winter_brooding")
    rig.advance(0.5)
    rig.manual(fan_pct=100)                               # max_fan_pct for chicks is about 30 %
    rig.advance(30 / 3600)
    doc = rig.cloud.docs[f"{F}/commands/c1"]
    assert doc["status"] == "clamped" and doc["overrides"] and doc["fan_pct"] < 100


def test_team_and_strangers_cannot_command_the_fan():
    rig = Rig("warm_day_regulation")
    rig.advance(0.5)
    rig.manual("c1", uid="team1")
    rig.manual("c2", uid="stranger")
    rig.advance(30 / 3600)
    assert rig.status("c1") == "rejected" and rig.status("c2") == "rejected"
    assert rig.cloud.docs[rig.state]["mode"] != "MANUAL"


def test_an_old_command_expires_and_never_moves_the_fan():
    rig = Rig("warm_day_regulation")
    rig.advance(1.0)
    rig.bridge.handle_command("c1", {"status": "pending", "created_at": iso(rig.world.now - 61), "type": "manual",
                                     "uid": "farmer1", "zone": 1, "mode": "MANUAL", "fan_pct": 90})
    rig.bridge.step(rig.world.now)
    rig.advance(30 / 3600)
    assert rig.status("c1") == "expired"
    assert rig.cloud.docs[rig.state]["mode"] != "MANUAL"


def test_a_command_is_processed_once():
    rig = Rig("warm_day_regulation")
    rig.advance(0.5)
    sent = []
    rig.broker.client("x").subscribe(Topics(FARM).cmd_manual(1), lambda _t, m: sent.append(m))
    for _ in range(3):
        rig.manual("same")
    assert len(sent) == 1


@pytest.mark.parametrize("bad", [{"fan_pct": 150}, {"mode": "OFF"}, {"zone": 9}, {"type": "reboot"},
                                 {"created_at": None}])
def test_invalid_commands_are_rejected(bad):
    rig = Rig("cold_no_heater")
    rig.advance(0.05)
    doc = {"status": "pending", "created_at": iso(rig.world.now), "type": "manual", "uid": "farmer1", "zone": 1,
           "mode": "MANUAL", "fan_pct": 50, **bad}
    rig.bridge.handle_command("c1", doc)
    rig.bridge.step(rig.world.now)
    assert rig.status("c1") == "rejected"


def test_unconfirmed_when_the_controller_never_shows_it():
    rig = Rig("warm_day_regulation")
    rig.advance(0.5)
    rig.bridge._pending.clear()
    from bridge.firebase_bridge import _Pending
    rig.bridge._pending["c9"] = _Pending("c9", "MANUAL", 42.0, rig.world.now)
    rig.bridge.step(rig.world.now + 31)
    assert rig.status("c9") == "unconfirmed"


@pytest.mark.parametrize("uid,sms_expected", [("farmer1", False), ("team1", True)])
def test_only_the_farmers_ack_stops_the_sms(uid, sms_expected):
    rig = Rig("fan_failure")
    rig.world.sim.farmer["ack_after_s"] = None
    fault_h = next(f["at_h"] for f in rig.world.sc["faults"] if f["kind"] == "fan_failure")
    rig.advance(fault_h + 60 / 3600)
    ev = next(e for e in rig.edge.em.events.values() if e["type"] == "fan_stopped")
    rig.command("a1", type="feedback", uid=uid, event_id=ev["id"], action="ack")
    rig.advance(10 / 60)
    assert any(s["alarm"] == "fan_stopped" for s in rig.world.r.sms) is sms_expected
    assert rig.status("a1") == ("rejected" if sms_expected else "applied")


def test_team_can_confirm_an_event():
    rig = Rig("fan_failure")
    rig.world.sim.farmer["ack_after_s"] = None
    fault_h = next(f["at_h"] for f in rig.world.sc["faults"] if f["kind"] == "fan_failure")
    rig.advance(fault_h + 60 / 3600)
    ev = next(e for e in rig.edge.em.events.values() if e["type"] == "fan_stopped")
    rig.command("f1", type="feedback", uid="team1", event_id=ev["id"], action="confirm")
    rig.advance(30 / 3600)
    assert rig.status("f1") == "applied"
    assert rig.edge.em.events[ev["id"]]["verdict"]["value"] == "confirmed"


# ----------------------------------------------------------------------------- why + weather
def test_the_why_of_each_decision_reaches_the_app(day):
    why = day.cloud.docs[day.state]["decision"]["why"]
    assert why["rule"] and why["band_c"][0] < why["band_c"][1] and "fan_pct" in why
    hist = [v for k, v in day.cloud.docs.items() if "/history/" in k]
    assert all("why" in h and "changed" in h for h in hist)
    changed = [h for h in hist if h["changed"]]
    assert changed, "a warm day changes the fan stage at least once"
    assert all(h["why"]["rule"] != "IN_BAND_HOLD" or h["why"]["stage"] != h["why"]["prev_stage"] for h in changed)


def test_tomorrows_weather_is_mirrored_and_pushed():
    rig = Rig("warm_day_regulation")
    rig.advance(0.01)
    edge = rig.broker.client("edge")
    t = Topics(FARM)
    rep = {"ts": iso(rig.world.now), "date": "2026-11-22", "t_min_c": 9.0, "t_max_c": 18.0,
           "advisories": ["cold"], "fetched_at": iso(rig.world.now), "stale": False, "text": "cold"}
    edge.publish(t.weather, rep, qos=1, retain=True)
    edge.publish(t.notify, {"ts": iso(rig.world.now), "kind": "weather", "priority": "medium", "zone": 1,
                            "event_ids": [], "types": [], "weather": ["cold"], "t_min_c": 9.0, "t_max_c": 18.0,
                            "title": "Weather warning for tomorrow", "body": "Tomorrow down to 9 °C"}, qos=1)
    rig.bridge.step(rig.world.now)
    doc = rig.cloud.docs[f"{F}/weather/current"]
    assert doc["advisories"] == ["cold"] and doc["t_min_c"] == 9.0 and "received_at" in doc
    tokens, title, body, data = rig.fcm.sent[-1]
    assert title == "Weather warning for tomorrow" and data["kind"] == "weather" and data["event_ids"] == ""


def test_a_push_never_waits_behind_photos_or_a_backlog():
    box = Outbox()
    box.put("set", "farms/f/zones/1/camera/media/ev-1", {"frame_b64": "x" * 1000}, 1.0)
    for i in range(50):                                   # a backlog after an internet cut
        box.put("set", f"farms/f/zones/1/readings/{i}", {"i": i}, 2.0 + i)
    box.put("fcm", "", {"event_ids": ["ev-2"]}, 60.0)
    order = []
    box.flush(lambda kind, path, doc, created: order.append(kind))
    assert order[0] == "fcm" and order.count("fcm") == 1 and len(order) == 52
