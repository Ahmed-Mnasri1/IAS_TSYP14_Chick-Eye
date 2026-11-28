"""Multi-camera fusion service on the Pi (docs/multi-camera.md).

Subscribes to every camera of a zone (farm/{farm}/zone/{z}/vision/cam/+), fuses them on the zone's
floor map, publishes one contract v1 message on farm/{farm}/zone/{z}/vision (what the edge runtime
already reads) and the floor map on farm/{farm}/zone/{z}/vision/map.

A fusion step runs as soon as every online camera has sent a new frame, or every `period_s` at the
latest, so a camera that stops does not stop the others: its area turns blind.

    python -m spg.runtime.fusion_main --user fusion --password ...
"""
from __future__ import annotations

import argparse
import logging
import threading
import time

from ..config import Config
from ..multicam import FusionEngine, load_layouts
from .bus import Bus
from .topics import Topics

log = logging.getLogger(__name__)


class FusionService:
    def __init__(self, bus: Bus, cfg: Config, zone: int = 1, period_s: float | None = None,
                 clock=time.time):
        mc, layouts = load_layouts(cfg.config_dir, cfg.farm)
        if zone not in layouts:
            raise SystemExit(f"zone {zone} has no camera layout in config/cameras.yaml")
        self.bus, self.zone, self.clock = bus, zone, clock
        self.t = Topics(cfg.farm["farm_id"])
        self.engine = FusionEngine(layouts[zone], mc)
        self.period_s = float(period_s or cfg.timing.get("vision_period_s", 10))
        self._lock = threading.Lock()
        self._last = -1e18
        bus.subscribe(self.t.vision_cam(zone), self._on_camera)

    def _on_camera(self, topic: str, msg: dict) -> None:
        cam = topic.rsplit("/", 1)[-1]
        if msg.get("camera") is None:
            msg = {**msg, "camera": cam}        # the topic names the camera when the publisher does not
        elif msg["camera"] != cam:
            log.warning("camera %s published on the topic of %s: ignored", msg["camera"], cam)
            return
        with self._lock:
            if self.engine.on_camera(msg) and self.engine.ready():
                self._step(self.clock())

    def _step(self, now: float) -> None:
        out = self.engine.fuse(now)
        self._last = now
        self.bus.publish(self.t.vision(self.zone), out["vision"])
        self.bus.publish(self.t.vision_map(self.zone), out["map"], retain=True)

    def tick(self, now: float | None = None) -> None:
        """The fallback timer: fuse with what we have when a camera is late."""
        now = self.clock() if now is None else now
        with self._lock:
            if now - self._last >= self.period_s and self.engine.latest:
                self._step(now)

    def run_forever(self, period_s: float = 1.0) -> None:
        while True:
            self.tick()
            time.sleep(period_s)


def main() -> None:
    from .bus import MqttBus

    ap = argparse.ArgumentParser(description="SPG multi-camera fusion on MQTT")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--user", default="fusion")
    ap.add_argument("--password", default=None)
    ap.add_argument("--zone", type=int, default=1)
    ap.add_argument("--period", type=float, default=None, help="s; default timing.vision_period_s")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    cfg = Config.load()
    bus = MqttBus("spg-fusion", a.host, a.port, a.user, a.password)
    FusionService(bus, cfg, a.zone, a.period).run_forever()


if __name__ == "__main__":
    main()
