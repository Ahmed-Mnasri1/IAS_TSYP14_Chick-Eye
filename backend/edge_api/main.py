"""Run the edge API on the farm box: ingest from Mosquitto into SQLite and serve HTTP.

    SPG_API_TOKEN=<random, >= 16 chars> python -m edge_api.main --db data/spg.sqlite \
        --edge-password <edge pw> --bridge-password <bridge pw>

Camera tab (optional): --camera synthetic | video:<file> | device:<n> | url:<rtsp or mjpeg url>,
with SPG_CAMERA_TOKEN (>= 16 chars, read-only, camera routes only). Ahmed's recording as a fake
live stream: --camera video:../cv-feasibility/results/video_test/demo_tracking.mp4
The phone reaches it on the farm network with --http-host 0.0.0.0.
"""
from __future__ import annotations

import argparse
import os

import uvicorn

from spg.config import Config
from spg.runtime.bus import MqttBus
from spg.runtime.topics import Topics

from .api import create_app
from .db import Store
from .ingest import Ingestor


def main() -> None:
    ap = argparse.ArgumentParser(description="SPG edge API (SQLite + FastAPI)")
    ap.add_argument("--db", default="data/spg.sqlite")
    ap.add_argument("--mqtt-host", default="127.0.0.1")
    ap.add_argument("--mqtt-port", type=int, default=1883)
    ap.add_argument("--edge-password", default=os.environ.get("SPG_EDGE_PASSWORD"))
    ap.add_argument("--bridge-password", default=os.environ.get("SPG_BRIDGE_PASSWORD"))
    ap.add_argument("--http-host", default="127.0.0.1")
    ap.add_argument("--http-port", type=int, default=8080)
    ap.add_argument("--camera", default=None, help="synthetic | video:PATH | device:N | url:URL")
    ap.add_argument("--camera-fps", type=float, default=4.0)
    ap.add_argument("--snapshot-period", type=float, default=300.0, help="s between remote snapshots")
    ap.add_argument("--served-by", default="edge", choices=["edge", "backup"],
                    help="who serves this camera: the farm box's edge, or the backup server (shown in the app)")
    ap.add_argument("--cors", nargs="*", default=None, help="origins allowed to read the camera (web app)")
    a = ap.parse_args()
    token = os.environ.get("SPG_API_TOKEN")
    if not token:
        raise SystemExit("set SPG_API_TOKEN (at least 16 characters)")
    cfg = Config.load()
    os.makedirs(os.path.dirname(a.db) or ".", exist_ok=True)
    store = Store(a.db)
    ingest_bus = MqttBus("spg-edge-ingest", a.mqtt_host, a.mqtt_port, "edge", a.edge_password)
    t = Topics(cfg.farm["farm_id"])
    ing = Ingestor(ingest_bus, store, t)
    cmd_bus = MqttBus("spg-edge-api", a.mqtt_host, a.mqtt_port, "bridge", a.bridge_password)
    camera = None
    if a.camera:
        from .camera import CameraHub, make_source

        zone = int(cfg.farm["zones"][0]["id"])
        camera = CameraHub(make_source(a.camera), zone=zone, fps=a.camera_fps, snapshot_period_s=a.snapshot_period,
                           stale_s=float(cfg.timing["vision_stale_s"]),
                           l3_mode=str((cfg.agent.get("l3") or {}).get("mode", "shadow")), served_by=a.served_by,
                           publish=lambda leaf, m: ingest_bus.publish(t.zone(zone, leaf), m, qos=1))
        ingest_bus.subscribe(t.vision(zone), camera.on_vision)
        ingest_bus.subscribe(t.events, camera.on_event)
        camera.start()
    app = create_app(store, cmd_bus, cfg, token, ingest_errors=ing.errors, camera=camera,
                     camera_token=os.environ.get("SPG_CAMERA_TOKEN") or None, cors_origins=a.cors)
    uvicorn.run(app, host=a.http_host, port=a.http_port)


if __name__ == "__main__":
    main()
