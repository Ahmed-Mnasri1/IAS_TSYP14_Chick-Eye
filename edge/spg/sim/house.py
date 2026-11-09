"""Lumped thermal + moisture model of one zone. Good enough to exercise the control loop,
not to predict a real house: its parameters are not calibrated against the Zaghouan farm."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..climate import abs_humidity, rh_from_abs

RHO_AIR = 1.2      # kg/m3
CP_AIR = 1005.0    # J/(kg K)


def interp(table: list[list[float]], x: float) -> float:
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return table[-1][1]


@dataclass
class HouseParams:
    volume_m3: float = 90.0
    mass_factor: float = 30.0            # structure + litter thermal mass, multiple of air
    ua_w_per_k: float = 150.0            # envelope losses
    fan_max_flow_m3s: float = 0.6
    infiltration_m3s: float = 0.01
    fan_tau_s: float = 5.0
    # The farm's own heating, outside our system (we control the fan only). "thermostat": a heater
    # on its own thermostat; "none": no heating at all. What the partner farm has is decision D2.
    farm_heater: str = "thermostat"
    heater_w: float = 8000.0
    heater_offset_c: float = 0.5         # farm thermostat setpoint = target - offset
    heater_hyst_c: float = 0.6
    heater_needs_mains: bool = True
    # Direct-fired gas heaters release their combustion water into the house
    # (~1.6 kg water per kg propane, ~127 g per kWh). Set 0 for an indirect/electric heater.
    heater_moisture_g_per_kwh: float = 127.0
    moisture_buffer: float = 4.0         # litter buffers moisture
    bird_heat_w: list = field(default_factory=lambda: [[0, 0.4], [7, 1.2], [21, 3.5], [42, 7.0]])
    bird_moisture_g_day: list = field(default_factory=lambda: [[0, 6], [7, 25], [21, 80], [42, 160]])


@dataclass
class Weather:
    t_mean: float
    t_amp: float
    rh_mean: float
    rh_amp: float
    t_peak_hour: float = 15.0
    offsets: list = field(default_factory=list)   # [{from_h, to_h, dt_c, drh_pct}] relative to run start

    def at(self, hour_of_day: float, run_hour: float) -> tuple[float, float]:
        c = math.cos(2 * math.pi * (hour_of_day - self.t_peak_hour) / 24.0)
        t = self.t_mean + self.t_amp * c
        rh = self.rh_mean - self.rh_amp * c
        for o in self.offsets:
            if o["from_h"] <= run_hour < o["to_h"]:
                t += o.get("dt_c", 0.0)
                rh += o.get("drh_pct", 0.0)
        return t, max(5.0, min(100.0, rh))


class House:
    def __init__(self, p: HouseParams, t0: float, rh0: float):
        if p.farm_heater not in ("thermostat", "none"):
            raise ValueError(f"farm_heater must be 'thermostat' or 'none', not {p.farm_heater!r}")
        self.p = p
        self.t = t0
        self.w = abs_humidity(t0, rh0)
        self.fan_speed = 0.0     # 0..1 actual
        self.heater_on = False
        self.heater_runtime_s = 0.0

    @property
    def rh(self) -> float:
        return rh_from_abs(self.t, self.w)

    def step(self, dt: float, *, fan_cmd_pct: float, mains_ok: bool, fan_failed: bool, heater_failed: bool,
             t_out: float, rh_out: float, age_days: float, n_birds: int, target_c: float) -> None:
        p = self.p
        # fan: first-order spin-up/down; nothing turns without mains or when the fan has failed
        goal = 0.0 if (not mains_ok or fan_failed) else fan_cmd_pct / 100.0
        self.fan_speed += (goal - self.fan_speed) * min(1.0, dt / p.fan_tau_s)
        # farm's own heater thermostat (independent of our system), if the farm has one
        sp = target_c - p.heater_offset_c
        if p.farm_heater == "none":
            self.heater_on = False
        elif self.t < sp - p.heater_hyst_c / 2:
            self.heater_on = True
        elif self.t > sp + p.heater_hyst_c / 2:
            self.heater_on = False
        heating = self.heater_on and not heater_failed and (mains_ok or not p.heater_needs_mains)
        if heating:
            self.heater_runtime_s += dt
        q = p.fan_max_flow_m3s * self.fan_speed + p.infiltration_m3s
        heat = (n_birds * interp(p.bird_heat_w, age_days)
                + (p.heater_w if heating else 0.0)
                + p.ua_w_per_k * (t_out - self.t)
                + RHO_AIR * CP_AIR * q * (t_out - self.t))
        self.t += heat * dt / (RHO_AIR * CP_AIR * p.volume_m3 * p.mass_factor)
        w_out = abs_humidity(t_out, rh_out)
        moist = n_birds * interp(p.bird_moisture_g_day, age_days) / 1000.0 / 86400.0
        if heating:
            moist += p.heater_w / 1000.0 * p.heater_moisture_g_per_kwh / 1000.0 / 3600.0
        self.w += (moist + RHO_AIR * q * (w_out - self.w)) * dt / (RHO_AIR * p.volume_m3 * p.moisture_buffer)
        # condensation cap
        self.w = min(self.w, abs_humidity(self.t, 100.0))
