"""Pre-flight check before the jury demo: is every piece up, fresh and talking? About 10 s.

On the Pi:   bash ~/spg/tools/demo_stack.sh check
From the PC: edge/.venv/Scripts/python tools/preflight.py --host 192.168.137.192 --secrets secrets/backup.env

Each line is OK, WARN (the demo still runs, one moment is missing) or FAIL (fix it before going on
stage), with what to do. Exit code 1 if anything FAILs.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt

GREEN, AMBER, RED, OFF = "\033[32m", "\033[33m", "\033[31m", "\033[0m"


def load_env(path: Path) -> dict:
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"')
    return env


def age_s(ts: str | None) -> float | None:
    if not ts:
        return None
    try:
        t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (datetime.now(timezone.utc) - t).total_seconds()


def tcp_ok(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


class Listen:
    """The latest message on each topic, as one MQTT user."""

    def __init__(self, host: str, port: int, user: str, password: str, topics: list[str]):
        self.msgs: dict[str, dict] = {}
        self.connected = threading.Event()
        self.refused: str | None = None
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"spg-preflight-{user}-{os.getpid()}")
        c.username_pw_set(user, password)

        def on_connect(cl, _u, _f, rc, _p=None):
            if rc == 0:
                for t in topics:
                    cl.subscribe(t, qos=0)
                self.connected.set()
            else:
                self.refused = str(rc)
                self.connected.set()

        def on_message(_c, _u, m):
            try:
                self.msgs[m.topic.split("/", 2)[2]] = json.loads(m.payload or b"{}")
            except ValueError:
                pass

        c.on_connect, c.on_message = on_connect, on_message
        c.connect_async(host, port, keepalive=10)
        c.loop_start()
        self.c = c

    def get(self, suffix: str) -> dict | None:
        for k, v in self.msgs.items():
            if k.endswith(suffix):
                return v
        return None

    def close(self) -> None:
        self.c.loop_stop()
        self.c.disconnect()


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="127.0.0.1", help="the Pi (its broker and camera API)")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--secrets", default=str(Path.home() / "spg" / "secrets.env"))
    ap.add_argument("--zone", type=int, default=1)
    ap.add_argument("--expected", type=int, default=int(os.environ.get("EXPECTED", 14)), help="figures in the pen")
    ap.add_argument("--backup-host", default=os.environ.get("BACKUP_HOST", "192.168.137.1"))
    ap.add_argument("--backup-port", type=int, default=int(os.environ.get("BACKUP_PORT", 1884)))
    ap.add_argument("--wait", type=float, default=8.0, help="seconds to listen for fresh messages")
    a = ap.parse_args(argv)

    env = load_env(Path(a.secrets))
    z = f"zone/{a.zone}/"
    results: list[tuple[str, str, str]] = []

    def out(level: str, what: str, detail: str) -> None:
        results.append((level, what, detail))

    if not tcp_ok(a.host, a.port):
        out("FAIL", "Pi broker", f"nothing on {a.host}:{a.port}: bash ~/spg/tools/demo_stack.sh up")
        return report(results)

    br = Listen(a.host, a.port, "bridge", env.get("SPG_BRIDGE_PW", ""),
                ["farm/+/edge/heartbeat", f"farm/+/{z}telemetry", "farm/+/bridge/status"])
    ed = Listen(a.host, a.port, "edge", env.get("SPG_EDGE_PW", ""), [f"farm/+/{z}vision", "farm/+/bridge/status"])
    t0 = time.time()
    br.connected.wait(5)
    ed.connected.wait(5)
    if br.refused or ed.refused:
        out("FAIL", "Pi broker", f"login refused ({br.refused or ed.refused}): wrong passwords in {a.secrets}")
    else:
        out("OK", "Pi broker", f"{a.host}:{a.port}")

    # camera API (the app's live view), while the messages come in
    status = None
    token = env.get("SPG_CAMERA_TOKEN", "")
    try:
        with urllib.request.urlopen(f"http://{a.host}:8080/zones/{a.zone}/camera/status?token={token}",
                                    timeout=4) as r:
            status = json.loads(r.read())
    except Exception as exc:                       # noqa: BLE001 - any failure is reported
        out("FAIL", "App live camera", f"camera API on :8080 not answering ({exc.__class__.__name__}): "
                                       "demo_stack.sh status, logs/api.log")
    if status is not None:
        if status.get("online") and (status.get("frame_age_s") or 99) < 2:
            out("OK", "App live camera", f"fresh frame ({status['frame_age_s']} s), {status.get('fps')} fps")
        else:
            out("FAIL", "App live camera", f"no fresh frame (age {status.get('frame_age_s')} s): "
                                           "is the camera program running? logs/camera.log")

    time.sleep(max(0.0, a.wait - (time.time() - t0)))
    hb = br.get("edge/heartbeat")
    if not hb or not hb.get("alive"):
        out("FAIL", "Edge (brain)", "no live heartbeat: demo_stack.sh up (after brain-down: brain-up)")
    else:
        hb_age = age_s(hb.get("ts"))
        role = hb.get("role", "pi")
        if role != "pi":
            out("WARN", "Edge (brain)", "the BACKUP server is in charge: run brain-up on the Pi")
        elif hb_age is not None and hb_age > 15:
            out("FAIL", "Edge (brain)", f"heartbeat {hb_age:.0f} s old: logs/edge.log")
        else:
            out("OK", "Edge (brain)", f"heartbeat {hb_age:.1f} s old, agent {hb.get('agent_level')}")
        if hb.get("cloud_ok"):
            out("OK", "Cloud (app + pushes)", "bridge reaches Firebase")
        else:
            out("FAIL", "Cloud (app + pushes)", "bridge offline: internet on the Pi? (hotspot data) logs/bridge.log")

    tel = br.get(z + "telemetry")
    if tel is None:
        out("WARN", "ESP32 board", f"no telemetry in {a.wait:.0f} s: board off or UART unplugged "
                                   "(fan, LCD and SMS moments will not run)")
    else:
        out("OK", "ESP32 board", f"T {tel.get('t_air_c')} C, RH {tel.get('rh_pct')} %, fan {tel.get('fan_pct')} %, "
                                 f"mode {tel.get('mode')}")

    v = ed.get(z + "vision")
    if v is None:
        out("FAIL", "Vision", "no vision message: logs/camera.log")
    else:
        q = v.get("image_quality") or {}
        n = v.get("bird_count")
        if not q.get("ok", True):
            out("FAIL", "Vision", f"picture not usable ({q.get('reason')}): uncover / clean / re-aim the camera")
        elif n is None or n < a.expected:
            out("WARN", "Vision", f"{n} of {a.expected} figures seen: spread them in view, hands out")
        else:
            out("OK", "Vision", f"{n} of {a.expected} figures, picture ok")
        if v.get("health_alerts"):
            out("WARN", "Vision", "a bird is flagged right now: stand it up and acknowledge in the app")

    if tcp_ok(a.backup_host, a.backup_port):
        out("OK", "Backup server", f"{a.backup_host}:{a.backup_port} answers (takeover ready)")
    else:
        out("WARN", "Backup server", f"nothing on {a.backup_host}:{a.backup_port}: on the PC, "
                                     "python tools/backup_server.py --lan-url http://<PC hotspot IP>:8080")

    if tcp_ok("firestore.googleapis.com", 443, 3):
        out("OK", "Internet", "Firestore reachable")
    else:
        out("FAIL", "Internet", "no route to Firestore: hotspot mobile data on?")

    br.close()
    ed.close()
    return report(results)


def report(results: list[tuple[str, str, str]]) -> int:
    color = sys.stdout.isatty()
    for level, what, detail in results:
        c = {"OK": GREEN, "WARN": AMBER, "FAIL": RED}[level] if color else ""
        print(f"{c}{level:<4}{OFF if color else ''}  {what:<22} {detail}")
    fails = sum(r[0] == "FAIL" for r in results)
    warns = sum(r[0] == "WARN" for r in results)
    print(f"\n{'READY' if not fails else 'NOT READY'}: {fails} to fix, {warns} warning(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
