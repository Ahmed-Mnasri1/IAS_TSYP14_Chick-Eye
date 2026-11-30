"""The farm side of the app's end-to-end test (`npm run test:app` in firebase/). Not collected by pytest.

Runs in real time, with production timings: the edge runtime, the simulated house and ESP32, and the
real bridge on the Firestore emulator. The app test drives it over HTTP and it writes the KPIs:
    /farm_cut, /farm_restore    the farm loses the internet (the bridge cannot reach Firestore)
    /phone_cut, /phone_restore  the app loses the connection (a TCP proxy in front of Firestore)
    /fan_fail, /fan_fix         the fan breaks
    /mark?name=&t=              a moment seen by the app (ms, same PC clock)
    /finish                     write the report and stop
"""
from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from google.auth.credentials import AnonymousCredentials
from google.cloud import firestore

from bridge.cloud import FirestoreCloud, LogMessenger
from bridge.firebase_bridge import FirebaseBridge
from bridge.outbox import CloudUnavailable, Outbox
from spg.config import Config
from spg.runtime.bus import LocalBroker
from spg.runtime.edge_main import EdgeRuntime
from spg.runtime.esp32_sim_main import SimWorld
from spg.runtime.topics import Topics
from spg.timeutil import iso, parse_iso

PROJECT = "demo-spg"
FARM = "zaghouan-01"
AUTH = os.environ.get("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
HTTP_PORT = 8099
PROXY_PORT = 18085
REPORT = Path(__file__).resolve().parents[2] / "app" / "build" / "e2e_kpis.json"


def sign_up(email: str, password: str) -> str:
    url = f"http://{AUTH}/identitytoolkit.googleapis.com/v1/accounts:signUp?key=demo"
    body = json.dumps({"email": email, "password": password, "returnSecureToken": True}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)["localId"]


class TcpProxy:
    """Lets the test take the network away from the app without touching the app."""

    def __init__(self, listen: int, target: tuple[str, int]):
        self.target, self.cut = target, False
        self._conns: set[socket.socket] = set()
        self._lock = threading.Lock()
        self.server = socket.create_server(("127.0.0.1", listen))
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        while True:
            client, _ = self.server.accept()
            if self.cut:
                client.close()
                continue
            upstream = socket.create_connection(self.target)
            with self._lock:
                self._conns |= {client, upstream}
            threading.Thread(target=self._pump, args=(client, upstream), daemon=True).start()
            threading.Thread(target=self._pump, args=(upstream, client), daemon=True).start()

    def _pump(self, a: socket.socket, b: socket.socket) -> None:
        try:
            while data := a.recv(65536):
                b.sendall(data)
        except OSError:
            pass
        for s in (a, b):
            try:
                s.close()
            except OSError:
                pass

    def set_cut(self, cut: bool) -> None:
        self.cut = cut
        if cut:
            with self._lock:
                conns, self._conns = self._conns, set()
            for s in conns:
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                s.close()


class CuttableCloud:
    """The real Firestore client, with an internet cut in front of it."""

    def __init__(self, inner: FirestoreCloud):
        self.inner, self.down = inner, False

    def _check(self) -> None:
        if self.down:
            raise CloudUnavailable("rig: internet cut")

    def set_doc(self, path, doc):
        self._check()
        self.inner.set_doc(path, doc)

    def update_doc(self, path, fields):
        self._check()
        self.inner.update_doc(path, fields)

    def member_role(self, farm, uid):
        self._check()
        return self.inner.member_role(farm, uid)

    def member_tokens(self, farm):
        self._check()
        return self.inner.member_tokens(farm)


class Rig:
    def __init__(self):
        self.done = threading.Event()
        self.db = firestore.Client(project=PROJECT, credentials=AnonymousCredentials())
        uid_farmer = sign_up("farmer@spg.test", "farmer-pass-1")
        uid_team = sign_up("team@spg.test", "team-pass-1")
        self.db.document(f"farms/{FARM}").set({"name": "E2E", "members": {uid_farmer: "farmer", uid_team: "team"}})

        cfg = Config.load()
        # For a jury rehearsal, mirror each new telemetry sample to the local emulator.
        if os.environ.get("SPG_JURY_LIVE") == "1":
            cfg.farm["cloud"]["state_period_s"] = cfg.farm["timing"]["telemetry_period_s"]
        now = time.time()
        scenario = {
            "name": "app_e2e", "start": iso(now), "duration_h": 2, "seed": 1,
            "placement_date": (date.today() - timedelta(days=8)).isoformat(),
            "weather": {"t_mean": 25.0, "t_amp": 1.0, "rh_mean": 60.0, "rh_amp": 5.0, "t_peak_hour": 15},
            "faults": [],
            # the simulated farmer must never answer: the real app does
            "farmer": {"ack_after_s": None, "delivery_latency_s": 1e9},
        }
        broker = LocalBroker()
        self.edge = EdgeRuntime(broker.client("edge"), cfg, 1, sim_clock=True)
        self.world = SimWorld(scenario, cfg, broker.client("esp32-z1"), broker.client("sim"))
        self.sim = self.world.sim
        self.cloud = CuttableCloud(FirestoreCloud(self.db))
        self.bridge = FirebaseBridge(broker.client("bridge"), self.cloud, LogMessenger(), Outbox(), cfg)
        self.watch = self.cloud.inner.watch_commands(FARM, self.bridge.handle_command)
        self.proxy = TcpProxy(PROXY_PORT, ("127.0.0.1", 8085))

        self.marks: dict[str, float] = {}
        self.notified: dict[str, float] = {}
        broker.client("rig").subscribe(Topics(cfg.farm["farm_id"]).notify, self._on_notify)
        threading.Thread(target=self._run_world, daemon=True).start()
        threading.Thread(target=self._run_bridge, daemon=True).start()

    def _on_notify(self, _topic: str, n: dict) -> None:
        wall = time.time()
        for eid in n.get("event_ids", []):
            self.notified.setdefault(eid, wall)

    def _run_world(self) -> None:
        start, dt = self.sim.start, float(self.sim.timing["controller_tick_s"])
        for i, _ in enumerate(self.world.steps()):
            if self.done.is_set():
                return
            time.sleep(max(0.0, start + (i + 1) * dt - time.time()))

    def _run_bridge(self) -> None:
        while not self.done.is_set():
            self.bridge.step()
            time.sleep(1.0)

    def _run_h(self) -> float:
        return (time.time() - self.sim.start) / 3600.0

    def _fault(self, kind: str) -> dict:
        f = {"kind": kind, "at_h": self._run_h()}
        self.sim.faults.append(f)
        return f

    def handle(self, cmd: str, q: dict) -> dict:
        wall = time.time()
        if cmd == "mark":
            self.marks[q["name"][0]] = float(q["t"][0]) / 1000.0
        elif cmd == "farm_cut":
            self.marks["farm_cut"] = wall
            self.cloud.down = True
            self._net = self._fault("internet_down")
        elif cmd == "farm_restore":
            self.marks["farm_restore"] = wall
            self._net["until_h"] = self._run_h()
            self.cloud.down = False
        elif cmd == "phone_cut":
            self.marks["phone_cut"] = wall
            self.proxy.set_cut(True)
        elif cmd == "phone_restore":
            self.marks["phone_restore"] = wall
            self.proxy.set_cut(False)
        elif cmd == "fan_fail":
            self.marks["fan_fail"] = wall
            self._fan = self._fault("fan_failure")
        elif cmd == "fan_fix":
            self._fan["until_h"] = self._run_h()
        elif cmd == "finish":
            self.report()
            self.done.set()
        else:
            raise KeyError(cmd)
        return {"ok": True}

    def report(self) -> None:
        m = self.marks
        cut, back = m["farm_cut"], m["farm_restore"]
        during = [t for t in self.world.r.telemetry if cut <= parse_iso(t["ts"]) <= back]
        alerts = [e.to_dict() for e in self.db.collection(f"farms/{FARM}/events").stream()]
        fan = next(e for e in alerts if e["type"] == "fan_stopped")
        def span(a, b):
            return round(m[b] - m[a], 2)
        report = {
            "measured_on": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "alert_to_app": {
                "edge_notify_to_app_screen_s": round(m["alert_seen"] - self.notified[fan["id"]], 2),
                "alerted_at": fan["alerted_at"], "delivered_at": fan["delivered_at"],
                "delivered_minus_alerted_s": parse_iso(fan["delivered_at"]) - parse_iso(fan["alerted_at"]),
                "fan_fault_to_app_screen_s": span("fan_fail", "alert_seen"),
                "acked_at": fan["acked_at"], "state": fan["state"],
            },
            "manual_then_auto": {
                "manual_tap_to_applied_s": span("manual_tap", "manual_applied"),
                "auto_tap_to_app_shows_auto_s": span("auto_tap", "auto_applied"),
            },
            "network_cut": {
                "cut_duration_s": round(back - cut, 1),
                "telemetry_samples": len(during),
                "fan_running_all_samples": all(t["fan_running"] for t in during),
                "fan_pct_min": min(t["fan_pct"] for t in during),
                "fan_pct_max": max(t["fan_pct"] for t in during),
                "modes": sorted({t["mode"] for t in during}),
                "cut_to_app_banner_s": span("farm_cut", "farm_banner"),
                "restore_to_banner_gone_s": span("farm_restore", "farm_banner_gone"),
            },
        }
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, indent=2))
        print(json.dumps(report, indent=2), flush=True)


def serve(rig: Rig) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            u = urlparse(self.path)
            try:
                body, code = rig.handle(u.path.strip("/"), parse_qs(u.query)), 200
            except Exception as exc:  # the test prints this
                body, code = {"error": repr(exc)}, 500
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", HTTP_PORT), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("RIG READY", flush=True)
    rig.done.wait()
    rig.watch.unsubscribe()
    time.sleep(0.5)                # lets the /finish answer leave


if __name__ == "__main__":
    if not os.environ.get("FIRESTORE_EMULATOR_HOST"):
        sys.exit("needs the Firestore emulator: run `npm run test:app` in firebase/")
    serve(Rig())
