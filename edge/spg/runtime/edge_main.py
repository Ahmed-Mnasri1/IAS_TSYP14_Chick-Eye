"""Edge runtime: agent + climate monitor + event manager behind the bus.

Inputs (from the bus): telemetry, controller alarms, vision, farmer feedback.
Outputs: agent commands, decisions, events, notifications, alarm acks, the edge heartbeat.

Two clocks:
  * wall clock (production): `run_forever()` steps every second with time.time();
  * simulated clock (tests and replays): the simulated world publishes `sim/clock`; the edge
    handles everything received for that instant, steps once, then answers `sim/clock_ack`.
    The fault flags carried by the clock (edge_down, agent_crash, internet_down) let the
    simulator switch the edge off without killing the process.

Run against Mosquitto:
    python -m spg.runtime.edge_main --host 127.0.0.1 --user edge --password ...
"""
from __future__ import annotations

import argparse
import threading
import time

from ..agent.monitor import ClimateMonitor
from ..agent.l2 import make_agent, sqlite_loader
from ..agent.huddle_alert import KEY as FLOCK_KEY, HuddleAlert
from ..agent.l3 import BehaviourLayer
from ..agent.vision_ingest import VisionIngest
from ..agent.why import explain
from ..agent.scheduler import ModeScheduler
from ..climate import StressIndex
from ..config import Config
from ..events import EventManager
from ..timeutil import iso, parse_iso
from .bus import Bus
from .topics import Topics

CLIMATE_EVENT_TYPES = ("heat_stress", "cold_stress", "high_humidity")


def expected_birds(cfg: Config, zone: int) -> int:
    """Birds the camera should count: agent.vision.expected_birds when set (the demo box's printed
    figures), else the zone's bird_count, which also sizes the simulated flock."""
    n = cfg.agent["vision"].get("expected_birds")
    return int(n) if n is not None else int(cfg.zone(zone)["bird_count"])


class EdgeRuntime:
    def __init__(self, bus: Bus, cfg: Config, zone: int = 1, sim_clock: bool = False,
                 schedule: ModeScheduler | None = None, db_path: str | None = None,
                 l3_mode: str | None = None, vision_any_count: bool = False):
        self.bus, self.cfg, self.zone = bus, cfg, zone
        self.t = Topics(cfg.farm["farm_id"])
        self.timing = cfg.timing
        self.stress = StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct)
        self.agent = make_agent(zone, cfg.agent, cfg.age_curve, self.stress, self.timing["agent_command_ttl_s"],
                                sqlite_loader(db_path, zone) if db_path else None)
        self.monitor = ClimateMonitor(cfg.agent, cfg.age_curve, self.stress)
        self.vision_ingest = VisionIngest(cfg.agent["vision"], self.timing["vision_stale_s"],
                                          None if vision_any_count else expected_birds(cfg, zone))
        self.l3 = BehaviourLayer(cfg.agent, cfg.age_curve, mode=l3_mode)
        self.huddle = HuddleAlert(cfg.agent["l3"])     # demo only: a push with the clip when the flock huddles
        self.em = EventManager(cfg.alarms, cfg.agent["recovery"]["window_s"])
        # A vs C trial schedule. Until L3 (Step 11) it only labels the decisions.
        self.schedule = schedule or ModeScheduler.from_config(cfg.agent.get("comparison"))
        self.heartbeat_s = float(self.timing.get("edge_heartbeat_s", 10))
        self.tel: dict | None = None
        self.last_agent = self.last_hb = -1e18
        # Unknown until the bridge reports: assume unreachable, so SMS escalation starts early (safe side).
        self.cloud_ok = sim_clock
        self.bird_down = False     # an unacknowledged "fallen" alert: sent to the ESP32 in the heartbeat
        self.sim_clock = sim_clock
        if not sim_clock and hasattr(self.agent, "seq"):
            # the ESP32 drops a command whose seq is not above the last one it took (replays). Counting
            # from the clock keeps seq rising across a restart of this process; from 0 the ESP32 would
            # ignore it, in fallback, until the count caught up (seen on the Pi, 2026-12-04). One command
            # per agent period (>= 1 s) never overtakes the clock; fits the ESP32's 32-bit long to 2038.
            self.agent.seq = max(self.agent.seq, int(time.time()))
        self._inbox: list[tuple[str, dict]] = []
        self._lock = threading.RLock()

        z = zone
        for topic in (self.t.telemetry(z), self.t.alarm(z), self.t.vision(z), self.t.feedback()):
            bus.subscribe(topic, self._receive)
        if sim_clock:
            bus.subscribe(self.t.sim_clock, self._on_clock)     # the simulator's flags set cloud_ok
        else:
            bus.subscribe(self.t.bridge_status, self._on_bridge_status)

    # ------------------------------------------------------------------ inputs
    def _receive(self, topic: str, msg: dict) -> None:
        with self._lock:
            if self.sim_clock:
                self._inbox.append((topic, msg))     # handled at the next clock instant
            else:
                self._handle(topic, msg, time.time())

    def _on_bridge_status(self, topic: str, msg: dict) -> None:
        with self._lock:
            self.cloud_ok = bool(msg.get("cloud_ok"))

    def _handle(self, topic: str, msg: dict, now: float) -> None:
        if topic == self.t.telemetry(self.zone):
            self.tel = msg
        elif topic == self.t.alarm(self.zone):
            self._on_alarm(msg, now)
        elif topic == self.t.vision(self.zone):
            self._on_vision(msg, now)
        elif topic.endswith("/feedback"):
            self._on_feedback(msg, now)

    def _on_alarm(self, a: dict, now: float) -> None:
        if a["type"] == "bird_down":
            return    # the ESP32's echo of our own chick-down flag: the app already has the health alert
        tel = self.tel or {}
        if a["active"]:
            self.em.activate(self.zone, a["type"], now, source="controller",
                             observed={k: tel.get(k) for k in ("t_air_c", "rh_pct", "fan_pct", "fan_rpm",
                                                               "mains_ok", "mode")},
                             cause=a["type"], text=a.get("detail", a["type"]), onset=parse_iso(a["ts"]))
        else:
            self.em.clear(self.zone, a["type"], now)

    def _on_vision(self, msg: dict, now: float) -> None:
        if not self.vision_ingest.update(msg, now):
            return
        tel = self.tel or {}
        for ha in msg.get("health_alerts", []):
            self.em.activate(self.zone, "health_alert", now, source="vision",
                             observed={"bird_box": ha["bird_box"], "confidence": ha["confidence"],
                                       "track_id": ha.get("track_id"), "alert_type": ha["type"],
                                       # fused message: the box is in its camera's frame, not the floor's
                                       "frame_wh": ha.get("frame_wh") or msg.get("frame_wh"),
                                       "camera": ha.get("camera"),
                                       "t_air_c": tel.get("t_air_c"), "rh_pct": tel.get("rh_pct")},
                             cause=ha["type"],
                             text=f"Bird {ha['type']} (confidence {ha['confidence']:.2f}); check the clip.",
                             key=f"track{ha.get('track_id')}",
                             media={"clip_url": ha.get("clip_url"),
                                    "snapshot_url": ha.get("snapshot_url")})
            if ha["type"] == "fallen" and not self.bird_down:
                self.bird_down, self.last_hb = True, float("-inf")   # tell the ESP32 now: SMS if not acked
        if msg.get("health_alerts"):
            self._flush_events(now)       # the push leaves now, not at the next loop

    def _on_feedback(self, fb: dict, now: float) -> None:
        ev = self.em.feedback(fb["event_id"], fb["action"], fb.get("user", "farmer"), now, fb.get("comment"))
        if fb["action"] == "ack" and ev:
            if ev["source"] == "controller":
                self.bus.publish(self.t.alarm_ack(ev["zone"]),
                                 {"ts": iso(now), "zone": ev["zone"], "type": ev["type"],
                                  "user": fb.get("user", "farmer")}, qos=1)
            if ev["type"] == "health_alert":
                self.em.clear(ev["zone"], "health_alert", now, key=ev["key"])
                if (ev.get("diagnosis") or {}).get("cause") == "fallen" and self.bird_down:
                    self.bird_down, self.last_hb = False, float("-inf")   # acked: no SMS

    # ------------------------------------------------------------------ one step
    def step(self, now: float, *, agent_alive: bool = True) -> None:
        with self._lock:
            if now - self.last_hb >= self.heartbeat_s:
                self.last_hb = now
                self.bus.publish(self.t.heartbeat, {"ts": iso(now), "alive": True, "cloud_ok": self.cloud_ok,
                                                    "bird_down": self.bird_down,
                                                    "agent_level": self.agent.LEVEL.split("-")[0]}, qos=1, retain=True)
            tel = self.tel
            if agent_alive and tel is not None and now - self.last_agent >= self.timing["agent_period_s"]:
                self.last_agent = now
                prev_stage = self.agent.stage
                dec, cmd = self.agent.step(tel, now)
                dec.update(self.schedule.label(now))
                snapshot = self.vision_ingest.snapshot(now)
                behaviour = self.l3.step(dec, cmd, tel, snapshot, self.agent, now)
                dec["why"] = explain(dec, self.agent, prev_stage)     # read-only: the app's "Why?"
                self.bus.publish(self.t.decision(self.zone), dec)
                if cmd:
                    self.bus.publish(self.t.cmd_agent(self.zone), cmd, qos=1)
                for ch in self.monitor.update(tel, now) + behaviour:
                    if ch.active:
                        self.em.activate(self.zone, ch.type, now, source="agent", observed=ch.observed,
                                         cause=ch.cause, text=ch.text, onset=ch.onset)
                    else:
                        self.em.clear(self.zone, ch.type, now)
                self._huddle_alert(snapshot, dec, tel, now)
                if dec["changed"]:
                    self.em.add_action_all(self.zone, now, f"fan stage {dec['stage']} ({dec['fan_pct']:.0f} %)",
                                           ",".join(dec["reasons"]), CLIMATE_EVENT_TYPES)
                    if self.huddle.active:
                        self.em.add_action(self.zone, "health_alert", now,
                                           f"fan stage {dec['stage']} ({dec['fan_pct']:.0f} %)",
                                           ",".join(dec["reasons"]), key=FLOCK_KEY)
            self.em.tick(now)
            self._flush_events(now)

    def _huddle_alert(self, snapshot: dict, dec: dict, tel: dict, now: float) -> None:
        """Demo: the flock starts huddling -> one alert with the camera's photo and clip; spread -> closed."""
        change = self.huddle.update(snapshot, now)
        msg = self.vision_ingest.latest or {}
        if change == "activated":
            self.em.activate(self.zone, "health_alert", now, source="vision",
                             observed=self.huddle.observed(msg, dec, tel), cause="huddling",
                             text=self.huddle.text(msg, dec), key=FLOCK_KEY,
                             media={"clip_url": None, "snapshot_url": None})
        elif change == "cleared":
            self.em.clear(self.zone, "health_alert", now, key=FLOCK_KEY)

    def _flush_events(self, now: float) -> None:
        updates, notes = self.em.drain()
        for u in updates:
            self.bus.publish(self.t.events, u, qos=1)
        for n in notes:
            self.bus.publish(self.t.notify, n, qos=1)

    # ------------------------------------------------------------------ simulated clock
    def _on_clock(self, topic: str, msg: dict) -> None:
        now = parse_iso(msg["ts"])
        flags = msg.get("flags", {})
        with self._lock:
            inbox, self._inbox = self._inbox, []
            if not flags.get("edge_down"):
                self.cloud_ok = not flags.get("internet_down")
                for t, m in inbox:
                    self._handle(t, m, now)
                self.step(now, agent_alive=not flags.get("agent_crash"))
            # edge down: the box is off, so whatever arrived meanwhile is lost
        self.bus.publish(self.t.sim_clock_ack, {"seq": msg["seq"]}, qos=1)

    # ------------------------------------------------------------------ wall clock
    def run_forever(self, period_s: float = 1.0) -> None:
        while True:
            self.step(time.time())
            time.sleep(period_s)


def main() -> None:
    from .bus import MqttBus

    ap = argparse.ArgumentParser(description="SPG edge runtime (agent + events) on MQTT")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--user", default="edge")
    ap.add_argument("--password", default=None)
    ap.add_argument("--zone", type=int, default=1)
    ap.add_argument("--sim-clock", action="store_true", help="follow the simulator's clock (replays)")
    ap.add_argument("--db", default=None, help="edge SQLite log, needed by the L2 agent to refit its model")
    ap.add_argument("--l3-mode", choices=("shadow", "active"), default=None, help="overrides agent.yaml")
    ap.add_argument("--vision-any-count", action="store_true",
                    help="skip the flock-size check: for recordings of another flock")
    ap.add_argument("--no-weather", action="store_true", help="do not fetch the weather forecast")
    ap.add_argument("--weather-cache", default="data/weather.json",
                    help="last forecast on disk, kept for when the internet is down")
    ap.add_argument("--demo", action="store_true",
                    help="jury demo: merge config/demo.yaml (camera huddling drives the fan, delays in seconds)")
    a = ap.parse_args()
    cfg = Config.load()
    if a.demo:
        cfg.with_overlay(cfg.config_dir / "demo.yaml")
        print("DEMO MODE: config/demo.yaml merged. The camera acts on the fan without the temperature.", flush=True)
    t = Topics(cfg.farm["farm_id"])
    bus = MqttBus("spg-edge", a.host, a.port, a.user, a.password, sync=a.sim_clock,
                  will=(t.heartbeat, {"ts": iso(time.time()), "alive": False, "cloud_ok": False}))
    rt = EdgeRuntime(bus, cfg, a.zone, sim_clock=a.sim_clock, db_path=a.db, l3_mode=a.l3_mode,
                     vision_any_count=a.vision_any_count)
    wcfg = cfg.farm.get("weather") or {}
    if not a.sim_clock and not a.no_weather and wcfg.get("enabled"):
        from ..weather import WeatherService

        ws = WeatherService(bus, cfg.farm["farm_id"], wcfg, a.zone, cache_path=a.weather_cache)
        threading.Thread(target=ws.run_forever, name="weather", daemon=True).start()
    if a.sim_clock:
        threading.Event().wait()      # everything happens in the clock handler
    else:
        rt.run_forever()


if __name__ == "__main__":
    main()
