"""Climate condition monitor: turns telemetry into heat/cold/humidity condition transitions.

Separate from the control decision so that conditions are reported the same way whatever
the agent level, and with ISA-18.2 style on/off delays (no chattering alarms).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..climate import StressIndex
from ..config import AgeCurve


class Debounce:
    def __init__(self, on_delay_s: float, off_delay_s: float):
        self.on_delay, self.off_delay = on_delay_s, off_delay_s
        self.active = False
        self.raw_since: float | None = None
        self.clear_since: float | None = None
        self.onset: float | None = None

    def update(self, raw: bool, now: float) -> str | None:
        if not self.active:
            if raw:
                self.raw_since = now if self.raw_since is None else self.raw_since
                if now - self.raw_since >= self.on_delay:
                    self.active, self.onset, self.clear_since = True, self.raw_since, None
                    return "activated"
            else:
                self.raw_since = None
        else:
            if not raw:
                self.clear_since = now if self.clear_since is None else self.clear_since
                if now - self.clear_since >= self.off_delay:
                    self.active, self.raw_since = False, None
                    return "cleared"
            else:
                self.clear_since = None
        return None


@dataclass
class ConditionChange:
    type: str
    active: bool
    ts: float
    onset: float | None
    observed: dict
    cause: str
    text: str


class ClimateMonitor:
    def __init__(self, agent_cfg: dict, curve: AgeCurve, stress: StressIndex):
        c = agent_cfg["conditions"]
        self.c, self.curve, self.stress = c, curve, stress
        self.deb = {name: Debounce(c[name]["on_delay_s"], c[name]["off_delay_s"])
                    for name in ("heat_stress", "cold_stress", "high_humidity", "low_humidity")}

    def update(self, tel: dict, now: float) -> list[ConditionChange]:
        t, rh = tel["t_air_c"], tel["rh_pct"]
        if t is None or rh is None:
            return []   # sensor failure is the controller's alarm, not a climate condition
        tgt = self.curve.at(tel["age_days"])
        idx, e = self.stress.error(t, rh, tgt.target_c)
        raw = {
            "heat_stress": e > tgt.band_high_c + self.c["heat_stress"]["margin_beyond_band_c"],
            "cold_stress": e < -(tgt.band_low_c + self.c["cold_stress"]["margin_beyond_band_c"]),
            "high_humidity": rh > tgt.rh_max + self.c["high_humidity"]["margin_pct"],
            "low_humidity": rh < tgt.rh_min - self.c["low_humidity"]["margin_pct"],
        }
        observed = {"t_air_c": t, "rh_pct": rh, "index": round(idx, 2), "error_c": round(e, 2),
                    "target_c": round(tgt.target_c, 2), "age_days": tel["age_days"],
                    "fan_pct": tel["fan_pct"], "mode": tel["mode"]}
        out = []
        for name, d in self.deb.items():
            tr = d.update(raw[name], now)
            if tr is None:
                continue
            cause, text = self._diagnose(name, t, rh, e, tgt)
            out.append(ConditionChange(name, tr == "activated", now, d.onset, observed, cause, text))
        return out

    @staticmethod
    def _diagnose(name, t, rh, e, tgt) -> tuple[str, str]:
        if name == "heat_stress":
            if t > tgt.t_high:
                return "hot_air", (f"Air {t:.1f} C is above the age band ({tgt.t_high:.1f} C max); "
                                   f"felt temperature {e:+.1f} C from target. Agent raises ventilation.")
            return "humid_air", (f"Air {t:.1f} C is inside the band but RH {rh:.0f} % makes it feel "
                                 f"{e:+.1f} C from target. Agent raises ventilation.")
        if name == "cold_stress":
            return "cold_air", (f"Air {t:.1f} C, felt {e:+.1f} C from target {tgt.target_c:.1f} C. "
                                f"Fans held at minimum ventilation. Heating is under the farm thermostat: "
                                f"check heater / gas / brooder.")
        if name == "low_humidity":
            return "dry_air", (f"RH {rh:.0f} % below {tgt.rh_min:.0f} % (heated dry air). Chicks feel colder "
                               f"and dehydrate faster; fans cannot fix this. Consider a slightly higher "
                               f"heater setpoint or humidifying, per the breed guide.")
        return "humid_air", (f"RH {rh:.0f} % above {tgt.rh_max:.0f} %. Wet litter risk; "
                             f"agent adds ventilation when the birds are not cold.")
