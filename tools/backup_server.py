"""Backup server: takes over the Pi's role when the Pi's edge stops (jury demo, runs on the PC).

    edge/.venv/Scripts/python tools/backup_server.py --pi 192.168.137.192 --lan-url http://<this PC>:8080

What it runs (all from this repository, same code as the Pi):
  * Mosquitto on 0.0.0.0:1884 with the project's ACL and the Pi's passwords (secrets/backup.env);
  * the edge in backup role (`edge_main --demo --role backup`), always on, in standby;
  * on takeover only: the cloud bridge (pushes to the app, and points the app's Camera tab here) and the
    edge API (the app's live camera, read from the Pi camera's own feed http://<pi>:8090/raw.mjpg).

Takeover: the camera (pi_live_watch.py) and the ESP32 link (serial_link.py) on the Pi follow the Pi's edge
heartbeat (edge/spg/runtime/failover.py). When the Pi's edge stops, they switch to this broker. Their
first message here starts the bridge and the API, and the backup edge tells the farmer: a critical push
"backup_in_charge", the ESP32's LCD "BACKUP SERVER ON", and an SMS through the phone gateway when
--sms is on and the gateway is reachable from this PC. When the Pi's edge comes back, they return to
it; after --idle-s without a message here, the bridge and the API stop and the edge goes back to standby.

secrets/backup.env (git-ignored), the same values as ~/spg/secrets.env on the Pi:
    SPG_EDGE_PW=...  SPG_ESP_PW=...  SPG_BRIDGE_PW=...  SPG_VISION_PW=...  SPG_API_TOKEN=...  SPG_CAMERA_TOKEN=...
Copy it once:  scp interstellar@192.168.137.192:spg/secrets.env secrets/backup.env
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PY = sys.executable
MOSQ_DIRS = (Path(r"C:\Program Files\Mosquitto"), Path(r"C:\Program Files (x86)\Mosquitto"), Path("/usr/sbin"),
             Path("/usr/bin"))


def log(msg: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def read_env(path: Path) -> dict[str, str]:
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip().removeprefix("export ").strip()] = v.strip().strip('"').strip("'")
    return env


def find_tool(name: str) -> str:
    for d in MOSQ_DIRS:
        for exe in (d / f"{name}.exe", d / name):
            if exe.is_file():
                return str(exe)
    found = shutil.which(name)
    if not found:
        raise SystemExit(f"{name} not found: install Mosquitto (https://mosquitto.org/download/)")
    return found


def lan_ip_towards(host: str) -> str:
    """This PC's address on the network that reaches `host` (no packet is sent)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect((host, 9))
        return s.getsockname()[0]


class Proc:
    def __init__(self, name: str, cmd: list[str], env: dict, logdir: Path):
        self.name, self.cmd, self.env, self.logdir = name, cmd, env, logdir
        self.p: subprocess.Popen | None = None

    def start(self) -> None:
        if self.p and self.p.poll() is None:
            return
        out = open(self.logdir / f"{self.name}.log", "a", encoding="utf-8")
        out.write(f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} start\n")
        out.flush()
        self.p = subprocess.Popen(self.cmd, cwd=REPO, env=self.env, stdout=out, stderr=subprocess.STDOUT)
        log(f"{self.name}: started (pid {self.p.pid})")

    def stop(self) -> None:
        if self.p and self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(5)
            except subprocess.TimeoutExpired:
                self.p.kill()
            log(f"{self.name}: stopped")
        self.p = None

    def alive(self) -> bool:
        return bool(self.p and self.p.poll() is None)


def send_sms(sms: dict, text: str) -> None:
    """Through the phone's SMS gateway (config/secrets.local.yaml), as the ESP32 does."""
    import base64
    import urllib.request

    gw = sms["phone_gateway"]
    host = gw.get("host")
    if not host or host == "auto":
        log("SMS: gateway host is 'auto' (the ESP32's hotspot): pass --sms-host <phone IP> to text from here")
        return
    auth = base64.b64encode(f"{gw['username']}:{gw['password']}".encode()).decode()
    for to in sms["recipients"]:
        body = json.dumps({"textMessage": {"text": text}, "phoneNumbers": [to]}).encode()
        req = urllib.request.Request(f"http://{host}:{gw.get('port', 8080)}/message", data=body, method="POST",
                                     headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                log(f"SMS to {to[:-4]}****: HTTP {r.status}")
        except OSError as exc:
            log(f"SMS to {to[:-4]}****: failed ({exc}); the push to the app still left")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pi", default="192.168.137.192", help="the Pi, for its camera feed (:8090/raw.mjpg)")
    ap.add_argument("--lan-url", default=None,
                    help="this PC's edge API as the phone reaches it (default: http://<PC address towards the Pi>:8080)")
    ap.add_argument("--secrets", default=str(REPO / "secrets" / "backup.env"))
    ap.add_argument("--port", type=int, default=1884,
                    help="MQTT port (1884: the Mosquitto Windows service keeps 1883; demo_stack.sh BACKUP_PORT)")
    ap.add_argument("--idle-s", type=float, default=20.0, help="no message from the Pi this long -> back to standby")
    ap.add_argument("--sms", action="store_true", help="also text the farmer through the phone gateway on takeover")
    ap.add_argument("--sms-host", default=None, help="the phone gateway's IP as this PC reaches it")
    a = ap.parse_args()

    sec = read_env(Path(a.secrets))
    need = ["SPG_EDGE_PW", "SPG_ESP_PW", "SPG_BRIDGE_PW", "SPG_VISION_PW", "SPG_API_TOKEN", "SPG_CAMERA_TOKEN"]
    missing = [k for k in need if not sec.get(k)]
    if missing:
        raise SystemExit(f"{a.secrets}: missing {', '.join(missing)} (copy the Pi's ~/spg/secrets.env)")
    lan_url = a.lan_url or f"http://{lan_ip_towards(a.pi)}:8080"
    run = REPO / "data" / "backup_server"
    run.mkdir(parents=True, exist_ok=True)

    # broker: the project's ACL, the Pi's passwords, listening on every interface
    passwd = run / "passwd"
    passwd.write_text("", encoding="utf-8")
    tool = find_tool("mosquitto_passwd")
    for user, key in (("edge", "SPG_EDGE_PW"), ("esp32-z1", "SPG_ESP_PW"), ("bridge", "SPG_BRIDGE_PW"),
                      ("vision", "SPG_VISION_PW")):
        subprocess.run([tool, "-b", str(passwd), user, sec[key]], check=True, capture_output=True)
    conf = run / "mosquitto.conf"
    conf.write_text(f"listener {a.port} 0.0.0.0\nallow_anonymous false\npassword_file {passwd.as_posix()}\n"
                    f"acl_file {(REPO / 'edge' / 'mosquitto' / 'acl').as_posix()}\npersistence false\n",
                    encoding="utf-8")

    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(REPO / "edge"), str(REPO / "backend")]),
           "SPG_API_TOKEN": sec["SPG_API_TOKEN"], "SPG_CAMERA_TOKEN": sec["SPG_CAMERA_TOKEN"],
           "PYTHONUNBUFFERED": "1"}
    broker = Proc("broker", [find_tool("mosquitto"), "-c", str(conf)], env, run)
    edge = Proc("edge", [PY, "-m", "spg.runtime.edge_main", "--demo", "--role", "backup", "--no-weather",
                         "--port", str(a.port), "--password", sec["SPG_EDGE_PW"]], env, run)
    bridge = Proc("bridge", [PY, "-m", "bridge.main", "--demo", "--host", "127.0.0.1", "--port", str(a.port),
                             "--key", str(REPO / "secrets" / "firebase-key.json"), "--password", sec["SPG_BRIDGE_PW"],
                             "--outbox", str(run / "outbox.sqlite"), "--camera-lan-url", lan_url], env, run)
    api = Proc("api", [PY, "-m", "edge_api.main", "--db", str(run / "spg.sqlite"), "--mqtt-port", str(a.port),
                       "--edge-password", sec["SPG_EDGE_PW"], "--bridge-password", sec["SPG_BRIDGE_PW"],
                       "--http-host", "0.0.0.0", "--camera", f"url:http://{a.pi}:8090/raw.mjpg", "--camera-fps", "8",
                       "--served-by", "backup"], env, run)

    broker.start()
    time.sleep(1.5)
    edge.start()

    # watch for the Pi's camera / ESP32 link arriving here
    import paho.mqtt.client as mqtt

    sys.path.insert(0, str(REPO / "edge"))
    from spg.config import Config, load_sms_recipients, load_sms_transport

    cfg = Config.load()
    farm = cfg.farm["farm_id"]
    last_msg = {"t": 0.0, "who": ""}
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="spg-backup-watch")
    c.username_pw_set("edge", sec["SPG_EDGE_PW"])

    def on_connect(client, userdata, flags, rc, props=None):
        client.subscribe(f"farm/{farm}/zone/+/telemetry")
        client.subscribe(f"farm/{farm}/zone/+/vision")

    def on_message(client, userdata, msg):
        last_msg["t"] = time.time()
        last_msg["who"] = "camera" if msg.topic.endswith("/vision") else "ESP32 link"

    c.on_connect, c.on_message = on_connect, on_message
    c.connect_async("127.0.0.1", a.port, keepalive=10)
    c.loop_start()

    sms_cfg = None
    if a.sms:
        tr = load_sms_transport() or {}
        rec = load_sms_recipients() or []
        if tr.get("phone_gateway") and rec:
            sms_cfg = {"phone_gateway": {**tr["phone_gateway"], **({"host": a.sms_host} if a.sms_host else {})},
                       "recipients": rec}
        else:
            log("SMS: no gateway or recipients in config/secrets.local.yaml: pushes only")

    stopping = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stopping.set())
    log(f"BACKUP SERVER standby on :{a.port}. App camera URL on takeover: {lan_url}. Ctrl+C to stop.")
    active = False
    while not stopping.wait(1.0):
        if not broker.alive():
            log("broker died: restarting")
            broker.start()
        if not edge.alive():
            edge.start()
        quiet = time.time() - last_msg["t"]
        if not active and quiet < 3:
            active = True
            log(f"TAKEOVER: the Pi's {last_msg['who']} switched here. Bridge + camera API starting.")
            bridge.start()
            api.start()
            if sms_cfg:
                threading.Thread(target=send_sms, args=(sms_cfg, "Chick-Eye: the Pi's edge stopped. The backup "
                                 "server took over: camera, fan and alerts keep running. Check the Pi."),
                                 daemon=True).start()
        elif active and quiet > a.idle_s:
            active = False
            log(f"Pi back (nothing here for {a.idle_s:.0f} s): bridge + API stop, edge back to standby")
            bridge.stop()
            api.stop()
            edge.stop()          # a fresh standby edge announces the next takeover again
            edge.start()
        elif active:
            for p in (bridge, api):
                if not p.alive():
                    log(f"{p.name} died: restarting (see data/backup_server/{p.name}.log)")
                    p.start()
    log("stopping")
    c.loop_stop()
    for p in (api, bridge, edge, broker):
        p.stop()


if __name__ == "__main__":
    main()
