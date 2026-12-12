"""Run the Firebase bridge on the edge box.

Emulator (no account):
    FIRESTORE_EMULATOR_HOST=127.0.0.1:8085 python -m bridge.main --password <bridge pw>
Real project: keep the service-account key OUTSIDE git (see .gitignore):
    python -m bridge.main --key secrets/firebase-key.json --password <bridge pw>
"""
from __future__ import annotations

import argparse
import logging
import os
import time

from spg.config import Config
from spg.runtime.bus import MqttBus
from spg.runtime.topics import Topics

from .cloud import FcmMessenger, FirestoreCloud, LogMessenger
from .firebase_bridge import FirebaseBridge, internet_reachable
from .outbox import Outbox


EMULATOR_PROJECT = "demo-spg"


def choose_project(cli: str | None, configured: str, emulator: bool) -> str:
    """With the emulator, only a demo-* project: a test can never address the real project."""
    if emulator:
        return cli if cli and cli.startswith("demo-") else EMULATOR_PROJECT
    return cli or configured


def _firestore(project: str, key: str | None):
    if os.environ.get("FIRESTORE_EMULATOR_HOST"):
        from google.auth.credentials import AnonymousCredentials
        from google.cloud import firestore

        return firestore.Client(project=project, credentials=AnonymousCredentials()), LogMessenger()
    if project.startswith("demo-"):
        raise SystemExit(f"{project} is an emulator-only project: set FIRESTORE_EMULATOR_HOST, or use a real project")
    if not key:
        raise SystemExit("--key <service-account.json> is required for a real Firebase project")
    import firebase_admin
    from firebase_admin import credentials, firestore as admin_firestore

    # httpTimeout: the SDK default is 120 s, so one stuck connection on a jittery hotspot held every
    # push for 2 min (seen 2026-12-12). 10 s, then its own retry on a fresh connection.
    app = firebase_admin.initialize_app(credentials.Certificate(key), {"projectId": project, "httpTimeout": 10})
    return admin_firestore.client(app), FcmMessenger(app)


def main() -> None:
    ap = argparse.ArgumentParser(description="SPG Firebase bridge")
    ap.add_argument("--project", default=None)
    ap.add_argument("--key", default=os.environ.get("SPG_FIREBASE_KEY"))
    ap.add_argument("--outbox", default="data/outbox.sqlite")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--password", default=os.environ.get("SPG_BRIDGE_PASSWORD"))
    ap.add_argument("--zone", type=int, default=1)
    ap.add_argument("--camera-lan-url", default=os.environ.get("SPG_CAMERA_LAN_URL"),
                    help="the edge API as the phone sees it on the farm network, e.g. http://192.168.43.10:8080")
    ap.add_argument("--demo", action="store_true",
                    help="jury demo: merge config/demo.yaml (the zone state reaches the app every 10 s, not 60)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = Config.load()
    if a.demo:
        cfg = cfg.with_overlay(cfg.config_dir / "demo.yaml")
    t = Topics(cfg.farm["farm_id"])
    project = choose_project(a.project, cfg.farm["cloud"]["project_id"], bool(os.environ.get("FIRESTORE_EMULATOR_HOST")))
    client, messenger = _firestore(project, a.key)
    os.makedirs(os.path.dirname(a.outbox) or ".", exist_ok=True)
    bus = MqttBus("spg-bridge", a.host, a.port, "bridge", a.password,
                  will=(t.bridge_status, {"ts": None, "cloud_ok": False}))
    cloud = FirestoreCloud(client)
    lan = None
    if a.camera_lan_url and os.environ.get("SPG_CAMERA_TOKEN"):
        lan = {"base_url": a.camera_lan_url.rstrip("/"), "camera_token": os.environ["SPG_CAMERA_TOKEN"]}
    bridge = FirebaseBridge(bus, cloud, messenger, Outbox(a.outbox), cfg, a.zone, edge_lan=lan,
                            reach=internet_reachable)
    cloud.watch_commands(bridge.farm, bridge.handle_command)
    while True:
        bridge.step()
        time.sleep(1.0)


if __name__ == "__main__":
    main()
