"""Synthetic vision output: what the camera model would publish for a flock in a given climate.

Publishes contract v1 (raw per-zone data). Used to test the vision contract, the app and the
behaviour-feedback agent (L3) without birds. The response curves are illustrative, not measured.
"""
from __future__ import annotations

import math
import random

from ..timeutil import iso

DEFAULT_VISION = {"frame_wh": [1296, 972], "pen_roi_frac": [0.1, 0.1, 0.9, 0.9], "wall_margin_frac": 0.06,
                  "comfort_nn_frac": 0.2, "activity_full_scale": 1.0}


def _sig(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _clip01(x: float) -> float:
    return max(0.0, min(1.0, x))


class SimFlock:
    def __init__(self, zone: int, n_birds: int, rng: random.Random, health_alerts_per_day: float = 2.0,
                 count_error: float = 0.10, produce_thermal: bool = True, vision_cfg: dict | None = None,
                 overrides: list | None = None, start: float = 0.0):
        self.zone, self.n, self.rng = zone, n_birds, rng
        self.alert_rate_s = health_alerts_per_day / 86400.0
        self.count_error = count_error
        self.produce_thermal = produce_thermal
        self.c = vision_cfg or DEFAULT_VISION
        self.overrides, self.start = overrides or [], start
        self.place_rng = random.Random(1000 + zone)     # own stream: the layout leaves the other draws unchanged
        self._track = 1000

    def _layout(self, count: int, huddling: float, at_walls: float) -> list[dict]:
        w, h = self.c.get("frame_wh", DEFAULT_VISION["frame_wh"])
        x0, y0, x1, y1 = (a * b for a, b in zip(self.c["pen_roi_frac"], (w, h, w, h)))
        inset = self.c["wall_margin_frac"] * w / 2
        n_wall = min(count, round(at_walls * count))
        points = []
        for i in range(n_wall):                                       # spread along the pen's edge
            s = 2.0 * ((x1 - x0 - 2 * inset) + (y1 - y0 - 2 * inset)) * i / max(1, n_wall)
            width, height = x1 - x0 - 2 * inset, y1 - y0 - 2 * inset
            if s < width:
                points.append((x0 + inset + s, y0 + inset))
            elif s < width + height:
                points.append((x1 - inset, y0 + inset + s - width))
            elif s < 2 * width + height:
                points.append((x1 - inset - (s - width - height), y1 - inset))
            else:
                points.append((x0 + inset, y1 - inset - (s - 2 * width - height)))
        spacing = (1.0 - huddling) * self.c["comfort_nn_frac"] * math.hypot(w, h)
        centre = count - n_wall
        for i in range(centre):                                       # a small grid in the middle
            row, col = divmod(i, 3)
            points.append(((x0 + x1) / 2 + (col - 1) * spacing, (y0 + y1) / 2 + (row - 0.5) * spacing))
        j = self.place_rng.uniform
        return [{"box": [round(x + j(-2, 2) - 20, 1), round(y + j(-2, 2) - 20, 1), 40, 40], "track_id": i + 1, "confidence": 0.9}
                for i, (x, y) in enumerate(points)]

    def observe(self, now: float, comfort_error_c: float, dt_s: float) -> dict:
        e, g = comfort_error_c, self.rng.gauss
        count = max(0, int(round(self.n * (1 + g(0, self.count_error)))))
        msg = {
            "contract": "v1", "ts": iso(now), "zone": self.zone, "model": "sim-flock", "bird_count": count,
            "image_quality": {"ok": True, "reason": None},
            "activity": None, "frame_wh": None, "detections": None, "panting_fraction": None,
            "health_alerts": [],
        }
        if self.produce_thermal:
            huddling = _clip01(_sig((-e - 1.5) / 0.5) + g(0, 0.05))
            at_walls = _clip01(0.25 + 0.6 * _sig((e - 1.5) / 0.6) + g(0, 0.05))
            panting = _clip01(_sig((e - 3.0) / 0.7) + g(0, 0.05))
            activity = _clip01(0.6 - 0.3 * _sig((abs(e) - 2.0) / 0.7) + g(0, 0.05))
            run_h = (now - self.start) / 3600.0
            for o in self.overrides:
                if o["from_h"] <= run_h < o["to_h"]:
                    huddling, at_walls = o.get("huddling", huddling), o.get("at_walls", at_walls)
                    panting = o.get("panting", panting)
            msg.update(activity=round(activity * self.c["activity_full_scale"], 3), panting_fraction=round(panting, 3),
                       frame_wh=self.c.get("frame_wh", DEFAULT_VISION["frame_wh"]),
                       detections=self._layout(count, huddling, at_walls))
        if self.rng.random() < self.alert_rate_s * dt_s:
            self._track += 1
            msg["health_alerts"].append({
                "bird_box": [round(self.rng.uniform(0, 1800)), round(self.rng.uniform(0, 1000)), 40, 40],
                "track_id": self._track, "type": self.rng.choice(["inactive", "isolated"]),
                "confidence": round(self.rng.uniform(0.6, 0.95), 2),
                "clip_url": f"sim://clips/zone{self.zone}/track{self._track}.mp4",
            })
        return msg
