"""Time to danger: the house twin asked "what if it failed now?".

At each decision the edge replays the zone's house model (spg/sim/house.py, the simulator's lumped
thermal + moisture model) forward from the measured T and RH, for each failure we cannot see coming:

    fan_fails     the fan stops (broken motor, belt, relay)
    heater_fails  the farm's own heater stops (outside our system: no alarm of ours would say so)
    power_cut     the mains goes: no fan, and no heater when it needs mains

and "as_is" (nothing fails, the fan holds its speed: a problem coming with no failure at all, such as
a warm afternoon outrunning the ventilation), and returns, per case, the minutes until the birds' felt temperature reaches the safety layer's
emergency margins (heat: error >= heat_margin_c, cold: error <= -cold_margin_c), or None when it
stays safe over the horizon. The farmer then knows how long he has before birds suffer, before the
failure, and the alert of a real failure says it at once.

What it is NOT: a calibrated prediction. The house parameters come from config/farm.yaml and are
not fitted to the Zaghouan farm yet (SIM label until the pilot). experiments/e7_time_to_danger.py
measures how far off it is when the house parameters and the outside air are wrong.

The outside air: the telemetry's t_out_c when a probe exists, else the day's forecast (weather
service, min/max on a daily cosine, peak 15 h), else agent.outlook.assumed_t_out_c. Its humidity
matters most (with the fan stopped, the birds' moisture drives the felt temperature): it is worked
out from the inside reading, the inside air being the outside air plus the birds' water at the
current airflow (E7: assuming 60 % missed most fan-failure dangers).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from ..climate import StressIndex, abs_humidity, rh_from_abs
from ..config import AgeCurve
from ..sim.house import RHO_AIR, House, HouseParams, interp

SCENARIOS = {
    "as_is": {"fan_failed": False, "heater_failed": False, "mains_ok": True},   # nothing fails, the fan holds
    "fan_fails": {"fan_failed": True, "heater_failed": False, "mains_ok": True},
    "heater_fails": {"fan_failed": False, "heater_failed": True, "mains_ok": True},
    "power_cut": {"fan_failed": False, "heater_failed": False, "mains_ok": False},
}
WORDS = {"as_is": "if nothing changes", "fan_fails": "if the fan fails", "heater_fails": "if the heater fails", "power_cut": "if the power is cut"}
ALARM_SCENARIO = {"fan_stopped": "fan_fails", "power_loss": "power_cut"}   # a real failure -> its case


def outside_from_forecast(t_min: float, t_max: float, hour_of_day: float, peak_hour: float = 15.0) -> float:
    """The air outside at this hour, from the day's min and max (same daily cosine as the simulator)."""
    mean, amp = (t_min + t_max) / 2.0, (t_max - t_min) / 2.0
    return mean + amp * math.cos(2 * math.pi * (hour_of_day - peak_hour) / 24.0)


@dataclass
class Case:
    scenario: str
    minutes: float | None          # until danger; None = safe over the horizon
    kind: str | None               # "heat" | "cold" | None
    felt_error_c: float            # felt error at the danger point, or at the horizon

    def as_dict(self) -> dict:
        return {"scenario": self.scenario, "minutes": None if self.minutes is None else round(self.minutes, 1),
                "kind": self.kind, "felt_error_c": round(self.felt_error_c, 2)}


class DangerTwin:
    def __init__(self, cfg: dict, house: HouseParams, curve: AgeCurve, stress: StressIndex, n_birds: int):
        self.c, self.house, self.curve, self.stress, self.n_birds = cfg, house, curve, stress, int(n_birds)
        self.horizon_s = float(cfg["horizon_min"]) * 60.0
        self.step_s = float(cfg["step_s"])
        self.heat_margin, self.cold_margin = float(cfg["heat_margin_c"]), float(cfg["cold_margin_c"])

    @classmethod
    def from_config(cls, cfg, zone: int, stress: StressIndex) -> "DangerTwin":
        z = cfg.zone(zone)
        house = HouseParams(**(z.get("house") or {}))
        return cls(cfg.agent["outlook"], house, cfg.age_curve, stress, z["bird_count"])

    def run(self, scenario: str, *, t_air: float, rh: float, fan_pct: float, age_days: float,
            t_out: float, rh_out: float, house: HouseParams | None = None) -> Case:
        f = SCENARIOS[scenario]
        tgt = self.curve.at(age_days)
        h = House(house or self.house, t_air, rh)
        h.fan_speed = fan_pct / 100.0
        err = self._err(h, tgt.target_c)
        t = 0.0
        while True:
            kind = "heat" if err >= self.heat_margin else "cold" if err <= -self.cold_margin else None
            if kind:
                return Case(scenario, t / 60.0, kind, err)
            if t >= self.horizon_s:
                return Case(scenario, None, None, err)
            h.step(self.step_s, fan_cmd_pct=fan_pct, t_out=t_out, rh_out=rh_out, age_days=age_days,
                   n_birds=self.n_birds, target_c=tgt.target_c, **f)
            t += self.step_s
            err = self._err(h, tgt.target_c)

    def rh_outside(self, t_air: float, rh: float, fan_pct: float, age_days: float, t_out: float) -> float:
        """The outside air's RH from the inside one: w_in = w_out + birds' water / airflow (steady state)."""
        p = self.house
        q = p.fan_max_flow_m3s * fan_pct / 100.0 + p.infiltration_m3s
        moist = self.n_birds * interp(p.bird_moisture_g_day, age_days) / 1000.0 / 86400.0
        w_out = max(0.0005, abs_humidity(t_air, rh) - moist / (RHO_AIR * q))
        return max(5.0, min(100.0, rh_from_abs(t_out, w_out)))

    def _err(self, h: House, target_c: float) -> float:
        return self.stress.error(h.t, h.rh, target_c)[1]

    def outlook(self, tel: dict, *, t_out: float | None, rh_out: float | None = None, source: str = "") -> dict | None:
        """All cases for the latest telemetry, the most urgent first. None without usable readings."""
        if tel.get("t_air_c") is None or tel.get("rh_pct") is None or tel.get("age_days") is None:
            return None
        if t_out is None:
            t_out, source = self.c.get("assumed_t_out_c"), "assumed"
        if t_out is None:
            return None
        fan = float(tel.get("fan_pct") or 0.0)
        if rh_out is None:
            rh_out = self.rh_outside(float(tel["t_air_c"]), float(tel["rh_pct"]), fan, float(tel["age_days"]),
                                     float(t_out))
        cases = [self.run(s, t_air=float(tel["t_air_c"]), rh=float(tel["rh_pct"]), fan_pct=fan,
                          age_days=float(tel["age_days"]), t_out=float(t_out), rh_out=rh_out)
                 for s in self.c["scenarios"]]
        cases.sort(key=lambda c: math.inf if c.minutes is None else c.minutes)
        first = cases[0]
        return {"horizon_min": self.horizon_s / 60.0, "t_out_c": round(float(t_out), 1), "t_out_source": source,
                "rh_out_pct": round(float(rh_out), 1),
                "model": "house-sim-uncalibrated", "cases": [c.as_dict() for c in cases],
                "text": self.text(first)}

    def text(self, c: Case) -> str:
        if c.minutes is None:
            return f"Safe for {self.horizon_s / 60:.0f} min even {WORDS[c.scenario]}."
        if c.minutes == 0:
            return f"Birds already in {c.kind} danger."
        when = "under 1 min" if c.minutes < 1 else f"{c.minutes:.0f} min"
        now = "" if c.scenario == "as_is" else " now"
        return f"{WORDS[c.scenario].capitalize()}{now}: {c.kind} stress in {when}."


def perturbed(p: HouseParams, factors: dict) -> HouseParams:
    """A house with some parameters scaled (validation: what if the configured house is wrong?)."""
    return replace(p, **{k: getattr(p, k) * v for k, v in factors.items()})
