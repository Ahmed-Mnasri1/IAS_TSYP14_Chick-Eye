"""Runtime over a real Mosquitto broker with the project ACLs (edge/mosquitto/acl).

Starts a throw-away broker on a free port with its own users. Skipped when Mosquitto is not
installed (Windows: `winget install EclipseFoundation.Mosquitto`; Linux: `apt install mosquitto`).
"""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest

from spg.runtime.bus import MqttBus
from spg.runtime.replay import replay_mqtt
from spg.sim.runner import Simulation, load_scenario

from .test_runtime_local import NAMES, SCEN, compare_kpis

ACL = Path(__file__).resolve().parents[1] / "mosquitto" / "acl"
USERS = ("edge", "esp32-z1", "vision", "bridge", "sim")
FARM = "zaghouan-01"


def _find(exe: str) -> str | None:
    found = shutil.which(exe)
    if found:
        return found
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), r"C:\Program Files (x86)"):
        p = Path(base) / "mosquitto" / f"{exe}.exe"
        if p.exists():
            return str(p)
    return None


MOSQUITTO, PASSWD = _find("mosquitto"), _find("mosquitto_passwd")
pytestmark = pytest.mark.skipif(not (MOSQUITTO and PASSWD), reason="Mosquitto is not installed")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def broker(tmp_path_factory):
    d = tmp_path_factory.mktemp("mosquitto")
    creds = {u: (u, f"pw-{u}-test") for u in USERS}
    pw = d / "passwd"
    pw.touch()
    for user, (_, secret) in creds.items():
        subprocess.run([PASSWD, "-b", str(pw), user, secret], check=True, capture_output=True)
    port = _free_port()
    conf = d / "mosquitto.conf"
    conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous false\npassword_file {pw.as_posix()}\n"
                    f"acl_file {ACL.as_posix()}\npersistence false\n", encoding="utf-8")
    proc = subprocess.Popen([MOSQUITTO, "-c", str(conf)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            if proc.poll() is not None:
                pytest.fail(f"mosquitto exited: {proc.stdout.read().decode(errors='replace')}")
            time.sleep(0.1)
    else:
        proc.kill()
        pytest.fail("mosquitto did not start")
    yield {"port": port, "creds": creds}
    proc.terminate()
    proc.wait(5)


def _client(broker, user, name):
    return MqttBus(f"{name}-{time.time_ns()}", "127.0.0.1", broker["port"], *broker["creds"][user])


def _received(bus, topic, wait_s=1.0):
    got, ev = [], threading.Event()
    bus.subscribe(topic, lambda t, m: (got.append(m), ev.set()))
    return got, ev


# ----------------------------------------------------------------------------- authentication + ACL
def test_wrong_password_is_refused(broker):
    with pytest.raises(ConnectionError):
        MqttBus("intruder", "127.0.0.1", broker["port"], "edge", "wrong")


def test_esp32_cannot_send_manual_commands_but_bridge_can(broker):
    esp_reader = _client(broker, "esp32-z1", "esp-reader")
    esp_writer = _client(broker, "esp32-z1", "esp-writer")
    bridge = _client(broker, "bridge", "bridge")
    topic = f"farm/{FARM}/zone/1/cmd/manual"
    got, ev = _received(esp_reader, topic)
    esp_writer.publish(topic, {"from": "esp32"}, qos=1)
    time.sleep(0.5)
    assert got == []
    bridge.publish(topic, {"from": "bridge"}, qos=1)
    assert ev.wait(2.0) and got == [{"from": "bridge"}]
    for b in (esp_reader, esp_writer, bridge):
        b.close()


def test_camera_cannot_command_the_fan(broker):
    esp = _client(broker, "esp32-z1", "esp")
    cam = _client(broker, "vision", "cam")
    got, _ = _received(esp, f"farm/{FARM}/zone/1/cmd/agent")
    cam.publish(f"farm/{FARM}/zone/1/cmd/agent", {"fan_pct": 100}, qos=1)
    time.sleep(0.5)
    assert got == []
    esp.close()
    cam.close()


def test_esp32_cannot_read_other_zones_or_events(broker):
    # Mosquitto (MQTT 3.1.1) accepts the subscription but checks the read ACL on delivery,
    # so the test is that nothing arrives.
    esp = _client(broker, "esp32-z1", "esp")
    edge = _client(broker, "edge", "edge")
    got = []
    for topic in (f"farm/{FARM}/zone/2/cmd/agent", f"farm/{FARM}/events"):
        try:
            esp.subscribe(topic, lambda t, m: got.append(t))
        except PermissionError:
            pass                      # a broker that refuses at subscribe time is also fine
        edge.publish(topic, {"secret": True}, qos=1)
    own, ev = _received(esp, f"farm/{FARM}/zone/1/cmd/agent")
    edge.publish(f"farm/{FARM}/zone/1/cmd/agent", {"ok": True}, qos=1)
    assert ev.wait(2.0)               # its own zone does arrive (and after the others were sent)
    assert got == []
    esp.close()
    edge.close()


def test_edge_ingest_can_read_commands_decisions_and_events(broker):
    edge = _client(broker, "edge", "ingest")
    bridge = _client(broker, "bridge", "bridge")
    edge_pub = _client(broker, "edge", "edge-pub")
    got = []
    done = threading.Event()
    for leaf in ("zone/1/cmd/manual", "zone/1/cmd/agent", "zone/1/agent/decision", "events", "notify"):
        edge.subscribe(f"farm/{FARM}/{leaf}", lambda t, m: (got.append(t), len(got) == 5 and done.set()))
    bridge.publish(f"farm/{FARM}/zone/1/cmd/manual", {"n": 1}, qos=1)
    for leaf in ("zone/1/cmd/agent", "zone/1/agent/decision", "events", "notify"):
        edge_pub.publish(f"farm/{FARM}/{leaf}", {"n": 1}, qos=1)
    assert done.wait(3.0), got
    for b in (edge, bridge, edge_pub):
        b.close()


def test_only_the_bridge_can_report_cloud_reachability(broker):
    edge = _client(broker, "edge", "edge")
    bridge = _client(broker, "bridge", "bridge")
    esp = _client(broker, "esp32-z1", "esp")
    topic = f"farm/{FARM}/bridge/status"
    got, ev = _received(edge, topic)
    esp.publish(topic, {"cloud_ok": True, "from": "esp32"}, qos=1)     # refused: could silence the SMS escalation
    time.sleep(0.5)
    assert got == []
    bridge.publish(topic, {"cloud_ok": False}, qos=1)
    assert ev.wait(2.0) and got == [{"cloud_ok": False}]
    for b in (edge, bridge, esp):
        b.close()


# ----------------------------------------------------------------------------- end-to-end replays
# The 3 shortest scenarios run by default (~70 s). All 10 take ~10 min: SPG_MQTT_ALL=1.
DEFAULT_REPLAYS = ("cold_no_heater", "heater_failure_night", "manual_override")
REPLAYS = NAMES if os.environ.get("SPG_MQTT_ALL") == "1" else [n for n in NAMES if n in DEFAULT_REPLAYS]


@pytest.mark.parametrize("name", REPLAYS)
def test_mqtt_runtime_matches_in_process(broker, cfg, name):
    sc = load_scenario(SCEN / f"{name}.yaml")
    sc["name"] = f"{name}-{time.time_ns()}"          # unique MQTT client ids per run
    ref = Simulation(load_scenario(SCEN / f"{name}.yaml"), cfg).run()
    got = replay_mqtt(sc, cfg, "127.0.0.1", broker["port"],
                      {"edge": broker["creds"]["edge"], "esp32": broker["creds"]["esp32-z1"],
                       "sim": broker["creds"]["sim"]})
    compare_kpis(ref.kpis, got.kpis)
