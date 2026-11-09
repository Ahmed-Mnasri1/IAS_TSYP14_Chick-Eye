"""L1 agent: rule-based band control with hysteresis, dwell time and step limits.

Input: the controller telemetry (fused T/RH, mode, age). Output: one decision record
(always) and one fan command (when sensors are valid). The safety controller on the ESP32
clamps every command, so this module never needs to be trusted for safety.
"""
from __future__ import annotations

from ..climate import StressIndex
from ..config import AgeCurve, AgeTarget, ConfigError
from ..timeutil import iso


class RuleAgent:
    LEVEL = "L1-rules"

    def __init__(self, zone: int, agent_cfg: dict, curve: AgeCurve, stress: StressIndex, ttl_s: float):
        st = agent_cfg["staging"]
        self.stage_pct: list = st["stage_pct"]
        self.up_raw: list[float] = st["up_thresholds"]
        self.unit = st["threshold_unit"]
        if self.unit not in ("band_fraction", "celsius"):
            raise ConfigError("agent.staging.threshold_unit must be band_fraction or celsius")
        if len(self.stage_pct) != len(self.up_raw) + 1:
            raise ConfigError("agent.staging: need len(stage_pct) == len(up_thresholds) + 1")
        if self.up_raw != sorted(self.up_raw):
            raise ConfigError("agent.staging.up_thresholds must be increasing")
        self.hyst = float(st["hysteresis_c"])
        self.dwell = float(st["min_dwell_s"])
        self.max_step = int(st["max_step"])
        self.hum = agent_cfg["humidity"]
        self.zone, self.curve, self.stress, self.ttl_s = zone, curve, stress, ttl_s
        self.n_stages = len(self.up_raw)
        self.up: list[float] = list(self.up_raw)   # in degC for the current age, set each step
        self.stage = 0
        self.last_change: float | None = None
        self.humid = False
        self.seq = 0

    def stage_to_pct(self, stage: int, tgt: AgeTarget) -> float:
        p = self.stage_pct[stage]
        return float(tgt.min_vent_pct if p is None else max(p, tgt.min_vent_pct))

    def _stage_for(self, error: float, stage: int) -> int:
        d = stage
        while d < self.n_stages and error > self.up[d]:
            d += 1
        if d == stage:
            while d > 0 and error < self.up[d - 1] - self.hyst:
                d -= 1
        return d

    def _control_error(self, e: float, idx: float, t: float, tel: dict, tgt: AgeTarget, now: float,
                       reasons: list[str], why: list[str]) -> float:
        """The error the stages act on. L2 replaces it by the expected one."""
        return e

    def step(self, tel: dict, now: float) -> tuple[dict, dict | None]:
        tgt = self.curve.at(tel["age_days"])
        t, rh = tel["t_air_c"], tel["rh_pct"]
        reasons: list[str] = []
        head = (f"Age {tel['age_days']:.1f} d: target {tgt.target_c:.1f} C "
                f"(band {tgt.t_low:.1f}-{tgt.t_high:.1f}), RH band {tgt.rh_min:.0f}-{tgt.rh_max:.0f} %.")

        if t is None or rh is None:
            reasons.append("NO_VALID_SENSOR")
            return self._decision(now, tel, tgt, None, None, self.stage, self.stage, None, False, reasons,
                                  head + " No valid T/RH probe: no command sent, the controller holds its output."), None

        idx, e = self.stress.error(t, rh, tgt.target_c)
        scale = tgt.band_high_c if self.unit == "band_fraction" else 1.0
        self.up = [x * scale for x in self.up_raw]
        s = self.stage
        why: list[str] = []

        # temperature: hysteresis around per-stage thresholds
        control = self._control_error(e, idx, t, tel, tgt, now, reasons, why)
        d = self._stage_for(control, s)
        if control != e:
            rules_only = self._stage_for(e, s)
            if d > rules_only:
                reasons.append("L2_PREDICTED_RISE")
            elif d < rules_only:
                reasons.append("L2_PREDICTED_FALL")
        if d > s:
            reasons.append("FELT_T_ABOVE_THRESHOLD")
            why.append(f"felt temperature {e:+.1f} C from target is above the stage-{s + 1} threshold {self.up[s]:+.1f}")
        elif d < s:
            reasons.append("FELT_T_BELOW_THRESHOLD")
            why.append(f"felt temperature {e:+.1f} C fell below the stage-{s} release point {self.up[s - 1] - self.hyst:+.1f}")

        # cold if the birds feel cold OR the air itself is below the band (humid cold air can
        # "feel" warm on the index, but more airflow would still chill the birds)
        cold = e < -tgt.band_low_c or t < tgt.t_low
        if cold:
            d = 0
            reasons.append("COLD_MIN_VENT")
            why.append("birds on the cold side (" + ("felt" if e < -tgt.band_low_c else "air") +
                       " temperature below the band): fans held at minimum ventilation (never chill); "
                       "heating stays under the farm thermostat")

        # humidity: extra ventilation only when the birds are not on the cold side
        if self.hum["enabled"]:
            if not self.humid and rh > tgt.rh_max + self.hum["on_margin_pct"]:
                self.humid = True
            elif self.humid and rh < tgt.rh_max - self.hum["off_margin_pct"]:
                self.humid = False
            if self.humid:
                if not cold and e >= self.hum["min_error_c"]:
                    d_h = min(self.n_stages, d + int(self.hum["extra_stages"]))
                    if d_h > d:
                        d = d_h
                        reasons.append("HUMIDITY_EXTRA_VENT")
                        why.append(f"RH {rh:.0f} % above {tgt.rh_max:.0f} %: one extra stage to remove moisture")
                else:
                    reasons.append("HUMID_BUT_COLD")
                    why.append(f"RH {rh:.0f} % is high but the birds are cool: no extra ventilation")

        desired = d
        changed = False
        if desired != s:
            dwell_ok = self.last_change is None or now - self.last_change >= self.dwell
            if cold and desired < s:
                self.stage = desired          # moving towards minimum ventilation is always allowed at once
                changed = True
            elif dwell_ok:
                step = max(-self.max_step, min(self.max_step, desired - s))
                self.stage = s + step
                changed = True
            else:
                reasons.append("DWELL_HOLD")
                why.append(f"stage change wanted but held: last change {now - self.last_change:.0f} s ago "
                           f"(min {self.dwell:.0f} s)")
            if changed:
                self.last_change = now
        else:
            in_band = -tgt.band_low_c <= e <= tgt.band_high_c
            reasons.append("IN_BAND_HOLD" if in_band else "HOLD")
            why.append("felt temperature inside the age band" if in_band else "no stage change needed")

        if tel.get("mode") == "MANUAL":
            reasons.append("MANUAL_ACTIVE")
            why.append("manual mode active: this decision is advisory only")

        pct = self.stage_to_pct(self.stage, tgt)
        move = f"stage {s}->{self.stage}" if changed else f"stay at stage {self.stage}"
        text = (f"{head} Air {t:.1f} C, RH {rh:.0f} % -> felt {idx:.1f} ({self.stress.method}), "
                f"error {e:+.1f} C. {move.capitalize()} ({pct:.0f} %): " + "; ".join(why) + ".")
        dec = self._decision(now, tel, tgt, idx, e, self.stage, desired, pct, changed, reasons, text)
        self.seq += 1
        cmd = {"ts": iso(now), "zone": self.zone, "seq": self.seq, "fan_pct": pct, "stage": self.stage,
               "ttl_s": self.ttl_s, "decision_id": dec["id"]}
        return dec, cmd

    def _decision(self, now, tel, tgt, idx, e, stage, desired, pct, changed, reasons, text) -> dict:
        return {
            "id": f"d{self.zone}-{int(now)}-{self.seq}",
            "ts": iso(now), "zone": self.zone, "level": self.LEVEL,
            "age_days": tel["age_days"], "target_c": round(tgt.target_c, 2),
            "band_c": [round(tgt.t_low, 2), round(tgt.t_high, 2)],
            "rh_band_pct": [round(tgt.rh_min, 1), round(tgt.rh_max, 1)],
            "inputs": {"t_air_c": tel["t_air_c"], "rh_pct": tel["rh_pct"], "controller_mode": tel["mode"],
                       "sensor_status": tel["sensor_status"], "fan_pct": tel["fan_pct"], "behaviour": None},
            "index": None if idx is None else round(idx, 2), "index_method": self.stress.method,
            "error_c": None if e is None else round(e, 2),
            "stage": stage, "desired_stage": desired, "fan_pct": pct, "changed": changed,
            "reasons": reasons, "explanation": text,
        }
