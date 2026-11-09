"""Run the edge API on the farm box: ingest from Mosquitto into SQLite and serve HTTP.

    SPG_API_TOKEN=<random, >= 16 chars> python -m edge_api.main --db data/spg.sqlite \
        --edge-password <edge pw> --bridge-password <bridge pw>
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
    a = ap.parse_args()
    token = os.environ.get("SPG_API_TOKEN")
    if not token:
        raise SystemExit("set SPG_API_TOKEN (at least 16 characters)")
    cfg = Config.load()
    os.makedirs(os.path.dirname(a.db) or ".", exist_ok=True)
    store = Store(a.db)
    ingest_bus = MqttBus("spg-edge-ingest", a.mqtt_host, a.mqtt_port, "edge", a.edge_password)
    ing = Ingestor(ingest_bus, store, Topics(cfg.farm["farm_id"]))
    cmd_bus = MqttBus("spg-edge-api", a.mqtt_host, a.mqtt_port, "bridge", a.bridge_password)
    app = create_app(store, cmd_bus, cfg, token, ingest_errors=ing.errors)
    uvicorn.run(app, host=a.http_host, port=a.http_port)


if __name__ == "__main__":
    main()
