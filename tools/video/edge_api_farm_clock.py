"""The edge API for the video's live run: `backend/edge_api/main.py` unchanged, except that the camera hub
judges the age of vision messages on the farm's (simulated, accelerated) clock.

Why: the vision messages carry farm time. The real hub compares them with the wall clock, so in an
accelerated run every message looks hours old and the app shows a false "Vision stale". Frames, the clip
buffer and "camera offline" stay on the wall clock, as for a real camera. The frame timestamp sent to the
app (X-SPG-Ts) is the farm time, like every other time the app shows in the run.

The farm clock comes from live_run.py's /status (polled 10 times a second).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "edge"), str(ROOT / "backend")]

import uvicorn  # noqa: E402

from edge_api.api import create_app  # noqa: E402
from edge_api.camera import CameraHub, make_source  # noqa: E402
from edge_api.db import Store  # noqa: E402
from edge_api.ingest import Ingestor  # noqa: E402
from spg.config import Config  # noqa: E402
from spg.runtime.bus import MqttBus  # noqa: E402
from spg.runtime.topics import Topics  # noqa: E402
from spg.timeutil import iso, parse_iso  # noqa: E402


class FarmClock:
    def __init__(self, url: str):
        self.url, self.sim, self.wall = url, None, None
        threading.Thread(target=self._poll, daemon=True).start()

    def _poll(self) -> None:
        while True:
            try:
                with urllib.request.urlopen(self.url, timeout=1) as r:
                    s = json.load(r)
                self.sim, self.wall = float(s["sim"]), time.time()
            except OSError:
                pass
            time.sleep(0.1)

    def __call__(self) -> float:
        return time.time() if self.sim is None else self.sim


class FarmClockHub(CameraHub):
    farm_clock: FarmClock | None = None

    def detections(self, f):
        """No boxes from the vision messages: in the video they come from the SIMULATED pen's 5 chicks and
        would be drawn over Ahmed's recording, which already shows HIS detections (YOLO11n + ByteTrack, burned
        in by his pipeline). 'none' tells the app the count is unknown, so it does not say "0 birds"."""
        return [], None

    def _vision_stale(self) -> bool:
        v = self.vision.msg
        if v is None:
            return True
        ts = parse_iso(v["ts"])
        return ts is None or abs(self.farm_clock() - ts) > self.stale_s

    def status(self) -> dict:
        s = super().status()
        v = self.vision.msg
        if v is not None and s.get("vision"):
            age = self.farm_clock() - (parse_iso(v["ts"]) or self.farm_clock())
            s["vision"].update(age_s=round(age, 1), stale=abs(age) > self.stale_s)
        return s

    def part_headers(self, f):
        h = super().part_headers(f)
        h["X-SPG-Ts"] = iso(self.farm_clock())
        return h


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--mqtt-port", type=int, default=1886)
    ap.add_argument("--edge-password", required=True)
    ap.add_argument("--bridge-password", required=True)
    ap.add_argument("--http-port", type=int, default=8090)
    ap.add_argument("--camera", required=True)
    ap.add_argument("--cors", nargs="*", default=None)
    ap.add_argument("--farm-clock-url", default="http://127.0.0.1:8098/status")
    a = ap.parse_args()
    cfg = Config.load()
    store = Store(a.db)
    ingest_bus = MqttBus("spg-edge-ingest", "127.0.0.1", a.mqtt_port, "edge", a.edge_password)
    t = Topics(cfg.farm["farm_id"])
    ing = Ingestor(ingest_bus, store, t)
    cmd_bus = MqttBus("spg-edge-api", "127.0.0.1", a.mqtt_port, "bridge", a.bridge_password)
    zone = int(cfg.farm["zones"][0]["id"])
    hub = FarmClockHub(make_source(a.camera), zone=zone, fps=4.0, snapshot_period_s=300.0,
                       stale_s=float(cfg.timing["vision_stale_s"]),
                       l3_mode=str((cfg.agent.get("l3") or {}).get("mode", "shadow")),
                       publish=lambda leaf, m: ingest_bus.publish(t.zone(zone, leaf), m, qos=1))
    hub.farm_clock = FarmClock(a.farm_clock_url)
    ingest_bus.subscribe(t.vision(zone), hub.on_vision)
    ingest_bus.subscribe(t.events, hub.on_event)
    hub.start()
    app = create_app(store, cmd_bus, cfg, os.environ["SPG_API_TOKEN"], ingest_errors=ing.errors, camera=hub,
                     camera_token=os.environ.get("SPG_CAMERA_TOKEN") or None, cors_origins=a.cors)
    uvicorn.run(app, host="127.0.0.1", port=a.http_port)


if __name__ == "__main__":
    main()
