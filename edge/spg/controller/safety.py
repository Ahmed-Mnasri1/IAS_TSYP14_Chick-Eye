"""Safety controller: the part that runs on the ESP32 and always wins.

Reference implementation in Python; firmware/ ports it 1:1. It needs no edge box,
no agent and no internet. Each tick it:

  1. validates the T/RH probes and fuses the valid ones,
  2. picks a requested fan % from the active mode
       MANUAL   -> the farmer's value (until an explicit return to AUTO)
       AUTO     -> the agent's last command, if still fresh (TTL)
       FALLBACK -> a plain thermostat on air T with the age curve
     (no valid probe -> hold the last output, never below minimum ventilation),
  3. applies the hard limits (age clamp, cold lockout, heat emergency, slew),
  4. drives the fan and checks it with the tachometer, the mains monitor (if fitted) and the
     battery voltage (if fitted),
  5. raises alarms and, for critical ones, sends SMS (phone gateway, or a GSM modem later).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

from ..config import AgeCurve, AgeTarget
from ..timeutil import iso
from .hal import ControllerHal, THReading


class Mode(str, Enum):
    AUTO = "AUTO"
    MANUAL = "MANUAL"
    FALLBACK = "FALLBACK"


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


class SensorValidator:
    """Plausibility checks for one T/RH probe."""

    def __init__(self, sensor_id: str, cfg: dict):
        self.id = sensor_id
        self.t_lo, self.t_hi = cfg["t_range_c"]
        self.rh_lo, self.rh_hi = cfg["rh_range_pct"]
        self.stale_s = cfg["stale_after_s"]
        self.stuck_s = cfg["stuck_after_s"]
        self.max_rate = cfg["max_rate_c_per_min"]
        self.t: float | None = None
        self.rh: float | None = None
        self.last_ok_ts: float | None = None
        self.last_raw: THReading | None = None
        self.last_raw_ts: float | None = None
        self.unchanged_since: float | None = None
        self.last_fault: str | None = None

    def update(self, reading: THReading | None, now: float) -> None:
        if reading is None:
            self.last_fault = "no_reading"
            return
        fault = None
        if not (self.t_lo <= reading.t_c <= self.t_hi and self.rh_lo <= reading.rh_pct <= self.rh_hi):
            fault = "out_of_range"
        elif self.last_ok_ts is not None and now > self.last_ok_ts:
            # compare with the last *accepted* value: a sustained wrong step stays rejected
            # (and the probe goes stale), while a probe back from a dropout is judged over the gap
            rate = abs(reading.t_c - self.t) / ((now - self.last_ok_ts) / 60.0)
            if rate > self.max_rate:
                fault = "implausible_jump"
        if self.last_raw is None or reading != self.last_raw:
            self.unchanged_since = now
        elif fault is None and now - (self.unchanged_since or now) >= self.stuck_s:
            fault = "stuck"
        self.last_raw, self.last_raw_ts = reading, now
        self.last_fault = fault
        if fault is None:
            self.t, self.rh, self.last_ok_ts = reading.t_c, reading.rh_pct, now

    def valid(self, now: float) -> bool:
        if self.last_ok_ts is None or now - self.last_ok_ts > self.stale_s:
            return False
        return self.last_fault != "stuck"

    def fault(self, now: float) -> str | None:
        """Current problem with this probe, also reported while a held value is still valid."""
        if self.valid(now):
            return self.last_fault
        return self.last_fault or "stale"


SMS_RETRY_S = 60.0   # a failed SMS attempt is tried again after this (mirrors kSmsRetryS)

@dataclass
class _Alarm:
    active: bool = False
    since: float | None = None
    acked: bool = False
    last_sms: float | None = None
    last_sms_ok: bool = True      # False: no recipient got it, try again after SMS_RETRY_S
    detail: str = ""


@dataclass
class _AgentCmd:
    fan_pct: float
    stage: int
    seq: int
    ttl_s: float
    received_at: float
    decision_id: str


@dataclass
class ControllerOutputs:
    telemetry: dict
    alarms: list[dict] = field(default_factory=list)   # alarm transitions this tick
    sms: list[dict] = field(default_factory=list)      # SMS sent this tick


class SafetyController:
    def __init__(self, zone: int, safety_cfg: dict, timing: dict, curve: AgeCurve,
                 hal: ControllerHal, age_provider: Callable[[float], float]):
        self.zone = zone
        self.cfg = safety_cfg
        self.curve = curve
        self.hal = hal
        self.age_of = age_provider
        self.agent_ttl = float(timing["agent_command_ttl_s"])
        self.validators = [SensorValidator(s.id, safety_cfg["sensors"]) for s in hal.sensors]

        self.mode = Mode.FALLBACK            # until the agent proves it is alive
        self.boot_ts: float | None = None
        self.manual_pct: float | None = None
        self.manual_user: str | None = None
        self.agent_cmd: _AgentCmd | None = None
        self.good_cmds = 0
        self.fb_stage = 0
        self.applied_pct: float | None = None
        self.last_tick: float | None = None
        self.last_edge_ts: float | None = None
        self.mains_off_at: float | None = None
        self.sms_down_since: float | None = None
        self.cloud_ok = True
        self.bird_down = False
        self.cloud_down_since: float | None = None
        self.degraded_since: float | None = None
        self.mains_bad_since: float | None = None
        self.fan_low_since: float | None = None
        self.fan_on_since: float | None = None
        self.batt_low_since: dict[str, float] = {}
        self.alarms: dict[str, _Alarm] = {}
        self._out_alarms: list[dict] = []
        self.last_fused: tuple[float | None, float | None] = (None, None)

    # ------------------------------------------------------------------ inputs from the edge
    def on_agent_command(self, cmd: dict, now: float) -> None:
        self.last_edge_ts = now
        if cmd.get("zone") != self.zone:
            return
        if self.agent_cmd is not None and cmd["seq"] <= self.agent_cmd.seq:
            return   # stale or replayed command
        self.agent_cmd = _AgentCmd(float(cmd["fan_pct"]), int(cmd["stage"]), int(cmd["seq"]),
                                   float(cmd["ttl_s"]), now, cmd["decision_id"])
        if self.mode == Mode.FALLBACK:
            self.good_cmds += 1

    def on_manual_command(self, cmd: dict, now: float) -> None:
        self.last_edge_ts = now
        if cmd.get("zone") != self.zone:
            return
        if cmd["mode"] == "MANUAL":
            self.mode = Mode.MANUAL
            self.manual_pct = float(cmd["fan_pct"])
            self.manual_user = cmd["user"]
            self._set_alarm("manual_override", True, now, f"manual {self.manual_pct:.0f} % by {cmd['user']}")
        elif cmd["mode"] == "AUTO" and self.mode == Mode.MANUAL:
            self.manual_pct = None
            self.mode = Mode.AUTO if self._agent_fresh(now) else Mode.FALLBACK
            self.good_cmds = 0
            self._set_alarm("manual_override", False, now, f"back to automatic by {cmd['user']}")

    def on_edge_heartbeat(self, now: float, cloud_ok: bool = True, bird_down: bool = False) -> None:
        """The edge box reports itself alive, whether it can reach the cloud (and so the app), and whether
        the camera saw a chick down that the farmer has not acknowledged yet."""
        self.last_edge_ts = now
        self.bird_down = bird_down
        self.cloud_ok = cloud_ok
        if cloud_ok:
            self.cloud_down_since = None
        elif self.cloud_down_since is None:
            self.cloud_down_since = now

    def on_alarm_ack(self, alarm_type: str, now: float) -> None:
        a = self.alarms.get(alarm_type)
        if a and a.active:
            a.acked = True

    # ------------------------------------------------------------------ main loop
    def tick(self, now: float) -> ControllerOutputs:
        if self.boot_ts is None:
            self.boot_ts = now
        dt = None if self.last_tick is None else now - self.last_tick
        self.last_tick = now
        tgt = self.curve.at(self.age_of(now))
        sc = self.cfg["sensors"]

        # 1. sensors
        for v, s in zip(self.validators, self.hal.sensors):
            v.update(s.read(), now)
        valid = [v for v in self.validators if v.valid(now)]
        t_air = rh = None
        if not valid:
            sensor_status = "failed"
        else:
            t_air = sum(v.t for v in valid) / len(valid)
            rh = sum(v.rh for v in valid) / len(valid)
            spread = max(v.t for v in valid) - min(v.t for v in valid)
            degraded = (len(valid) < len(self.validators) or spread > sc["max_disagreement_c"]
                        or any(v.last_fault in ("out_of_range", "implausible_jump") for v in valid))
            sensor_status = "degraded" if degraded else "ok"
        detail = self._sensor_detail(now)
        if valid and sensor_status == "degraded" and len(valid) > 1:
            detail += f" (probes {spread:.1f} C apart)"
        self._set_alarm("sensor_failure", sensor_status == "failed", now, detail)
        # degraded = still regulating on the remaining probe(s): alarm only if it persists (no chattering)
        if sensor_status == "degraded":
            self.degraded_since = self.degraded_since if self.degraded_since is not None else now
        else:
            self.degraded_since = None
        self._set_alarm("sensor_degraded", self.degraded_since is not None
                        and now - self.degraded_since >= sc["degraded_alarm_delay_s"], now, detail)

        # 2. mode -> requested %
        overrides: list[str] = []
        if self.mode != Mode.MANUAL:
            fresh = self._agent_fresh(now)
            if self.mode == Mode.AUTO and not fresh:
                self.mode, self.good_cmds = Mode.FALLBACK, 0
            elif self.mode == Mode.FALLBACK and fresh and self.good_cmds >= self.cfg["fallback"]["return_after_good_cmds"]:
                self.mode = Mode.AUTO
        # consequential alarm suppressed: with no valid probe the agent is silent because of the sensors
        in_fallback_alarm = (self.mode == Mode.FALLBACK and now - self.boot_ts > self.agent_ttl
                             and not self.alarms.get("sensor_failure", _Alarm()).active)
        self._set_alarm("fallback_mode", in_fallback_alarm, now, "agent silent: plain thermostat in charge")

        if self.mode == Mode.MANUAL:
            requested = self.manual_pct
        elif sensor_status == "failed":
            requested = max(tgt.min_vent_pct, self.applied_pct if self.applied_pct is not None else tgt.min_vent_pct)
            overrides.append("NO_SENSOR_HOLD")
        elif self.mode == Mode.AUTO:
            requested = self.agent_cmd.fan_pct
        else:
            requested = self._thermostat(t_air, tgt)
        requested = float(requested)

        # 3. hard limits
        lim = self.cfg["limits"]
        pct = requested
        if pct < tgt.min_vent_pct:
            pct = tgt.min_vent_pct
            overrides.append("CLAMP_MIN_VENT")
        if pct > tgt.max_fan_pct:
            pct = tgt.max_fan_pct
            overrides.append("CLAMP_MAX_FAN")
        heat_emergency = False
        if t_air is not None:
            cold_lock = t_air < tgt.target_c - lim["cold_lockout_margin_c"]
            if cold_lock and (self.mode != Mode.MANUAL or lim["cold_lockout_applies_to_manual"]):
                if pct > tgt.min_vent_pct:
                    pct = tgt.min_vent_pct
                    overrides.append("COLD_LOCKOUT")
            heat_emergency = self._hysteretic(
                "heat_emergency",
                t_air > tgt.target_c + lim["heat_emergency_margin_c"] or t_air > lim["absolute_max_air_c"],
                t_air < min(tgt.target_c + lim["heat_emergency_margin_c"], lim["absolute_max_air_c"]) - 1.0)
            self._set_alarm("heat_emergency", heat_emergency, now, f"air {t_air:.1f} C, target {tgt.target_c:.1f} C")
            cold_emergency = self._hysteretic(
                "cold_emergency",
                t_air < tgt.target_c - lim["cold_emergency_margin_c"],
                t_air > tgt.target_c - lim["cold_emergency_margin_c"] + 1.0)
            self._set_alarm("cold_emergency", cold_emergency, now,
                            f"air {t_air:.1f} C, target {tgt.target_c:.1f} C: fans at minimum; "
                            f"heating is outside this system, check the farm's heating")
            if heat_emergency:
                pct = 100.0
                overrides.append("HEAT_EMERGENCY")
        if dt is not None and self.applied_pct is not None and not heat_emergency:
            max_delta = lim["slew_pct_per_min"] * dt / 60.0
            if abs(pct - self.applied_pct) > max_delta:
                pct = self.applied_pct + clamp(pct - self.applied_pct, -max_delta, max_delta)
                overrides.append("SLEW_LIMIT")
        pct = clamp(pct, 0.0, 100.0)

        self.last_fused = (t_air, rh)           # unrounded, for the firmware test vectors

        # 4. actuate and supervise
        for fan in self.hal.actuators_of("fan"):
            fan.set_pct(pct)
        self.applied_pct = pct
        # No mains sense fitted: mains_ok is None (unknown), never a power_loss from the mains.
        mains_ok = None if self.hal.power is None else self.hal.power.mains_ok()
        battery_v = self._battery_v()
        rpm = None if self.hal.tach is None else self.hal.tach.read_rpm()
        fan_running = self._supervise_fan(pct, rpm, mains_ok, battery_v, now)
        self._supervise_battery(battery_v, now)
        self._supervise_edge(mains_ok is not False, now)
        self._supervise_sms(now)
        self._supervise_internet(now)
        self._supervise_bird(now)

        # 5. SMS for critical alarms
        sms = self._sms(now, t_air, rh)

        edge_link = self.last_edge_ts is not None and now - self.last_edge_ts <= self.cfg["sms"]["edge_timeout_s"]
        telemetry = {
            "ts": iso(now), "zone": self.zone, "mode": self.mode.value,
            "age_days": round(self.age_of(now), 3), "target_c": round(tgt.target_c, 2),
            "band_c": [round(tgt.t_low, 2), round(tgt.t_high, 2)],
            "rh_band_pct": [round(tgt.rh_min, 1), round(tgt.rh_max, 1)],
            "t_air_c": None if t_air is None else round(t_air, 2),
            "rh_pct": None if rh is None else round(rh, 1),
            "sensor_status": sensor_status,
            "sensors": [{"id": v.id, "t_c": v.t, "rh_pct": v.rh, "valid": v.valid(now), "fault": v.fault(now)}
                        for v in self.validators],
            "t_ref_c": self._probe(self.hal.ref_probe), "t_out_c": self._probe(self.hal.outdoor_probe),
            "fan_request_pct": round(clamp(requested, 0, 100), 1), "fan_pct": round(pct, 1),
            "fan_rpm": None if rpm is None else round(rpm),
            "fan_running": fan_running, "mains_ok": mains_ok,
            "battery_v": None if battery_v is None else round(battery_v, 2), "edge_link": edge_link,
            "overrides": overrides,
            "active_alarms": sorted(k for k, a in self.alarms.items() if a.active),
        }
        out = ControllerOutputs(telemetry=telemetry, alarms=self._out_alarms, sms=sms)
        self._out_alarms = []
        return out

    # ------------------------------------------------------------------ helpers
    def _probe(self, probe) -> float | None:
        """KPI-only probe value, or None if absent, unread or implausible. A DS18B20 reads exactly
        85.0 C after a power-on reset or a failed conversion: that value is rejected."""
        if probe is None:
            return None
        v = probe.read_c()
        lo, hi = self.cfg.get("kpi_probes", {}).get("range_c", [-40.0, 80.0])
        if v is None or v == 85.0 or not lo <= v <= hi:
            return None
        return round(v, 2)

    def _agent_fresh(self, now: float) -> bool:
        c = self.agent_cmd
        return c is not None and now - c.received_at <= min(c.ttl_s, self.agent_ttl)

    def _thermostat(self, t_air: float, tgt: AgeTarget) -> float:
        th = self.cfg["fallback"]["thermostat"]
        on, hyst, stage_pct = th["on_above_target_c"], th["hysteresis_c"], th["stage_pct"]
        e = t_air - tgt.target_c
        while self.fb_stage < len(on) and e > on[self.fb_stage]:
            self.fb_stage += 1
        while self.fb_stage > 0 and e < on[self.fb_stage - 1] - hyst:
            self.fb_stage -= 1
        p = stage_pct[self.fb_stage]
        return tgt.min_vent_pct if p is None else max(p, tgt.min_vent_pct)

    def _hysteretic(self, name: str, set_cond: bool, reset_cond: bool) -> bool:
        active = self.alarms.get(name, _Alarm()).active
        if not active and set_cond:
            return True
        if active and reset_cond:
            return False
        return active

    def _battery_v(self) -> float | None:
        if self.hal.battery is None:
            return None
        v = self.hal.battery.read_v()
        lo, hi = self._battery_cfg().get("range_v", [0.0, 20.0])
        return v if v is not None and lo <= v <= hi else None

    def _battery_cfg(self) -> dict:
        return self.cfg["power"].get("battery") or {}

    def _supervise_fan(self, pct: float, rpm: float | None, mains_ok: bool | None, battery_v: float | None,
                       now: float) -> bool:
        fm, pw = self.cfg["fan_monitor"], self.cfg["power"]
        # power: the mains (if a mains sense is fitted) or the 12 V battery line (if its voltage is measured)
        supply_lost = battery_v is not None and battery_v < self._battery_cfg().get("supply_lost_below_v", 0.0)
        if mains_ok is False or supply_lost:
            self.mains_bad_since = self.mains_bad_since if self.mains_bad_since is not None else now
        else:
            self.mains_bad_since = None
        power_loss = self.mains_bad_since is not None and now - self.mains_bad_since >= pw["loss_debounce_s"]
        what = "mains lost" if mains_ok is False else "12 V supply lost (battery, BMS or fuse)"
        self._set_alarm("power_loss", power_loss, now, f"{what}: fans cannot run" if power_loss else "power back")

        if self.hal.tach is None:
            # 2-wire fan, no tachometer: its speed cannot be checked. It counts as running when commanded
            # on, and fan_stopped / fan_stuck_on can never be raised.
            self.fan_low_since = self.fan_on_since = None
            self._set_alarm("fan_stopped", False, now, "no tachometer fitted")
            self._set_alarm("fan_stuck_on", False, now, "no tachometer fitted")
            return pct >= fm["running_min_pct"] and not power_loss
        expected = fm["rpm_per_pct"] * pct
        running = rpm is not None and rpm >= fm["min_rpm_ratio"] * expected and rpm >= fm["min_rpm"]
        # fan commanded on but not turning (suppressed during power loss: one cause, one alarm)
        if pct >= fm["running_min_pct"] and not running and not power_loss:
            self.fan_low_since = self.fan_low_since if self.fan_low_since is not None else now
        else:
            self.fan_low_since = None
        stopped = self.fan_low_since is not None and now - self.fan_low_since >= fm["fault_delay_s"]
        rpm_txt = "n/a" if rpm is None else f"{rpm:.0f}"
        self._set_alarm("fan_stopped", stopped, now, f"fan commanded {pct:.0f} % but tachometer reads {rpm_txt} rpm")
        # fan turning while commanded off
        if pct < fm["running_min_pct"] and rpm is not None and rpm > fm["stuck_on_rpm"]:
            self.fan_on_since = self.fan_on_since if self.fan_on_since is not None else now
        else:
            self.fan_on_since = None
        self._set_alarm("fan_stuck_on", self.fan_on_since is not None and now - self.fan_on_since >= fm["fault_delay_s"],
                        now, "fan turns while commanded off")
        return running

    def _supervise_battery(self, v: float | None, now: float) -> None:
        """The 3S pack's own BMS cuts off far too late (about 2.5-3.0 V per cell) and then everything
        stops without a word: warn while there is still time to recharge or swap it."""
        bc = self._battery_cfg()
        if v is None or not bc or v < bc.get("supply_lost_below_v", 0.0):
            return   # unknown, not fitted, or the supply is gone (power_loss covers it)
        for name, limit in (("battery_critical", bc["critical_v"]), ("battery_low", bc["low_v"])):
            if v < limit:
                self.batt_low_since.setdefault(name, now)
            else:
                self.batt_low_since.pop(name, None)
            active = self.alarms.get(name, _Alarm()).active
            if not active:
                active = name in self.batt_low_since and now - self.batt_low_since[name] >= bc["debounce_s"]
            elif v > limit + bc["clear_margin_v"]:
                active = False
            self._set_alarm(name, active, now, f"battery {v:.2f} V (limit {limit:.1f} V): recharge it"
                            if active else f"battery {v:.2f} V")

    def _supervise_edge(self, mains_ok: bool, now: float) -> None:
        """The edge box said nothing for too long. A power cut stops the Pi too, and already has its own
        alarm: the wait starts again when the mains return, which also leaves the Pi time to boot."""
        if not mains_ok:
            self.mains_off_at = now
        heard = max(t for t in (self.boot_ts, self.last_edge_ts, self.mains_off_at) if t is not None)
        silent = now - heard
        active = silent > self.cfg["sms"]["edge_timeout_s"]
        self._set_alarm("edge_silent", active, now, f"no message from the edge box for {silent:.0f} s" if active else "edge box back")

    def _supervise_sms(self, now: float) -> None:
        """No SMS can leave (modem not registered, phone gateway unreachable). The safety loop goes on;
        the edge pushes this alarm to the app, since an SMS cannot report it."""
        if self.hal.sms.ready():
            self.sms_down_since = None
        elif self.sms_down_since is None:
            self.sms_down_since = now
        down = 0.0 if self.sms_down_since is None else now - self.sms_down_since
        active = self.sms_down_since is not None and down >= self.cfg["sms"]["unavailable_alarm_after_s"]
        self._set_alarm("sms_unavailable", active, now,
                        f"no SMS can be sent for {down:.0f} s" if active else "SMS available again")

    def _supervise_internet(self, now: float) -> None:
        """The Pi is alive but reports that the cloud cannot be reached: the farmer's app sees nothing
        any more, so the ESP32 tells the farmer by SMS (the phone gateway needs no internet). A silent Pi
        is edge_silent instead."""
        cfg = self.cfg["sms"]
        edge_alive = self.last_edge_ts is not None and now - self.last_edge_ts <= cfg["edge_timeout_s"]
        down = 0.0 if self.cloud_down_since is None else now - self.cloud_down_since
        active = (edge_alive and self.cloud_down_since is not None
                  and down >= cfg.get("internet_lost_after_s", 60))
        self._set_alarm("internet_lost", active, now,
                        f"farm box offline for {down:.0f} s, the app cannot be reached: alerts come by SMS"
                        if active else "internet back, the app is reachable again")

    def _supervise_bird(self, now: float) -> None:
        """The camera saw a chick down (flipped), unacknowledged in the app: the edge says so in its
        heartbeat. Texted like any SMS alarm (unacked, or app unreachable). Acknowledged = flag cleared."""
        edge_alive = self.last_edge_ts is not None and now - self.last_edge_ts <= self.cfg["sms"]["edge_timeout_s"]
        self._set_alarm("bird_down", self.bird_down and edge_alive, now,
                        "chick down (flipped) seen by the camera, check the pen" if self.bird_down
                        else "chick alert acknowledged")

    def _set_alarm(self, name: str, active: bool, now: float, detail: str) -> None:
        a = self.alarms.setdefault(name, _Alarm())
        if active == a.active:
            return
        a.active, a.detail = active, detail
        if active:
            a.since, a.acked, a.last_sms, a.last_sms_ok = now, False, None, True
        self._out_alarms.append({"ts": iso(now), "zone": self.zone, "type": name, "active": active, "detail": detail})

    def _sensor_detail(self, now: float) -> str:
        return ", ".join(f"{v.id}:{v.fault(now) or 'ok'}" for v in self.validators)

    def _sms(self, now: float, t_air: float | None, rh: float | None) -> list[dict]:
        cfg = self.cfg["sms"]
        edge_down = self.last_edge_ts is None or now - self.last_edge_ts > cfg["edge_timeout_s"]
        app_unreachable = edge_down or not self.cloud_ok
        sent = []
        for name in cfg["alarm_types"]:
            a = self.alarms.get(name)
            if not a or not a.active or a.acked:
                continue
            age = now - a.since
            # edge_silent and internet_lost have already waited their delay, and nobody can acknowledge
            # them in the app, which is exactly what they report
            due = (name in ("edge_silent", "internet_lost") or age >= cfg["if_unacked_after_s"]
                   or (app_unreachable and age >= cfg["if_app_unreachable_after_s"]))
            # a failed attempt (phone gateway not reachable yet) is retried soon, not after repeat_s
            wait = cfg["repeat_s"] if a.last_sms_ok else SMS_RETRY_S
            if not due or (a.last_sms is not None and now - a.last_sms < wait):
                continue
            t_txt = "n/a" if t_air is None else f"{t_air:.1f}C"
            rh_txt = "n/a" if rh is None else f"{rh:.0f}%"
            text = f"SPG zone {self.zone} CRITICAL {name}: {a.detail}. T={t_txt} RH={rh_txt}"
            any_ok = False
            for to in cfg["recipients"]:
                ok = self.hal.sms.send(to, text)
                any_ok = any_ok or ok
                sent.append({"ts": iso(now), "to": to, "alarm": name, "text": text, "ok": ok,
                             "reason": "edge_down" if edge_down else ("no_internet" if not self.cloud_ok else "unacked")})
            a.last_sms, a.last_sms_ok = now, any_ok
        return sent
