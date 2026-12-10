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
import logging
import threading
import time
from typing import Callable

from ..agent.monitor import ClimateMonitor
from ..agent.outlook import ALARM_SCENARIO, DangerTwin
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

log = logging.getLogger(__name__)

CLIMATE_EVENT_TYPES = ("heat_stress", "cold_stress", "high_humidity")

# What a blocked camera means for the farmer (cv-feasibility/scripts/lens_watch.py reasons).
LENS_TEXT = {"covered": ("covered or in the dark", "CAMERA BLOCKED"),       # (cause in the alert, LCD line 1)
             "dusty": ("lens dusty or blurred", "CAMERA BLOCKED"),
             "frozen": ("picture frozen", "CAMERA BLOCKED")}
REMIND_S = 12.0        # a lasting state (no vision, backup server) comes back on the LCD this often
PI_BACK_S = 8.0        # backup: no telemetry / vision this long -> the Pi is in charge again


def _reason_words(dec: dict) -> str:
    """A fan decision's main reason, short enough for 20 LCD columns."""
    r = ",".join(dec.get("reasons") or []).lower()
    for key, words in (("huddl", "flock huddling"), ("spread", "birds at the walls"), ("pant", "flock panting"),
                       ("demo_baseline", "flock normal"),
                       ("felt", "felt temperature"), ("heat", "too warm"), ("cold", "too cold"),
                       ("humid", "humidity"), ("min", "min ventilation")):
        if key in r:
            return words
    return (dec.get("reasons") or ["agent"])[0].replace("_", " ")


def expected_birds(cfg: Config, zone: int) -> int:
    """Birds the camera should count: agent.vision.expected_birds when set (the demo box's printed
    figures), else the zone's bird_count, which also sizes the simulated flock."""
    n = cfg.agent["vision"].get("expected_birds")
    return int(n) if n is not None else int(cfg.zone(zone)["bird_count"])


class EdgeRuntime:
    def __init__(self, bus: Bus, cfg: Config, zone: int = 1, sim_clock: bool = False,
                 schedule: ModeScheduler | None = None, db_path: str | None = None,
                 l3_mode: str | None = None, vision_any_count: bool = False, role: str = "pi"):
        self.bus, self.cfg, self.zone = bus, cfg, zone
        # "pi": the farm box. "backup": the backup server, which takes over when the Pi's edge stops: the
        # camera and the ESP32 link switch to its broker (runtime/failover.py), and its first message
        # from them tells the farmer.
        self.role = role
        self.backup_announced = False
        self.takeover_since: float | None = None   # backup: the Pi's camera / ESP32 link reached us at
        self.takeover_from = ""
        self.last_device_at = float("-inf")         # backup: last telemetry / vision from the Pi's side
        self.bridge_live_at = -1e18                # backup: last status from a running bridge
        self.lens: str | None = None          # camera blocked: covered / dusty / frozen
        self._remind: dict[str, float] = {}
        self._last_fan_pct: float | None = None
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
        # time to danger: the house twin asked "what if it failed now?" (spg/agent/outlook.py)
        oc = cfg.agent.get("outlook") or {}
        self.twin = DangerTwin.from_config(cfg, zone, self.stress) if oc.get("enabled") else None
        self.outlook_period_s = float(oc.get("period_s", 60))
        self.outside: Callable[[float], float | None] | None = None   # the weather service's outside_now
        self.outlook: dict | None = None
        self._outlook_at = float("-inf")
        self.em = EventManager(cfg.alarms, cfg.agent["recovery"]["window_s"])
        # A vs C trial schedule. Until L3 (Step 11) it only labels the decisions.
        self.schedule = schedule or ModeScheduler.from_config(cfg.agent.get("comparison"))
        self.heartbeat_s = float(self.timing.get("edge_heartbeat_s", 10))
        self.tel: dict | None = None
        self.last_agent = self.last_hb = -1e18
        # Unknown until the bridge reports: assume unreachable, so SMS escalation starts early (safe side).
        self.cloud_ok = sim_clock
        self.bird_down = False     # an unacknowledged "fallen" alert: sent to the ESP32 in the heartbeat
        self.bird_open = False     # a "fallen" alert not acknowledged yet (bird_down while the bird is red)
        self.chick_on_lcd = False  # a chick message is on the LCD: taken off once no bird is red or on ack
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
            if msg.get("ts"):                     # not the last will of a stopped bridge
                self.bridge_live_at = time.time()

    def _handle(self, topic: str, msg: dict, now: float) -> None:
        if self.role == "backup" and topic in (self.t.telemetry(self.zone), self.t.vision(self.zone)):
            self.last_device_at = now
        if self.role == "backup" and self.takeover_since is None and topic in (self.t.telemetry(self.zone),
                                                                               self.t.vision(self.zone)):
            self.takeover_since = now
            self.takeover_from = "camera" if topic == self.t.vision(self.zone) else "ESP32 link"
            self.lcd("BACKUP SERVER ON", "Pi edge offline", REMIND_S / 2)
            self._remind["backup"] = now + REMIND_S
            self.last_hb = float("-inf")            # our heartbeat reaches the ESP32 at once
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
            text = a.get("detail", a["type"])
            left = self._minutes_left(a["type"])
            if left:
                text += f" {left}"
            self.em.activate(self.zone, a["type"], now, source="controller",
                             observed={k: tel.get(k) for k in ("t_air_c", "rh_pct", "fan_pct", "fan_rpm",
                                                               "mains_ok", "mode")},
                             cause=a["type"], text=text, onset=parse_iso(a["ts"]))
        else:
            self.em.clear(self.zone, a["type"], now)

    def _update_outlook(self, tel: dict, now: float) -> None:
        if self.twin is None or now - self._outlook_at < self.outlook_period_s:
            return
        self._outlook_at = now
        t_out, source = tel.get("t_out_c"), "probe"
        if t_out is None and self.outside is not None:
            try:
                t_out, source = self.outside(now), "forecast"
            except Exception:                      # a weather problem never stops the agent
                t_out = None
        try:
            out = self.twin.outlook(tel, t_out=t_out, source=source)
        except Exception as exc:                   # nor does a twin problem
            log.warning("outlook failed: %s", exc)
            out = None
        self.outlook = None if out is None else {"ts": iso(now), **out}

    def _minutes_left(self, alarm_type: str) -> str:
        """A real failure's alert says how long the birds have, from the last outlook (SIM model)."""
        scen = ALARM_SCENARIO.get(alarm_type)
        if not scen or not self.outlook:
            return ""
        c = next((c for c in self.outlook["cases"] if c["scenario"] == scen), None)
        if c is None:
            return ""
        if c["minutes"] is None:
            return f"House model: no danger for {self.outlook['horizon_min']:.0f} min."
        return f"House model: {c['kind']} stress in about {max(1, round(c['minutes']))} min if not fixed."

    def _on_vision(self, msg: dict, now: float) -> None:
        self._lens(msg.get("image_quality") or {}, now)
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
            if ha["type"] == "fallen":
                self.bird_open = True
            if ha["type"] in ("fallen", "isolated"):
                self.lcd("CHICK DOWN!" if ha["type"] == "fallen" else "CHICK ISOLATED", "see the app now", 10)
                self.chick_on_lcd = True
        # a bird is red in this report (the camera sends one as soon as that changes); a report with an
        # alert but no boxes counts as red
        red = any(d.get("hot") for d in msg.get("detections") or []) or bool(msg.get("health_alerts"))
        if red and self.bird_open and not self.bird_down:
            if not msg.get("health_alerts"):
                self.lcd("CHICK DOWN!", "see the app now", 10)   # red again (after a hand), still not acked
                self.chick_on_lcd = True
        self._set_bird_down(red and self.bird_open)
        if not red:
            self._clear_chick_lcd()        # the birds look normal again: the LCD's usual pages come back
        if msg.get("health_alerts"):
            self._flush_events(now)       # the push leaves now, not at the next loop

    def _set_bird_down(self, down: bool) -> None:
        """The heartbeat's chick-down flag (the ESP32's bird_down alarm, LCD page and SMS): sent at once."""
        if down != self.bird_down:
            self.bird_down, self.last_hb = down, float("-inf")

    def _clear_chick_lcd(self) -> None:
        if self.chick_on_lcd:
            self.chick_on_lcd = False
            self.lcd("", "", 0.0)          # a 0 s message ends the one on screen

    # ------------------------------------------------------------------ status LCD, camera, takeover
    def lcd(self, l1: str, l2: str = "", ttl_s: float = 8) -> None:
        """Ask the ESP32's status LCD to show two lines for ttl_s (over its usual pages)."""
        self.bus.publish(self.t.display(self.zone), {"l1": l1[:20], "l2": l2[:20], "ttl_s": ttl_s}, qos=1)

    def _reminders(self, now: float) -> None:
        """States that last are shown again every REMIND_S, for half of it: the usual pages show between."""
        due = []
        if self.lens:
            due.append(("lens", LENS_TEXT[self.lens][1], "no vision for now"))
        if self.role == "backup" and self.takeover_since is not None:
            due.append(("backup", "BACKUP SERVER ON", "Pi edge offline"))
        for key, l1, l2 in due:
            if now >= self._remind.get(key, 0):
                self._remind[key] = now + REMIND_S
                self.lcd(l1, l2, REMIND_S / 2)

    def _lens(self, q: dict, now: float) -> None:
        reason = q.get("reason") if not q.get("ok", True) else None
        reason = reason if reason in LENS_TEXT else None
        if reason == self.lens:
            return
        self.lens = reason
        if reason:
            self.em.activate(self.zone, "camera_blocked", now, source="vision", observed={"reason": reason},
                             cause=reason, text=f"Camera blocked, no vision for now ({LENS_TEXT[reason][0]}). "
                                                "Uncover or clean the lens.")
            self._remind.pop("lens", None)
            self._reminders(now)
        else:
            self.em.clear(self.zone, "camera_blocked", now)
            self.lcd("Camera sees again", "vision back", 6)
        self._flush_events(now)

    def _announce_takeover(self, now: float) -> None:
        """Backup server: the camera or the ESP32 link switched to us, so the Pi's edge is down. The push
        waits for the bridge the backup server starts on takeover (a notify before it subscribes is lost),
        at most 25 s."""
        if self.backup_announced or self.takeover_since is None:
            return
        if self.bridge_live_at < self.takeover_since and now - self.takeover_since < 25:
            return
        self.backup_announced = True
        self.em.activate(self.zone, "backup_in_charge", now, source="agent",
                         observed={"first_from": self.takeover_from},
                         cause="pi_edge_down",
                         text="The Pi's edge stopped answering. The backup server took over: it reads the camera, "
                              "drives the fan and sends the alerts. Check the Pi.")
        self._flush_events(now)

    def _pi_back(self, now: float) -> None:
        """Backup server: the camera and the ESP32 link went quiet here, so they are back on the Pi. The
        takeover alert returns to normal while our bridge still runs (the backup server stops it after
        --idle-s, 20 s): left active, the app would show "backup in charge" for good."""
        if self.takeover_since is None or now - self.last_device_at < PI_BACK_S:
            return
        if self.backup_announced:
            self.em.clear(self.zone, "backup_in_charge", now)
            self._flush_events(now)
        self.takeover_since, self.backup_announced = None, False
        self._remind.pop("backup", None)

    def _on_feedback(self, fb: dict, now: float) -> None:
        ev = self.em.feedback(fb["event_id"], fb["action"], fb.get("user", "farmer"), now, fb.get("comment"))
        if fb["action"] == "ack" and ev:
            if ev["source"] == "controller":
                self.bus.publish(self.t.alarm_ack(ev["zone"]),
                                 {"ts": iso(now), "zone": ev["zone"], "type": ev["type"],
                                  "user": fb.get("user", "farmer")}, qos=1)
            if ev["type"] == "health_alert":
                self.em.clear(ev["zone"], "health_alert", now, key=ev["key"])
                if (ev.get("diagnosis") or {}).get("cause") == "fallen":
                    self.bird_open = False
                    self._set_bird_down(False)                 # acked: no SMS
                self._clear_chick_lcd()                        # and the LCD's usual pages come back

    # ------------------------------------------------------------------ one step
    def step(self, now: float, *, agent_alive: bool = True) -> None:
        with self._lock:
            if now - self.last_hb >= self.heartbeat_s:
                self.last_hb = now
                self.bus.publish(self.t.heartbeat, {"ts": iso(now), "alive": True, "cloud_ok": self.cloud_ok,
                                                    "bird_down": self.bird_down,
                                                    "agent_level": self.agent.LEVEL.split("-")[0],
                                                    "role": self.role}, qos=1, retain=True)
            self._reminders(now)
            tel = self.tel
            if agent_alive and tel is not None and now - self.last_agent >= self.timing["agent_period_s"]:
                self.last_agent = now
                prev_stage = self.agent.stage
                dec, cmd = self.agent.step(tel, now)
                dec.update(self.schedule.label(now))
                snapshot = self.vision_ingest.snapshot(now)
                behaviour = self.l3.step(dec, cmd, tel, snapshot, self.agent, now)
                dec["why"] = explain(dec, self.agent, prev_stage)     # read-only: the app's "Why?"
                self._update_outlook(tel, now)
                if self.outlook is not None:
                    dec["outlook"] = self.outlook
                self.bus.publish(self.t.decision(self.zone), dec)
                self._last_fan_pct, prev_fan = dec.get("fan_pct"), self._last_fan_pct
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
                    self.lcd(f"Fan {prev_fan:.0f}% > {dec['fan_pct']:.0f}%" if prev_fan is not None
                             else f"Fan {dec['fan_pct']:.0f}%", _reason_words(dec), 8)
                    self.em.add_action_all(self.zone, now, f"fan stage {dec['stage']} ({dec['fan_pct']:.0f} %)",
                                           ",".join(dec["reasons"]), CLIMATE_EVENT_TYPES)
                    if self.huddle.active:
                        self.em.add_action(self.zone, "health_alert", now,
                                           f"fan stage {dec['stage']} ({dec['fan_pct']:.0f} %)",
                                           ",".join(dec["reasons"]), key=FLOCK_KEY)
            if self.role == "backup":
                self._announce_takeover(now)
                self._pi_back(now)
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
    ap.add_argument("--role", choices=("pi", "backup"), default="pi",
                    help="backup: the backup server, which tells the farmer when the camera / ESP32 link reach it")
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
                     vision_any_count=a.vision_any_count, role=a.role)
    if a.role == "backup":
        print("BACKUP SERVER: waiting for the camera / ESP32 link to switch here", flush=True)
    wcfg = cfg.farm.get("weather") or {}
    if not a.sim_clock and not a.no_weather and wcfg.get("enabled"):
        from ..weather import WeatherService

        ws = WeatherService(bus, cfg.farm["farm_id"], wcfg, a.zone, cache_path=a.weather_cache)
        threading.Thread(target=ws.run_forever, name="weather", daemon=True).start()
        rt.outside = ws.outside_now        # the time-to-danger twin: outside air from the forecast
    if a.sim_clock:
        threading.Event().wait()      # everything happens in the clock handler
    else:
        rt.run_forever()


if __name__ == "__main__":
    main()
