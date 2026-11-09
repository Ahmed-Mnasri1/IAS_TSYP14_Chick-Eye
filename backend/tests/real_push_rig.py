"""Measures the real alert -> phone push on the REAL Firebase project. Not collected by pytest.

The edge logic, the simulated house and the real bridge run in real time here and send real FCM to
the phone on USB. The moment the phone posts the notification comes from its own `notification_enqueue`
log, read over adb, and is timed on the PC's clock, so no clock offset is involved.

Writes simulated state and fan alerts to the real farm document, and pushes to every token of its
members: `--check` first.
    python -m tests.real_push_rig --check
    python -m tests.real_push_rig --serial <adb id> --trials 10
Odd trials kill the app's process first, so that Google Play services has to start it again.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import firebase_admin
from firebase_admin import credentials, firestore as admin_firestore

from bridge.cloud import FcmMessenger, FirestoreCloud
from bridge.firebase_bridge import FirebaseBridge
from bridge.outbox import Outbox
from spg.config import Config
from spg.runtime.bus import LocalBroker
from spg.runtime.edge_main import EdgeRuntime
from spg.runtime.esp32_sim_main import SimWorld
from spg.runtime.topics import Topics
from spg.timeutil import iso

ROOT = Path(__file__).resolve().parents[2]
KEY = ROOT / "secrets" / "firebase-key.json"
REPORT = ROOT / "app" / "build" / "real_push_kpis.json"
ADB = os.environ.get("ADB", r"C:\Android\Sdk\platform-tools\adb.exe")
PACKAGE = "tn.tsyp.spg_guardian"
FARM = "zaghouan-01"


def connect(project: str):
    if os.environ.get("FIRESTORE_EMULATOR_HOST"):
        sys.exit("this rig is for the real project: unset FIRESTORE_EMULATOR_HOST")
    app = firebase_admin.initialize_app(credentials.Certificate(str(KEY)), {"projectId": project})
    return app, admin_firestore.client(app)


def check(db) -> int:
    """Prints roles and token counts only: never a UID or a token. Returns the number of tokens."""
    members = (db.document(f"farms/{FARM}").get().to_dict() or {}).get("members", {})
    all_tokens: set[str] = set()
    for n, (uid, role) in enumerate(sorted(members.items()), 1):
        tokens = (db.document(f"users/{uid}").get().to_dict() or {}).get("fcm_tokens", [])
        all_tokens |= set(tokens)
        print(f"member {n}: role={role} tokens={len(tokens)}", flush=True)
    print(f"distinct tokens: {len(all_tokens)}", flush=True)
    return len(all_tokens)


class TimedMessenger:
    def __init__(self, inner: FcmMessenger):
        self.inner, self.sent = inner, []

    def send(self, tokens, title, body, data):
        start = time.time()
        success = self.inner.send(tokens, title, body, data)
        self.sent.append({"start": start, "end": time.time(), "title": title, "success": success, "tokens": len(tokens)})
        return success


class Phone:
    def __init__(self, serial: str):
        self.serial, self.posts = serial, []
        self.proc = subprocess.Popen([ADB, "-s", serial, "logcat", "-b", "events", "-v", "epoch", "-T", "1"],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1,
                                     errors="replace")
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        for line in self.proc.stdout:
            if "notification_enqueue" in line and PACKAGE in line:
                self.posts.append({"pc": time.time(), "phone": float(line.split()[0])})

    def shell(self, *args: str) -> str:
        return subprocess.run([ADB, "-s", self.serial, "shell", *args], capture_output=True, text=True, timeout=30).stdout.strip()

    def app_running(self) -> bool:
        return bool(self.shell("pidof", PACKAGE))

    def to_background(self) -> None:
        self.shell("input", "keyevent", "KEYCODE_HOME")
        time.sleep(2)
        self.shell("input", "keyevent", "KEYCODE_SLEEP")

    def kill_app(self) -> None:
        self.shell("am", "kill", PACKAGE)    # unlike force-stop, this leaves the app able to receive FCM
        time.sleep(1)

    def network(self) -> str:
        out = self.shell("dumpsys", "connectivity")
        for line in out.splitlines():
            if "NetworkAgentInfo{" in line and "CONNECTED" in line:
                return "wifi" if "WIFI" in line else "mobile" if "MOBILE" in line else "other"
        return "unknown"


class Rig:
    def __init__(self, app, db, phone: Phone):
        self.phone, self.done = phone, threading.Event()
        cfg = Config.load()
        cfg.alarms["flood"]["reopen_within_s"] = 0   # each trial must be a new alert, not the reopened one
        now = time.time()
        scenario = {
            "name": "real_push", "start": iso(now), "duration_h": 3, "seed": 1,
            "placement_date": (date.today() - timedelta(days=8)).isoformat(),
            "weather": {"t_mean": 25.0, "t_amp": 1.0, "rh_mean": 60.0, "rh_amp": 5.0, "t_peak_hour": 15},
            "faults": [],
            "farmer": {"ack_after_s": None, "delivery_latency_s": 1e9},
        }
        broker = LocalBroker()
        self.edge = EdgeRuntime(broker.client("edge"), cfg, 1, sim_clock=True)
        self.world = SimWorld(scenario, cfg, broker.client("esp32-z1"), broker.client("sim"))
        self.sim = self.world.sim
        self.messenger = TimedMessenger(FcmMessenger(app))
        self.bridge = FirebaseBridge(broker.client("bridge"), FirestoreCloud(db), self.messenger, Outbox(), cfg)
        self.notes: list[dict] = []
        broker.client("rig").subscribe(Topics(cfg.farm["farm_id"]).notify, self._on_notify)
        threading.Thread(target=self._run_world, daemon=True).start()
        threading.Thread(target=self._run_bridge, daemon=True).start()

    def _on_notify(self, _topic: str, n: dict) -> None:
        self.notes.append({"wall": time.time(), "title": n.get("title", "")})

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

    def _fan_alarm_active(self) -> bool:
        tel = self.world.r.telemetry
        return bool(tel) and "fan_stopped" in tel[-1].get("active_alarms", [])

    @staticmethod
    def _wait(ok, timeout: float):
        end = time.time() + timeout
        while time.time() < end:
            v = ok()
            if v:
                return v
            time.sleep(0.05)
        return None

    def trial(self, n: int, killed: bool) -> dict:
        if killed:
            self.phone.kill_app()
        running = self.phone.app_running()
        t0 = time.time()
        fault = {"kind": "fan_failure", "at_h": self._run_h()}
        self.sim.faults.append(fault)
        note = self._wait(lambda: next((x for x in self.notes if x["wall"] >= t0 and "fan stopped" in x["title"]), None), 150)
        result = {"trial": n, "state": "background" if running else "process stopped", "app_running_before": running}
        if note:
            send = self._wait(lambda: next((s for s in self.messenger.sent if s["start"] >= note["wall"] and "fan stopped" in s["title"]), None), 30)
            post = self._wait(lambda: next((p for p in self.phone.posts if p["pc"] >= note["wall"]), None), 180)
            neighbours = [x["title"] for x in self.notes if x is not note and abs(x["wall"] - note["wall"]) < 60]
            result.update({
                "fault_to_alert_s": round(note["wall"] - t0, 2),
                "fcm_accepted": send["success"] if send else None,
                "alert_to_fcm_accepted_s": round(send["end"] - note["wall"], 3) if send else None,
                "fcm_accepted_to_phone_s": round(post["pc"] - send["end"], 3) if post and send else None,
                "alert_to_phone_s": round(post["pc"] - note["wall"], 3) if post else None,
                "pc_minus_phone_clock_s": round(post["pc"] - post["phone"], 3) if post else None,
                "other_pushes_within_60s": neighbours,
            })
        else:
            result["error"] = "no fan alert from the edge"
        fault["until_h"] = self._run_h()
        if self._wait(lambda: not self._fan_alarm_active(), 180) is None:
            result["warning"] = "fan alarm did not clear"
        print(json.dumps(result), flush=True)
        time.sleep(20)
        return result


def summary(rows: list[dict]) -> dict:
    vals = [r["alert_to_phone_s"] for r in rows if r.get("alert_to_phone_s") is not None]
    out = {"trials": len(rows), "received": len(vals)}
    if vals:
        out |= {"min_s": min(vals), "median_s": round(statistics.median(vals), 3), "max_s": max(vals)}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--serial")
    ap.add_argument("--trials", type=int, default=10)
    a = ap.parse_args()
    project = Config.load().farm["cloud"]["project_id"]
    app, db = connect(project)
    tokens = check(db)
    if a.check:
        return
    if not a.serial or tokens != 1:
        sys.exit("needs --serial, and exactly one registered token, so that only this phone gets the test alerts")
    phone = Phone(a.serial)
    phone.to_background()
    net = phone.network()
    rig = Rig(app, db, phone)
    print(f"RIG READY network={net}", flush=True)
    time.sleep(60)                        # the edge and the flock model settle: no start-up alarm in a trial
    rows = [rig.trial(i + 1, killed=i % 2 == 1) for i in range(a.trials)]
    rig.done.set()
    phone.proc.kill()
    report = {
        "measured_on": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "network": net, "usb_connected_so_no_doze": True, "rows": rows,
        "background": summary([r for r in rows if r["state"] == "background"]),
        "process_stopped": summary([r for r in rows if r["state"] == "process stopped"]),
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2))
    print(json.dumps({k: report[k] for k in ("network", "background", "process_stopped")}, indent=2), flush=True)


if __name__ == "__main__":
    main()
