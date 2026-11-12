"""A simulated farm, live on the REAL Firebase project, for checking the app by hand. Not collected by pytest.

The edge logic, the simulated house and ESP32, and the real bridge run in real time with production
timings, as in `app_e2e_rig.py`, but against `smart-poultry-guardian` with real FCM pushes. Commands
from the app (manual fan, back to automatic, acknowledge, confirm or false alarm) go through the real
rules and the real bridge. The simulated farmer never answers: you do, on the phone.

Writes simulated state, history and events to the real farm document, and pushes alerts to every
token of its members.
    cd backend
    ../edge/.venv/Scripts/python -m tests.live_farm_rig --check     # members and token counts only
    ../edge/.venv/Scripts/python -m tests.live_farm_rig             # runs until you type quit

Commands, typed in this window:
    break   the fan stops (fan_stopped alert after ~20 s, then a push)
    fix     the fan turns again
    status  one line now (it also prints one every minute)
    quit    stop the farm (the app shows "offline" after 180 s)
"""
from __future__ import annotations

import argparse
import threading
import time
from datetime import date, datetime, timedelta

from bridge.cloud import FcmMessenger, FirestoreCloud
from bridge.firebase_bridge import FirebaseBridge
from bridge.outbox import Outbox
from spg.config import Config
from spg.runtime.bus import LocalBroker
from spg.runtime.edge_main import EdgeRuntime
from spg.runtime.esp32_sim_main import SimWorld
from spg.runtime.topics import Topics
from spg.timeutil import iso
from tests.real_push_rig import FARM, check, connect

WEATHER = {
    "mild": {"t_mean": 25.0, "t_amp": 1.0, "rh_mean": 60.0, "rh_amp": 5.0, "t_peak_hour": 15},
    "hot": {"t_mean": 33.0, "t_amp": 3.0, "rh_mean": 55.0, "rh_amp": 10.0, "t_peak_hour": 15},
}


def hhmm() -> str:
    return datetime.now().strftime("%H:%M:%S")


class LiveFarm:
    def __init__(self, app, db, hours: float, weather: str, age_days: int):
        self.done = threading.Event()
        cfg = Config.load()
        scenario = {
            "name": "live_farm", "start": iso(time.time()), "duration_h": hours, "seed": 7,
            "placement_date": (date.today() - timedelta(days=age_days)).isoformat(),
            "weather": WEATHER[weather],
            "faults": [],
            "farmer": {"ack_after_s": None, "delivery_latency_s": 1e9},   # the real farmer answers
        }
        broker = LocalBroker()
        self.edge = EdgeRuntime(broker.client("edge"), cfg, 1, sim_clock=True)
        self.world = SimWorld(scenario, cfg, broker.client("esp32-z1"), broker.client("sim"))
        self.sim = self.world.sim
        self.bridge = FirebaseBridge(broker.client("bridge"), FirestoreCloud(db), FcmMessenger(app), Outbox(), cfg)
        self.watch = FirestoreCloud(db).watch_commands(FARM, self.bridge.handle_command)
        self.fan_fault: dict | None = None
        self._sms_seen = 0
        t = Topics(cfg.farm["farm_id"])
        rig = broker.client("rig")
        rig.subscribe(t.notify, lambda _t, n: print(f"{hhmm()} PUSH sent: {n.get('title', '')}", flush=True))
        rig.subscribe(t.cmd_manual(1), lambda _t, c: print(f"{hhmm()} COMMAND from the app: {c.get('mode')} "
                                                           f"{c.get('fan_pct', '')}", flush=True))
        # ack, confirm or false alarm on an event (only the farmer's ack is accepted by the bridge)
        rig.subscribe(t.feedback(), lambda _t, f: print(f"{hhmm()} FEEDBACK from the app: {f.get('action')}",
                                                        flush=True))
        threading.Thread(target=self._run_world, daemon=True).start()
        threading.Thread(target=self._run_bridge, daemon=True).start()
        threading.Thread(target=self._every_minute, daemon=True).start()

    def _run_world(self) -> None:
        start, dt = self.sim.start, float(self.sim.timing["controller_tick_s"])
        for i, _ in enumerate(self.world.steps()):
            if self.done.is_set():
                return
            self._print_new_sms()
            time.sleep(max(0.0, start + (i + 1) * dt - time.time()))
        print(f"{hhmm()} the scenario is over (--hours): type quit", flush=True)

    def _run_bridge(self) -> None:
        while not self.done.is_set():
            self.bridge.step()
            time.sleep(1.0)

    def _every_minute(self) -> None:
        while not self.done.wait(60):
            self.status()

    def _print_new_sms(self) -> None:
        sms = self.world.r.sms
        alarms = sorted({s["alarm"] for s in sms[self._sms_seen:]})
        if alarms:
            print(f"{hhmm()} SMS (simulated) for: {', '.join(alarms)}, reason {sms[-1]['reason']}", flush=True)
        self._sms_seen = len(sms)

    def _run_h(self) -> float:
        return (time.time() - self.sim.start) / 3600.0

    def status(self) -> None:
        tel = self.world.r.telemetry
        if not tel:
            print(f"{hhmm()} waiting for the first telemetry", flush=True)
            return
        x = tel[-1]
        t = "n/a" if x.get("t_air_c") is None else f"{x['t_air_c']:.1f} C"
        print(f"{hhmm()} mode {x['mode']}, fan {x['fan_pct']:.0f} % "
              f"({'turning' if x['fan_running'] else 'NOT turning'}), air {t}, "
              f"target {x['target_c']:.1f} C, alarms: {', '.join(x['active_alarms']) or 'none'}", flush=True)

    def handle(self, cmd: str) -> bool:
        if cmd == "break":
            if self.fan_fault and "until_h" not in self.fan_fault:
                print("the fan is already broken: type fix", flush=True)
            else:
                self.fan_fault = {"kind": "fan_failure", "at_h": self._run_h()}
                self.sim.faults.append(self.fan_fault)
                print(f"{hhmm()} fan broken: expect a fan_stopped alert in ~20 s, then a push", flush=True)
        elif cmd == "fix":
            if not self.fan_fault or "until_h" in self.fan_fault:
                print("the fan is not broken", flush=True)
            else:
                self.fan_fault["until_h"] = self._run_h()
                print(f"{hhmm()} fan fixed", flush=True)
        elif cmd == "status":
            self.status()
        elif cmd == "quit":
            return False
        elif cmd:
            print("commands: break, fix, status, quit", flush=True)
        return True


def main() -> None:
    ap = argparse.ArgumentParser(description="Live simulated farm on the real Firebase project")
    ap.add_argument("--check", action="store_true", help="print members and token counts, then stop")
    ap.add_argument("--hours", type=float, default=6, help="how long the farm runs at most")
    ap.add_argument("--weather", choices=sorted(WEATHER), default="mild")
    ap.add_argument("--age-days", type=int, default=8, help="age of the simulated chicks")
    a = ap.parse_args()
    project = Config.load().farm["cloud"]["project_id"]
    app, db = connect(project)
    if check(db) == 0:
        print("no phone is registered: sign in on the app first, or no push will arrive", flush=True)
    if a.check:
        return
    farm = LiveFarm(app, db, a.hours, a.weather, a.age_days)
    print(f"FARM RUNNING on {project}: type break, fix, status or quit", flush=True)
    try:
        while True:
            try:
                line = input().strip().lower()
            except EOFError:
                farm.done.wait()
                break
            if not farm.handle(line):
                break
    except KeyboardInterrupt:
        pass
    farm.done.set()
    farm.watch.unsubscribe()
    print(f"{hhmm()} farm stopped: the app shows 'offline' after 180 s", flush=True)


if __name__ == "__main__":
    main()
