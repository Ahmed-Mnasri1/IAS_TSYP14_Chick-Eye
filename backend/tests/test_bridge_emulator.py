"""The bridge against the real Firestore client and emulator. Run with `npm run test:bridge` in firebase/
(`firebase emulators:exec`), which sets FIRESTORE_EMULATOR_HOST. Skipped otherwise."""
from __future__ import annotations

import os
import time

import pytest

from bridge.cloud import FirestoreCloud, LogMessenger
from bridge.firebase_bridge import FirebaseBridge
from bridge.outbox import Outbox
from spg.config import Config
from spg.runtime.bus import LocalBroker
from spg.runtime.topics import Topics
from spg.timeutil import iso

pytestmark = pytest.mark.skipif(not os.environ.get("FIRESTORE_EMULATOR_HOST"), reason="needs the Firestore emulator")

FARM = "zaghouan-01"
F = f"farms/{FARM}"


def wait_for(cond, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        v = cond()
        if v:
            return v
        time.sleep(0.05)
    return cond()


def telemetry(now, mode="AUTO", req=30.0):
    return {"ts": iso(now), "zone": 1, "mode": mode, "age_days": 8.0, "target_c": 27.0, "t_air_c": 27.1, "rh_pct": 60.0,
            "sensor_status": "ok", "fan_request_pct": req, "fan_pct": req, "fan_rpm": 1800, "fan_running": True,
            "mains_ok": True, "overrides": [], "active_alarms": []}


@pytest.fixture
def rig():
    from google.auth.credentials import AnonymousCredentials
    from google.cloud import firestore

    client = firestore.Client(project="demo-spg", credentials=AnonymousCredentials())
    client.document(F).set({"name": "Pilot", "members": {"farmer1": "farmer", "team1": "team"}})
    client.document("users/farmer1").set({"fcm_tokens": ["tok-1"]})
    client.document("users/team1").set({"fcm_tokens": ["tok-2", "tok-1"]})
    broker = LocalBroker()
    cloud = FirestoreCloud(client)
    bridge = FirebaseBridge(broker.client("bridge"), cloud, LogMessenger(), Outbox(), Config.load())
    watch = cloud.watch_commands(FARM, bridge.handle_command)
    yield client, broker, cloud, bridge
    watch.unsubscribe()
    for doc in client.collection(f"{F}/commands").stream():
        doc.reference.delete()


def test_documents_reach_firestore(rig):
    client, broker, cloud, bridge = rig
    t = Topics(FARM)
    edge = broker.client("edge")
    edge.publish(t.telemetry(1), telemetry(time.time()))
    edge.publish(t.events, {"id": "ev-emu-1", "zone": 1, "type": "fan_stopped", "state": "ACTIVE_UNACK"})
    bridge.step()
    state = client.document(f"{F}/zones/1/state/current").get().to_dict()
    assert state["mode"] == "AUTO" and state["t_air_c"] == 27.1
    assert client.document(f"{F}/events/ev-emu-1").get().to_dict()["state"] == "ACTIVE_UNACK"
    assert bridge.cloud_ok is True


def test_roles_and_tokens_are_read_from_firestore(rig):
    client, _, cloud, _ = rig
    assert cloud.member_role(FARM, "farmer1") == "farmer"
    assert cloud.member_role(FARM, "team1") == "team"
    assert cloud.member_role(FARM, "stranger") is None
    assert cloud.member_tokens(FARM) == ["tok-1", "tok-2"]
    client.document("users/farmer1").set({"fcm_tokens": ["tok-1"], "lang": "ar"})
    client.document("users/team1").set({"fcm_tokens": ["tok-2"]})       # no choice yet: English
    assert cloud.member_tokens_by_lang(FARM) == {"ar": ["tok-1"], "en": ["tok-2"]}


def test_manual_round_trip_through_a_real_listener(rig):
    from google.cloud import firestore

    client, broker, _, bridge = rig
    t = Topics(FARM)
    got = []
    edge = broker.client("edge")
    edge.subscribe(t.cmd_manual(1), lambda _t, m: got.append(m))
    ref = client.document(f"{F}/commands/emu-1")
    ref.set({"type": "manual", "uid": "farmer1", "status": "pending", "zone": 1, "mode": "MANUAL", "fan_pct": 55,
             "created_at": firestore.SERVER_TIMESTAMP})
    assert wait_for(lambda: got), "the listener did not deliver the command"
    assert got[0]["fan_pct"] == 55 and got[0]["user"] == "farmer1"
    bridge.step()
    assert ref.get().to_dict()["status"] == "sent"
    edge.publish(t.telemetry(1), telemetry(time.time(), mode="MANUAL", req=55.0))
    bridge.step()
    assert ref.get().to_dict()["status"] == "applied"


def test_listener_rejects_the_team_and_expires_old_commands(rig):
    from datetime import datetime, timedelta, timezone

    from google.cloud import firestore

    client, broker, _, bridge = rig
    got = []
    broker.client("edge").subscribe(Topics(FARM).cmd_manual(1), lambda _t, m: got.append(m))
    team = client.document(f"{F}/commands/emu-team")
    old = client.document(f"{F}/commands/emu-old")
    team.set({"type": "manual", "uid": "team1", "status": "pending", "zone": 1, "mode": "MANUAL", "fan_pct": 55,
              "created_at": firestore.SERVER_TIMESTAMP})
    old.set({"type": "manual", "uid": "farmer1", "status": "pending", "zone": 1, "mode": "MANUAL", "fan_pct": 55,
             "created_at": datetime.now(timezone.utc) - timedelta(seconds=120)})

    def done():
        bridge.step()
        return team.get().to_dict()["status"] != "pending" and old.get().to_dict()["status"] != "pending"

    assert wait_for(done)
    assert team.get().to_dict()["status"] == "rejected" and old.get().to_dict()["status"] == "expired"
    assert got == []


def test_camera_snapshot_is_stored_as_bytes(rig):
    """The remote view of the Camera tab: the JPEG is a Firestore Blob, under 1 MiB, with its boxes."""
    from edge_api.camera import CameraHub, SyntheticPen

    client, broker, _cloud, bridge = rig
    hub = CameraHub(SyntheticPen())
    for i in range(8):
        hub.tick(1_795_000_000.0 + i * 0.25)
    t = Topics(FARM)
    broker.client("edge").publish(t.zone(1, "camera/snapshot"), hub.snapshot_message("periodic"))
    bridge.step()
    doc = wait_for(lambda: client.document(f"{F}/zones/1/camera/latest").get().to_dict())
    assert isinstance(doc["jpeg"], bytes) and doc["jpeg"][:2] == b"\xff\xd8"
    assert len(doc["jpeg"]) < 200_000 and len(doc["detections"]) == 5
