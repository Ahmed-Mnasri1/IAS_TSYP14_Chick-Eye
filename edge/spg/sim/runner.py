"""In-process, deterministic scenario runner (simulated clock, no MQTT).

Wires: simulated house + HAL -> SafetyController (ESP32 role) -> telemetry -> RuleAgent +
ClimateMonitor (edge role) -> EventManager -> notifications -> simulated farmer (app role).
The message dicts passed between the parts are exactly the MQTT payloads, so the same
components run unchanged behind MQTT later.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import yaml

from ..agent.monitor import ClimateMonitor
from ..agent.l2 import PredictiveAgent, make_agent
from ..agent.l3 import BehaviourLayer
from ..agent.vision_ingest import VisionIngest
from ..agent.scheduler import ModeScheduler
from ..agent.why import explain
from ..climate import StressIndex
from ..config import Config
from ..controller.hal import ControllerHal
from ..controller.safety import SafetyController
from ..events import EventManager
from ..kpi import compute_kpis, compute_kpis_by_mode, fault_detection
from ..timeutil import age_days, epoch_of, iso, parse_iso
from .birds import SimFlock
from .hal_sim import SimBattery, SimFan, SimPower, SimSms, SimTachometer, SimTempProbe, SimTHSensor
from .house import House, HouseParams, Weather

CLIMATE_EVENT_TYPES = ("heat_stress", "cold_stress", "high_humidity")


@dataclass
class RunResult:
    scenario: dict
    telemetry: list = field(default_factory=list)
    decisions: list = field(default_factory=list)
    commands: list = field(default_factory=list)
    alarms: list = field(default_factory=list)
    event_updates: list = field(default_factory=list)
    events: dict = field(default_factory=dict)
    notifications: list = field(default_factory=list)
    sms: list = field(default_factory=list)
    vision: list = field(default_factory=list)
    log: list = field(default_factory=list)
    kpis: dict = field(default_factory=dict)

    def save(self, out_dir: Path) -> Path:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name in ("telemetry", "decisions", "commands", "alarms", "event_updates", "notifications",
                     "sms", "vision", "log"):
            with open(out_dir / f"{name}.jsonl", "w", encoding="utf-8") as f:
                for rec in getattr(self, name):
                    f.write(json.dumps(rec) + "\n")
        (out_dir / "events.json").write_text(json.dumps(list(self.events.values()), indent=1), encoding="utf-8")
        (out_dir / "kpi.json").write_text(json.dumps(self.kpis, indent=2), encoding="utf-8")
        (out_dir / "scenario.yaml").write_text(yaml.safe_dump(self.scenario, sort_keys=False), encoding="utf-8")
        return out_dir


def load_scenario(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


class Simulation:
    def __init__(self, scenario: dict, cfg: Config | None = None):
        self.sc = scenario
        self.cfg = cfg or Config.load()
        cfg = self.cfg
        self.zone = int(scenario.get("zone", 1))
        zcfg = cfg.zone(self.zone)
        self.timing = cfg.timing
        self.rng = random.Random(scenario.get("seed", 0))
        self.start = parse_iso(scenario["start"])
        self.duration_s = float(scenario["duration_h"]) * 3600
        self.placement = epoch_of(scenario.get("placement_date", zcfg["placement_date"]))
        self.n_birds = int(scenario.get("birds", zcfg["bird_count"]))

        init = scenario.get("initial", {})
        self.house = House(HouseParams(**{**zcfg.get("house", {}), **scenario.get("house", {})}),
                           init.get("t_c", cfg.age_curve.at(age_days(self.placement, self.start)).target_c),
                           init.get("rh_pct", 60.0))
        self.weather = Weather(**scenario["weather"])

        self.power = SimPower()
        self.fan = SimFan()
        self.sensors = [SimTHSensor(sid, self.house, self.rng, bias_t=0.1 * i)
                        for i, sid in enumerate(zcfg["sensors"])]
        self.tach = SimTachometer(self.house, cfg.safety["fan_monitor"]["rpm_per_pct"], self.rng, self.power)
        self.sms = SimSms()
        # optional KPI probes (proposed D8: DS18B20). Own random stream, so adding them does not
        # change the rest of the run.
        probes = set(scenario.get("probes", []))
        prng = random.Random(scenario.get("seed", 0) + 7919)
        self.t_out = self.weather.at(0.0, 0.0)[0]
        self.ref_probe = SimTempProbe("ref", lambda: self.house.t, prng, bias=0.15) if "t_ref" in probes else None
        self.outdoor_probe = SimTempProbe("out", lambda: self.t_out, prng, noise=0.1) if "t_out" in probes else None
        # optional 3S pack voltage (the battery-only pilot). Own random stream, like the probes.
        self.run_h = 0.0
        bat = scenario.get("battery")
        self.battery = None if not bat else SimBattery(lambda: self.run_h, lambda: self.house.fan_speed,
                                                       random.Random(scenario.get("seed", 0) + 104729), **bat)
        hal = ControllerHal(self.sensors, self.fan, self.tach, self.power, self.sms,
                            ref_probe=self.ref_probe, outdoor_probe=self.outdoor_probe, battery=self.battery)
        age_of = lambda now: age_days(self.placement, now)  # noqa: E731
        self.controller = SafetyController(self.zone, cfg.safety, self.timing, cfg.age_curve, hal, age_of)

        self.stress = StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct)
        self.agent = make_agent(self.zone, {**cfg.agent, "level": scenario.get("agent_level", cfg.agent["level"])},
                                cfg.age_curve, self.stress, self.timing["agent_command_ttl_s"])
        self.monitor = ClimateMonitor(cfg.agent, cfg.age_curve, self.stress)
        self.em = EventManager(cfg.alarms, cfg.agent["recovery"]["window_s"])
        # A vs C trial: a scenario can carry its own schedule, else the one in agent.yaml
        self.schedule = ModeScheduler.from_config(scenario.get("comparison", cfg.agent.get("comparison")))

        vis = scenario.get("vision", {})
        self.vision_on = vis.get("enabled", True)
        self.flock = SimFlock(self.zone, self.n_birds, self.rng, vis.get("health_alerts_per_day", 2.0),
                              produce_thermal=vis.get("thermal", True), vision_cfg=cfg.agent["vision"],
                              overrides=vis.get("overrides"), start=self.start)
        self.vision_ingest = VisionIngest(cfg.agent["vision"], self.timing["vision_stale_s"], self.n_birds)
        self.l3 = BehaviourLayer(cfg.agent, cfg.age_curve, mode=scenario.get("l3_mode"))
        self.farmer = {"ack_after_s": 300, "verdict": "confirm", "delivery_latency_s": 3, **scenario.get("farmer", {})}
        self.faults = scenario.get("faults", [])
        self.manual = sorted(scenario.get("manual", []), key=lambda m: m["at_h"])
        self.flags: dict[str, bool] = {}

    # ------------------------------------------------------------------ faults
    def _apply_faults(self, run_h: float) -> None:
        self.run_h = run_h
        active = [f for f in self.faults if f["at_h"] <= run_h < f.get("until_h", float("inf"))]
        kinds = {f["kind"] for f in active}
        self.flags = {k: k in kinds for k in ("fan_failure", "power_cut", "internet_down", "edge_down",
                                              "agent_crash", "heater_failure")}
        self.power.ok = not self.flags["power_cut"]
        self.sms.ok = "gsm_down" not in kinds
        self.tach.fault = "dead" if "tach_dead" in kinds else None
        for s in self.sensors:
            s.fault = None
            for f in active:
                if f.get("sensor") == s.id and f["kind"].startswith("sensor_"):
                    s.fault = f["kind"].removeprefix("sensor_")
                    if s.fault == "drift":
                        s.drift_c = f.get("rate_c_per_h", 1.0) * (run_h - f["at_h"])

    # ------------------------------------------------------------------ main loop
    def run(self) -> RunResult:
        r = RunResult(scenario=self.sc)
        if isinstance(self.agent, PredictiveAgent):     # the run's own log stands in for the edge's SQLite
            self.agent.load_telemetry = lambda start, end: [m for m in r.telemetry if start <= parse_iso(m["ts"]) <= end]
        dt = float(self.timing["controller_tick_s"])
        tel_period, agent_period = self.timing["telemetry_period_s"], self.timing["agent_period_s"]
        vis_period = self.timing["vision_period_s"]
        last_tel = last_agent = last_vis = last_vis_log = -1e18
        pending_alarms: list[dict] = []
        undelivered: list[dict] = []          # notifications waiting for internet
        farmer_todo: list[tuple[float, str, str]] = []   # (due, action, event_id)
        manual_i = 0
        tel = None
        steps = int(self.duration_s / dt)

        for i in range(steps + 1):
            now = self.start + i * dt
            run_h = i * dt / 3600.0
            self._apply_faults(run_h)
            edge_ok = not self.flags["edge_down"]
            net_ok = not self.flags["internet_down"]
            tgt = self.cfg.age_curve.at(age_days(self.placement, now))
            hod = datetime.fromtimestamp(now, tz=timezone.utc).hour + (now % 3600) / 3600.0
            t_out, rh_out = self.weather.at(hod, run_h)
            self.t_out = t_out
            if i > 0:
                self.house.step(dt, fan_cmd_pct=self.fan.cmd_pct, mains_ok=self.power.ok,
                                fan_failed=self.flags["fan_failure"], heater_failed=self.flags["heater_failure"],
                                t_out=t_out, rh_out=rh_out, age_days=age_days(self.placement, now),
                                n_birds=self.n_birds, target_c=tgt.target_c)

            # app -> backend -> edge -> controller (needs internet and the edge link)
            while manual_i < len(self.manual) and self.manual[manual_i]["at_h"] <= run_h:
                m = self.manual[manual_i]
                manual_i += 1
                cmd = {"ts": iso(now), "zone": self.zone, "mode": m["mode"], "user": m.get("user", "farmer"),
                       **({"fan_pct": m["fan_pct"]} if "fan_pct" in m else {})}
                if net_ok and edge_ok:
                    self.controller.on_manual_command(cmd, now)
                    r.log.append({"ts": iso(now), "msg": f"manual command applied: {cmd}"})
                else:
                    r.log.append({"ts": iso(now), "msg": f"manual command lost (no link): {cmd}"})

            if edge_ok:
                self.controller.on_edge_heartbeat(now, cloud_ok=net_ok)
            out = self.controller.tick(now)
            tel = out.telemetry
            if now - last_tel >= tel_period:
                r.telemetry.append(tel)
                last_tel = now
            r.alarms.extend(out.alarms)
            r.sms.extend(out.sms)
            pending_alarms.extend(out.alarms)
            if edge_ok and pending_alarms:
                for a in pending_alarms:
                    self._handle_alarm(a, tel, now)
                pending_alarms = []

            if edge_ok and not self.flags["agent_crash"] and now - last_agent >= agent_period:
                last_agent = now
                prev_stage = self.agent.stage
                dec, cmd = self.agent.step(tel, now)
                dec.update(self.schedule.label(now))
                behaviour = self.l3.step(dec, cmd, tel, self.vision_ingest.snapshot(now), self.agent, now)
                dec["why"] = explain(dec, self.agent, prev_stage)     # read-only: the app's "Why?"
                r.decisions.append(dec)
                if cmd:
                    self.controller.on_agent_command(cmd, now)
                    r.commands.append(cmd)
                for ch in self.monitor.update(tel, now) + behaviour:
                    if ch.active:
                        self.em.activate(self.zone, ch.type, now, source="agent", observed=ch.observed,
                                         cause=ch.cause, text=ch.text, onset=ch.onset)
                    else:
                        self.em.clear(self.zone, ch.type, now)
                if dec["changed"]:
                    self.em.add_action_all(self.zone, now, f"fan stage {dec['stage']} ({dec['fan_pct']:.0f} %)",
                                           ",".join(dec["reasons"]), CLIMATE_EVENT_TYPES)

            if self.vision_on and edge_ok and now - last_vis >= vis_period:
                last_vis = now
                _, e_true = self.stress.error(self.house.t, self.house.rh, tgt.target_c)
                msg = self.flock.observe(now, e_true, vis_period)
                self.vision_ingest.update(msg, now)
                if now - last_vis_log >= 60 or msg["health_alerts"]:
                    r.vision.append(msg)
                    last_vis_log = now
                for ha in msg["health_alerts"]:
                    self.em.activate(self.zone, "health_alert", now, source="vision",
                                     observed={"bird_box": ha["bird_box"], "confidence": ha["confidence"],
                                               "track_id": ha["track_id"], "alert_type": ha["type"],
                                               "frame_wh": msg.get("frame_wh"),
                                               "t_air_c": tel["t_air_c"], "rh_pct": tel["rh_pct"]},
                                     cause=ha["type"],
                                     text=f"Bird {ha['type']} (confidence {ha['confidence']:.2f}); check the clip.",
                                     key=f"track{ha['track_id']}",
                                     media={"clip_url": ha.get("clip_url"),
                                            "snapshot_url": ha.get("snapshot_url")})

            # edge -> backend -> phone, and the farmer's reactions
            self.em.tick(now)
            updates, notes = self.em.drain()
            r.event_updates.extend(updates)
            r.notifications.extend(notes)
            undelivered.extend(notes)
            if net_ok and undelivered:
                lat = self.farmer["delivery_latency_s"]
                for n in undelivered:
                    for eid in n["event_ids"]:
                        farmer_todo.append((now + lat, "delivered", eid))
                        if self.farmer.get("ack_after_s") is not None:
                            farmer_todo.append((now + lat + self.farmer["ack_after_s"], "ack", eid))
                            if self.farmer.get("verdict") in ("confirm", "reject"):
                                farmer_todo.append((now + lat + self.farmer["ack_after_s"],
                                                    self.farmer["verdict"], eid))
                undelivered = []
            if net_ok:
                due = [x for x in farmer_todo if x[0] <= now]
                farmer_todo = [x for x in farmer_todo if x[0] > now]
                for _, action, eid in due:
                    ev = self.em.feedback(eid, action, "farmer", now)
                    if action == "ack" and ev:
                        if ev["source"] == "controller" and edge_ok:
                            self.controller.on_alarm_ack(ev["type"], now)
                        if ev["type"] == "health_alert":
                            self.em.clear(ev["zone"], "health_alert", now, key=ev["key"])
                u2, n2 = self.em.drain()
                r.event_updates.extend(u2)
                r.notifications.extend(n2)
                undelivered.extend(n2)

        r.events = dict(self.em.events)
        r.kpis = compute_kpis(r.telemetry, list(r.events.values()), r.sms, self.stress, tel_period,
                              self.cfg.age_curve, decisions=r.decisions)
        r.kpis["fault_detection"] = fault_detection(self.faults, self.start, list(r.events.values()), r.sms)
        if self.schedule.enabled:
            r.kpis["by_mode"] = compute_kpis_by_mode(r.telemetry, list(r.events.values()), r.sms, self.stress,
                                                     tel_period, self.cfg.age_curve, self.schedule, r.decisions)
        r.kpis["farm_heater_runtime_h"] = round(self.house.heater_runtime_s / 3600, 2)   # farm's, not ours
        return r

    def _handle_alarm(self, a: dict, tel: dict, now: float) -> None:
        if a["active"]:
            self.em.activate(self.zone, a["type"], now, source="controller",
                             observed={"t_air_c": tel["t_air_c"], "rh_pct": tel["rh_pct"], "fan_pct": tel["fan_pct"],
                                       "fan_rpm": tel["fan_rpm"], "mains_ok": tel["mains_ok"],
                                       "mode": tel["mode"]},
                             cause=a["type"], text=a.get("detail", a["type"]), onset=parse_iso(a["ts"]))
        else:
            self.em.clear(self.zone, a["type"], now)
