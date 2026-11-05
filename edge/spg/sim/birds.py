"""Synthetic vision output: what the camera model would publish for a flock in a given climate.

Used to test the vision contract, the app and (later) the behaviour-feedback agent (L3)
without birds. The response curves are illustrative, not measured.
"""
from __future__ import annotations

import math
import random

from ..timeutil import iso


def _sig(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _clip01(x: float) -> float:
    return max(0.0, min(1.0, x))


class SimFlock:
    def __init__(self, zone: int, n_birds: int, rng: random.Random, health_alerts_per_day: float = 2.0,
                 count_error: float = 0.10, produce_thermal: bool = True):
        self.zone, self.n, self.rng = zone, n_birds, rng
        self.alert_rate_s = health_alerts_per_day / 86400.0
        self.count_error = count_error
        self.produce_thermal = produce_thermal
        self._track = 1000

    def observe(self, now: float, comfort_error_c: float, dt_s: float) -> dict:
        e, g = comfort_error_c, self.rng.gauss
        msg = {
            "ts": iso(now), "zone": self.zone, "model": "sim-flock",
            "bird_count": max(0, int(round(self.n * (1 + g(0, self.count_error))))),
            "health_alerts": [],
            "thermal_behaviour": None,
        }
        if self.produce_thermal:
            msg["thermal_behaviour"] = {
                "huddling_index": round(_clip01(_sig((-e - 1.5) / 0.5) + g(0, 0.05)), 3),
                "at_walls_ratio": round(_clip01(0.25 + 0.6 * _sig((e - 1.5) / 0.6) + g(0, 0.05)), 3),
                "panting_score": round(_clip01(_sig((e - 3.0) / 0.7) + g(0, 0.05)), 3),
                "activity_index": round(_clip01(0.6 - 0.3 * _sig((abs(e) - 2.0) / 0.7) + g(0, 0.05)), 3),
            }
        if self.rng.random() < self.alert_rate_s * dt_s:
            self._track += 1
            msg["health_alerts"].append({
                "bird_box": [round(self.rng.uniform(0, 1800)), round(self.rng.uniform(0, 1000)), 40, 40],
                "track_id": self._track, "type": self.rng.choice(["inactive", "isolated"]),
                "confidence": round(self.rng.uniform(0.6, 0.95), 2),
                "clip_url": f"sim://clips/zone{self.zone}/track{self._track}.mp4",
            })
        return msg
