"""The farm side of the video's live run (tools/video). Started by record_live.mjs; not a test.

Runs, over a real Mosquitto broker (the edge runtime `spg.runtime.edge_main --sim-clock` runs in its own
process and answers the clock):
  * the simulated world (house physics, the ESP32 safety controller, the camera's flock, faults) from
    `edge/spg/runtime/esp32_sim_main.SimWorld`, paced on the wall clock by a speed schedule;
  * the real Firebase bridge (`backend/bridge`) on the Firestore emulator, on the farm's simulated clock;
  * a recorder: every MQTT message the `edge` user may read (the ACL decides), every world state
    (one per controller tick) and every SMS the ESP32 hands to the phone gateway (simulated: no real SMS).

The farmer is NOT simulated: only the real app (driven by Playwright) acknowledges alerts.

Small HTTP API for the browser script (127.0.0.1:8098):
    /status   {"sim": epoch s, "run_h", "wall", "done"}
    /finish   stop

Clocks. The farm runs on simulated time, the emulator stamps the app's commands with wall time
(`created_at: serverTimestamp()`). The bridge is given the simulated clock, and each command's
`created_at` is moved onto it by the wall delay it already has, so the bridge's 60 s expiry still applies.
The browser's clock is set to the simulated time by the Playwright script.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "edge"), str(ROOT / "backend")]

import yaml  # noqa: E402
from google.auth.credentials import AnonymousCredentials  # noqa: E402
from google.cloud import firestore  # noqa: E402

from bridge.cloud import FirestoreCloud, LogMessenger  # noqa: E402
from bridge.firebase_bridge import FirebaseBridge  # noqa: E402
from bridge.outbox import Outbox  # noqa: E402
from spg.config import Config  # noqa: E402
from spg.runtime.bus import MqttBus  # noqa: E402
from spg.runtime.esp32_sim_main import SimWorld  # noqa: E402
from spg.runtime.topics import Topics  # noqa: E402
from spg.timeutil import iso, parse_iso  # noqa: E402
from spg.weather import WeatherService  # noqa: E402

PROJECT = "demo-spg"
FARM = "zaghouan-01"
FARMER = ("farmer@spg.test", "farmer-pass-1")
TEAM = ("team@spg.test", "team-pass-1")


def sign_up(auth_host: str, email: str, password: str) -> str:
    url = f"http://{auth_host}/identitytoolkit.googleapis.com/v1/accounts:signUp?key=demo"
    body = json.dumps({"email": email, "password": password, "returnSecureToken": True}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)["localId"]


class Pacer:
    """Wall seconds for each simulated second: a piecewise speed schedule, in hours since the start."""

    def __init__(self, segments: list[dict], default_speed: float):
        self.segments, self.default = sorted(segments, key=lambda s: s["from_h"]), default_speed

    def speed(self, run_h: float) -> float:
        for s in self.segments:
            if s["from_h"] <= run_h < s["to_h"]:
                return s["speed"]
        return self.default


class JsonlWriter:
    def __init__(self, path: Path):
        self.f = open(path, "w", encoding="utf-8")
        self.lock = threading.Lock()

    def write(self, rec: dict) -> None:
        with self.lock:
            self.f.write(json.dumps(rec, separators=(",", ":")) + "\n")

    def close(self) -> None:
        with self.lock:
            self.f.close()


class LiveRun:
    def __init__(self, a):
        self.a = a
        self.out = Path(a.out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.done = threading.Event()
        self.now = None                      # current simulated instant (epoch s)
        self.run_h = 0.0

        scenario = yaml.safe_load(Path(a.scenario).read_text(encoding="utf-8"))
        video = scenario.pop("video", {})
        # the real app answers, never the simulated farmer
        scenario["farmer"] = {"ack_after_s": None, "delivery_latency_s": 1e9}
        self.pacer = Pacer(video.get("pace", []), float(video.get("default_speed", 200.0)))
        (self.out / "scenario.json").write_text(json.dumps(scenario, indent=1), encoding="utf-8")

        cfg = Config.load()
        self.t = Topics(cfg.farm["farm_id"])
        pw = a.password
        host, port = "127.0.0.1", a.mqtt_port
        esp = MqttBus("spg-esp32-z1", host, port, "esp32-z1", pw, sync=True, will=(self.t.status(1), {"online": False}))
        world = MqttBus("spg-sim-world", host, port, "sim", pw, sync=True)
        self.world = SimWorld(scenario, cfg, esp, world, ack_timeout_s=30.0)
        self.sim = self.world.sim

        # Firebase: two members, as on the real project (one farmer, one team member)
        self.db = firestore.Client(project=PROJECT, credentials=AnonymousCredentials())
        uid_f = sign_up(a.auth_host, *FARMER)
        uid_t = sign_up(a.auth_host, *TEAM)
        self.db.document(f"farms/{FARM}").set({"name": "Pilot pen", "members": {uid_f: "farmer", uid_t: "team"}})

        bridge_bus = MqttBus("spg-bridge", host, port, "bridge", pw, will=(self.t.bridge_status, {"ts": None, "cloud_ok": False}))
        lan = None
        if a.camera_lan_url and os.environ.get("SPG_CAMERA_TOKEN"):
            lan = {"base_url": a.camera_lan_url.rstrip("/"), "camera_token": os.environ["SPG_CAMERA_TOKEN"]}
        self.bridge = FirebaseBridge(bridge_bus, FirestoreCloud(self.db), LogMessenger(), Outbox(str(self.out / "outbox.sqlite")),
                                     cfg, 1, clock=self.sim_clock, edge_lan=lan)
        self.watch = FirestoreCloud(self.db).watch_commands(FARM, self._on_command)

        # recorder: what the edge box can read, plus the world
        self.mqtt_log = JsonlWriter(self.out / "mqtt.jsonl")
        self.state_log = JsonlWriter(self.out / "states.jsonl")
        self.cmd_log = JsonlWriter(self.out / "app_commands.jsonl")
        rec = MqttBus("spg-video-recorder", host, port, "edge", pw)
        rec.subscribe(f"{self.t.root}/#", self._on_mqtt)
        self._vision = None
        observe = self.sim.flock.observe

        def observe_and_keep(now, e, dt):
            msg = observe(now, e, dt)
            self._vision = msg
            return msg
        self.sim.flock.observe = observe_and_keep

        # Weather warning: the edge's real WeatherService (spg/weather.py), stepped on the farm clock. The edge
        # runtime turns it off with --sim-clock (it would call Open-Meteo on the wall clock), so it runs here.
        # SIMULATED forecast, no internet call: the scenario's `video_weather` gives tomorrow's min/max.
        self.weather = None
        wv = video.get("weather")
        if wv:
            day0 = datetime.fromtimestamp(parse_iso(scenario["start"]) + 3600, timezone.utc).date()
            days = [day0.fromordinal(day0.toordinal() + k).isoformat() for k in range(3)]
            raw = {"utc_offset_seconds": 3600, "daily": {
                "time": days, "temperature_2m_min": [wv["today_min_c"], wv["tomorrow_min_c"], wv["tomorrow_min_c"]],
                "temperature_2m_max": [wv["today_max_c"], wv["tomorrow_max_c"], wv["tomorrow_max_c"]]}}
            wbus = MqttBus("spg-edge-weather", host, port, "edge", pw, sync=True)
            self.weather = WeatherService(wbus, cfg.farm["farm_id"], cfg.farm["weather"], 1, fetch=lambda _lat, _lon: raw)

    # ------------------------------------------------------------------ clocks
    def sim_clock(self) -> float:
        return self.now if self.now is not None else self.sim.start

    def _on_command(self, cmd_id: str, d: dict) -> None:
        wall = time.time()
        created = d.get("created_at")
        lag = 0.0
        if created is not None and hasattr(created, "timestamp"):
            lag = max(0.0, wall - created.timestamp())
        d = {**d, "created_at": iso(self.sim_clock() - lag)}
        self.cmd_log.write({"wall": wall, "sim": self.sim_clock(), "id": cmd_id,
                            **{k: v for k, v in d.items() if k in ("type", "action", "event_id", "mode", "fan_pct")}})
        self.bridge.handle_command(cmd_id, d)

    def _on_mqtt(self, topic: str, msg: dict) -> None:
        if topic.endswith("/sim/clock"):
            return
        self.mqtt_log.write({"wall": time.time(), "sim": self.sim_clock(), "topic": topic, "msg": msg})

    # ------------------------------------------------------------------ loops
    def run_world(self) -> None:
        s, r = self.sim, self.world.r
        wall0 = time.time() + 1.0
        wall_target = wall0
        n_sms = 0
        dt = float(s.timing["controller_tick_s"])
        for run_h in self.world.steps():
            self.run_h = run_h
            self.now = self.world.now
            if self.weather is not None:
                self.weather.step(self.now)
            h = s.house
            tel = self.world.r.telemetry[-1] if self.world.r.telemetry else {}
            new_sms = r.sms[n_sms:]
            n_sms = len(r.sms)
            v = self._vision or {}
            self.state_log.write({
                "wall": time.time(), "sim": self.now, "run_h": round(run_h, 5),
                "t_house": round(h.t, 3), "rh_house": round(h.rh, 2), "t_out": round(s.t_out, 2),
                "fan_speed": round(h.fan_speed, 4), "fan_cmd_pct": s.fan.cmd_pct, "fan_failed": s.flags["fan_failure"],
                "heater_on": h.heater_on,
                "battery_v": None if s.battery is None else round(s.battery.read_v(), 3),
                "tel_ts": tel.get("ts"), "t_air_c": tel.get("t_air_c"), "rh_pct": tel.get("rh_pct"),
                "fan_pct": tel.get("fan_pct"), "fan_rpm": tel.get("fan_rpm"), "band_c": tel.get("band_c"),
                "target_c": tel.get("target_c"), "mode": tel.get("mode"), "alarms": tel.get("active_alarms"),
                "tel_battery_v": tel.get("battery_v"),
                "vision": {"ts": v.get("ts"), "detections": v.get("detections"), "frame_wh": v.get("frame_wh"),
                           "activity": v.get("activity"), "bird_count": v.get("bird_count")} if v else None,
                "sms": new_sms,
            })
            wall_target += dt / self.pacer.speed(run_h)
            delay = wall_target - time.time()
            if delay > 0:
                time.sleep(delay)
            elif delay < -2.0:                     # far behind: do not try to catch up in a burst
                wall_target = time.time()
            if self.done.is_set():
                break
        self.done.set()

    def run_bridge(self) -> None:
        while not self.done.is_set():
            try:
                self.bridge.step()
            except Exception as exc:          # keep recording; the log says what happened
                print(f"bridge step: {exc!r}", flush=True)
            time.sleep(0.05)

    def status(self) -> dict:
        return {"sim": self.sim_clock(), "sim_iso": iso(self.sim_clock()), "run_h": self.run_h,
                "wall": time.time(), "done": self.done.is_set()}


def serve(run: LiveRun, port: int) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlparse(self.path).path.strip("/")
            if path == "finish":
                run.done.set()
            body = json.dumps(run.status()).encode()
            self.send_response(200)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario")
    ap.add_argument("--out", required=True)
    ap.add_argument("--mqtt-port", type=int, default=1886)
    ap.add_argument("--password", required=True, help="the throw-away password of every MQTT user of the run")
    ap.add_argument("--auth-host", default=os.environ.get("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099"))
    ap.add_argument("--http-port", type=int, default=8098)
    ap.add_argument("--camera-lan-url", default=None)
    ap.add_argument("--start-delay", type=float, default=0.0, help="s to hold the clock at the start (app sign-in)")
    a = ap.parse_args()
    if not os.environ.get("FIRESTORE_EMULATOR_HOST"):
        sys.exit("needs the Firestore emulator (FIRESTORE_EMULATOR_HOST)")
    run = LiveRun(a)
    serve(run, a.http_port)
    threading.Thread(target=run.run_bridge, daemon=True).start()
    print("LIVE READY", flush=True)
    # hold at the first instant until the browser has signed in (it calls /status?go=1 ... or the delay ends)
    time.sleep(a.start_delay)
    print("LIVE START", flush=True)
    t0 = time.time()
    run.run_world()
    print(f"LIVE DONE in {time.time() - t0:.0f} s", flush=True)
    time.sleep(2.0)
    run.watch.unsubscribe()
    for w in (run.mqtt_log, run.state_log, run.cmd_log):
        w.close()
    (Path(a.out) / "sms.json").write_text(json.dumps(run.world.r.sms, indent=1), encoding="utf-8")
    os._exit(0)


if __name__ == "__main__":
    main()
