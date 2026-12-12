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
        noise = self.rng.gauss(0, 15.0)      # drawn even when stopped: the run's random stream is unchanged
        rpm = self.k * 100.0 * self.house.fan_speed
        if rpm < 30.0:                      # under 1 pulse/s (2 per turn) a 1 s window counts none:
            # a stopped or coasting fan reads 0, as on the ESP32
            return 0.0
        return max(0.0, rpm + noise)


class SimPower:
    def __init__(self):
        self.ok = True

    def mains_ok(self) -> bool:
        return self.ok


class SimBattery:
    """The pilot's 3S Li-ion pack seen through the ESP32's divider (docs/hardware/, 2026-11-20).
    Optional: a scenario turns it on with `battery: {start_v, drain_v_per_h, fan_sag_v}`.
    Linear discharge plus the fan's load: illustrative, not a measured discharge curve."""

    def __init__(self, run_h, fan_speed, rng: random.Random, start_v: float = 12.4,
                 drain_v_per_h: float = 0.08, fan_sag_v: float = 0.15, noise_v: float = 0.01):
        self.run_h, self.fan_speed, self.rng = run_h, fan_speed, rng
        self.start_v, self.drain_v_per_h, self.fan_sag_v, self.noise_v = start_v, drain_v_per_h, fan_sag_v, noise_v

    def read_v(self) -> float | None:
        v = self.start_v - self.drain_v_per_h * self.run_h() - self.fan_sag_v * self.fan_speed()
        return round(v + self.rng.gauss(0, self.noise_v), 3)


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
