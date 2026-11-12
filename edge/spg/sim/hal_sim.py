"""Simulated implementations of the controller HAL (spg/controller/hal.py)."""
from __future__ import annotations

import random

from ..controller.hal import THReading
from .house import House


class SimTHSensor:
    """T/RH probe reading the simulated house, with noise, bias and injectable faults."""

    def __init__(self, sensor_id: str, house: House, rng: random.Random,
                 noise_t: float = 0.08, noise_rh: float = 0.8, bias_t: float = 0.0):
        self.id = sensor_id
        self.house, self.rng = house, rng
        self.noise_t, self.noise_rh, self.bias_t = noise_t, noise_rh, bias_t
        self.fault: str | None = None      # None | dropout | stuck | spike | drift
        self.drift_c = 0.0
        self._frozen: THReading | None = None
        self._last: THReading | None = None

    def read(self) -> THReading | None:
        if self.fault == "dropout":
            return None
        if self.fault == "stuck":
            self._frozen = self._frozen or self._last
            return self._frozen
        self._frozen = None
        t = self.house.t + self.bias_t + self.drift_c + self.rng.gauss(0, self.noise_t)
        rh = self.house.rh + self.rng.gauss(0, self.noise_rh)
        if self.fault == "spike":
            t += 25.0
        r = THReading(round(t, 2), round(max(0.0, min(100.0, rh)), 1))
        self._last = r
        return r


class SimTempProbe:
    """Temperature-only probe (DS18B20-like) reading a value from the simulation."""

    def __init__(self, probe_id: str, source, rng: random.Random, noise: float = 0.05, bias: float = 0.0):
        self.id, self.source, self.rng, self.noise, self.bias = probe_id, source, rng, noise, bias
        self.fault: str | None = None     # None | dropout | power_on_reset

    def read_c(self) -> float | None:
        if self.fault == "dropout":
            return None
        if self.fault == "power_on_reset":
            return 85.0
        return round(self.source() + self.bias + self.rng.gauss(0, self.noise), 2)


class SimFan:
    def __init__(self):
        self.cmd_pct = 0.0

    def set_pct(self, pct: float) -> None:
        self.cmd_pct = pct


class SimTachometer:
    def __init__(self, house: House, rpm_per_pct: float, rng: random.Random, power: "SimPower"):
        self.house, self.k, self.rng, self.power = house, rpm_per_pct, rng, power
        self.fault: str | None = None   # None | dead

    def read_rpm(self) -> float | None:
        if self.fault == "dead":
            return None
        if not self.power.ok:
            return 0.0
        return max(0.0, self.k * 100.0 * self.house.fan_speed + self.rng.gauss(0, 15.0))


class SimPower:
    def __init__(self):
        self.ok = True

    def mains_ok(self) -> bool:
        return self.ok


class SimSms:
    def __init__(self):
        self.ok = True
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, text: str) -> bool:
        if self.ok:
            self.sent.append((to, text))
        return self.ok

    def ready(self) -> bool:
        return self.ok
