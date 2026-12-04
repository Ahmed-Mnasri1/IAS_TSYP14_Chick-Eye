"""Simulated world on the bus: house physics + the ESP32 safety controller + the camera + the
farmer's phone. It owns the simulated clock and runs in lockstep with the edge runtime:

  each controller tick (5 s of simulated time)
    1. physics step, fault flags;
    2. the "app" (stand-in for app -> backend -> bridge) sends due manual commands and the
       farmer's feedback; the camera sends vision;
    3. the ESP32 applies everything it received, ticks, publishes telemetry and alarms;
    4. `sim/clock` goes out; the edge handles that instant and answers `sim/clock_ack`.

The ESP32 and the world use separate bus clients (separate MQTT users, so the broker ACLs are
exercised). Run against Mosquitto, with the edge in another process:
    python -m spg.runtime.edge_main --sim-clock --user edge --password ...
    python -m spg.runtime.esp32_sim_main scenarios/fan_failure.yaml --password-file ...
"""
from __future__ import annotations

import argparse
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

from ..config import Config
from ..kpi import compute_kpis, compute_kpis_by_mode, fault_detection
from ..sim.runner import Simulation
from ..timeutil import age_days, iso
from .bus import Bus
from .topics import Topics


@dataclass
class ReplayResult:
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


class Esp32Node:
    """The controller on its own bus client: receives commands, publishes telemetry/alarms.
    Alarm transitions wait in an outbox while the edge heartbeat is missing, and all active
    alarms are re-sent when the edge comes back (the edge's event manager ignores duplicates)."""

    def __init__(self, bus: Bus, topics: Topics, zone: int, controller, link_timeout_s: float):
        self.bus, self.t, self.zone, self.ctl = bus, topics, zone, controller
        self.link_timeout_s = link_timeout_s
        self._inbox: list[tuple[str, dict]] = []
        self._lock = threading.Lock()
        self.outbox: list[dict] = []
        self.edge_seen_at: float | None = None
        self.link_up = False
        self.commands: list[dict] = []
        for topic in (topics.cmd_agent(zone), topics.cmd_manual(zone), topics.alarm_ack(zone), topics.heartbeat):
            bus.subscribe(topic, self._receive)
        bus.publish(topics.status(zone), {"online": True}, qos=1, retain=True)

    def _receive(self, topic: str, msg: dict) -> None:
        with self._lock:
            self._inbox.append((topic, msg))

    def apply_inbox(self, now: float) -> None:
        with self._lock:
            inbox, self._inbox = self._inbox, []
        for topic, msg in inbox:
            if topic == self.t.cmd_agent(self.zone):
                self.ctl.on_agent_command(msg, now)
                self.commands.append(msg)
            elif topic == self.t.cmd_manual(self.zone):
                self.ctl.on_manual_command(msg, now)
            elif topic == self.t.alarm_ack(self.zone):
                self.ctl.on_alarm_ack(msg["type"], now)
            elif topic == self.t.heartbeat and msg.get("alive"):
                self.ctl.on_edge_heartbeat(now, cloud_ok=msg.get("cloud_ok", True),
                                           bird_down=msg.get("bird_down", False))
                self.edge_seen_at = now

    def tick(self, now: float, publish_telemetry: bool):
        out = self.ctl.tick(now)
        if publish_telemetry:
            self.bus.publish(self.t.telemetry(self.zone), out.telemetry)
        self.outbox.extend(out.alarms)
        up = self.edge_seen_at is not None and now - self.edge_seen_at <= self.link_timeout_s
        if up and not self.link_up:           # edge back: re-send every active alarm
            known = {a["type"] for a in self.outbox}
            for name, a in self.ctl.alarms.items():
                if a.active and name not in known:
                    self.outbox.append({"ts": iso(a.since), "zone": self.zone, "type": name,
                                        "active": True, "detail": a.detail})
        self.link_up = up
        if up:
            for a in self.outbox:
                self.bus.publish(self.t.alarm(self.zone), a, qos=1)
            self.outbox = []
        return out


class SimWorld:
    def __init__(self, scenario: dict, cfg: Config, esp32_bus: Bus, world_bus: Bus,
                 ack_timeout_s: float = 10.0):
        self.sim = Simulation(scenario, cfg)       # house, sensors, controller, flock, faults
        self.cfg, self.sc = cfg, scenario
        s = self.sim
        self.zone = s.zone
        self.t = Topics(cfg.farm["farm_id"])
        self.world = world_bus
        self.esp32 = Esp32Node(esp32_bus, self.t, s.zone, s.controller,
                               link_timeout_s=2.5 * float(cfg.timing.get("edge_heartbeat_s", 10)))
        self.ack_timeout_s = ack_timeout_s
        self._acked = threading.Condition()
        self._ack_seq = -1
        self.r = ReplayResult(scenario=scenario)
        self._notes: list[dict] = []
        self._notes_lock = threading.Lock()
        # the ESP32 client receives the edge's ack after the edge's commands: the ack proves
        # every command for this instant has reached the controller
        esp32_bus.subscribe(self.t.sim_clock_ack, self._on_ack)
        world_bus.subscribe(self.t.notify, self._on_notify)
        world_bus.subscribe(self.t.decision(self.zone), lambda _t, m: self.r.decisions.append(m))
        world_bus.subscribe(self.t.events, lambda _t, m: self.r.event_updates.append(m))

    def _on_ack(self, topic: str, msg: dict) -> None:
        with self._acked:
            self._ack_seq = max(self._ack_seq, msg["seq"])
            self._acked.notify_all()

    def _on_notify(self, topic: str, msg: dict) -> None:
        with self._notes_lock:
            self._notes.append(msg)
            self.r.notifications.append(msg)

    def _wait_ack(self, seq: int) -> None:
        with self._acked:
            if not self._acked.wait_for(lambda: self._ack_seq >= seq, self.ack_timeout_s):
                raise TimeoutError(f"edge did not acknowledge sim clock {seq}")

    def run(self, progress: Callable[[float], None] | None = None) -> ReplayResult:
        for run_h in self.steps():
            if progress and int(run_h * 720) % 720 == 0:
                progress(run_h)
        return self.r

    def steps(self):
        """Advance one controller tick per iteration and yield the run time in hours, so a caller
        (a test, an API client) can act between ticks."""
        s, r, t, z = self.sim, self.r, self.t, self.zone
        dt = float(s.timing["controller_tick_s"])
        tel_period, vis_period = s.timing["telemetry_period_s"], s.timing["vision_period_s"]
        last_tel = last_vis = last_vis_log = -1e18
        undelivered: list[dict] = []
        farmer_todo: list[tuple[float, str, str]] = []
        manual_i = 0
        steps = int(s.duration_s / dt)

        for i in range(steps + 1):
            now = s.start + i * dt
            run_h = i * dt / 3600.0
            s._apply_faults(run_h)
            edge_ok, net_ok = not s.flags["edge_down"], not s.flags["internet_down"]
            tgt = self.cfg.age_curve.at(age_days(s.placement, now))
            hod = datetime.fromtimestamp(now, tz=timezone.utc).hour + (now % 3600) / 3600.0
            t_out, rh_out = s.weather.at(hod, run_h)
            s.t_out = t_out
            if i > 0:
                s.house.step(dt, fan_cmd_pct=s.fan.cmd_pct, mains_ok=s.power.ok,
                             fan_failed=s.flags["fan_failure"], heater_failed=s.flags["heater_failure"],
                             t_out=t_out, rh_out=rh_out, age_days=age_days(s.placement, now),
                             n_birds=s.n_birds, target_c=tgt.target_c)

            # app -> backend -> edge -> controller: needs the internet and the edge
            while manual_i < len(s.manual) and s.manual[manual_i]["at_h"] <= run_h:
                m = s.manual[manual_i]
                manual_i += 1
                cmd = {"ts": iso(now), "zone": z, "mode": m["mode"], "user": m.get("user", "farmer"),
                       **({"fan_pct": m["fan_pct"]} if "fan_pct" in m else {})}
                if net_ok and edge_ok:
                    self.world.publish(t.cmd_manual(z), cmd, qos=1)
                    r.log.append({"ts": iso(now), "msg": f"manual command sent: {cmd}"})
                else:
                    r.log.append({"ts": iso(now), "msg": f"manual command lost (no link): {cmd}"})

            # farmer's phone: notifications arrive only with the internet
            with self._notes_lock:
                undelivered.extend(self._notes)
                self._notes = []
            if net_ok and undelivered:
                lat = s.farmer["delivery_latency_s"]
                for n in undelivered:
                    for eid in n["event_ids"]:
                        farmer_todo.append((now + lat, "delivered", eid))
                        if s.farmer.get("ack_after_s") is not None:
                            farmer_todo.append((now + lat + s.farmer["ack_after_s"], "ack", eid))
                            if s.farmer.get("verdict") in ("confirm", "reject"):
                                farmer_todo.append((now + lat + s.farmer["ack_after_s"], s.farmer["verdict"], eid))
                undelivered = []
            if net_ok:
                due = [x for x in farmer_todo if x[0] <= now]
                farmer_todo = [x for x in farmer_todo if x[0] > now]
                for _, action, eid in due:
                    self.world.publish(t.feedback(eid), {"ts": iso(now), "event_id": eid, "action": action,
                                                         "user": "farmer"}, qos=1)

            # camera
            if s.vision_on and now - last_vis >= vis_period:
                last_vis = now
                _, e_true = s.stress.error(s.house.t, s.house.rh, tgt.target_c)
                msg = s.flock.observe(now, e_true, vis_period)
                self.world.publish(t.vision(z), msg)
                if now - last_vis_log >= 60 or msg["health_alerts"]:
                    r.vision.append(msg)
                    last_vis_log = now

            # controller
            self.esp32.apply_inbox(now)
            pub_tel = now - last_tel >= tel_period
            out = self.esp32.tick(now, pub_tel)
            if pub_tel:
                r.telemetry.append(out.telemetry)
                last_tel = now
            r.alarms.extend(out.alarms)
            r.sms.extend(out.sms)

            # edge handles this instant
            self.world.publish(t.sim_clock, {"seq": i, "ts": iso(now),
                                             "flags": {k: s.flags[k] for k in ("edge_down", "agent_crash",
                                                                                "internet_down")}}, qos=1)
            self._wait_ack(i)
            self.now = now
            r.commands = self.esp32.commands
            yield run_h

        self.esp32.apply_inbox(s.start + steps * dt)     # commands sent at the last instant


def finish(result: ReplayResult, sim: Simulation, events: dict) -> ReplayResult:
    """KPIs from what crossed the bus, computed exactly like the in-process runner."""
    result.events = dict(events)
    tel_period = sim.timing["telemetry_period_s"]
    result.kpis = compute_kpis(result.telemetry, list(result.events.values()), result.sms, sim.stress, tel_period,
                               sim.cfg.age_curve, decisions=result.decisions)
    result.kpis["fault_detection"] = fault_detection(sim.faults, sim.start, list(result.events.values()), result.sms)
    result.kpis["farm_heater_runtime_h"] = round(sim.house.heater_runtime_s / 3600, 2)
    if sim.schedule.enabled:
        result.kpis["by_mode"] = compute_kpis_by_mode(result.telemetry, list(result.events.values()), result.sms,
                                                      sim.stress, tel_period, sim.cfg.age_curve, sim.schedule,
                                                      result.decisions)
    return result


def main() -> None:
    from ..sim.runner import load_scenario
    from .bus import MqttBus

    ap = argparse.ArgumentParser(description="Simulated house + ESP32 + camera + farmer, in lockstep with the edge")
    ap.add_argument("scenario")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--esp32-user", default="esp32-z1")
    ap.add_argument("--esp32-password", default=None)
    ap.add_argument("--sim-user", default="sim")
    ap.add_argument("--sim-password", default=None)
    a = ap.parse_args()
    cfg = Config.load()
    sc = load_scenario(a.scenario)
    t = Topics(cfg.farm["farm_id"])
    z = int(sc.get("zone", 1))
    esp = MqttBus(f"spg-esp32-z{z}", a.host, a.port, a.esp32_user, a.esp32_password, sync=True,
                  will=(t.status(z), {"online": False}))
    world = MqttBus("spg-sim-world", a.host, a.port, a.sim_user, a.sim_password, sync=True)
    w = SimWorld(sc, cfg, esp, world, ack_timeout_s=30.0)
    r = w.run(progress=lambda h: print(f"  {sc['name']}: {h:5.1f} h", flush=True))
    print(f"done: {len(r.telemetry)} telemetry, {len(r.decisions)} decisions, {len(r.sms)} SMS")
    esp.close()
    world.close()


if __name__ == "__main__":
    main()
