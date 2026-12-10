"""Serial link between the ESP32 and the edge box (D5 = wired, over the ESP32's USB port), and the serial <-> MQTT bridge.

Frame (same bytes as firmware/lib/spg_safety/src/link.cpp):
    <json>*<CRC16 as 4 upper-case hex digits>\\n
    CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) over the JSON bytes; "123456789" -> 29B1.
Envelope: {"t": "<leaf topic>", "m": {...payload as in shared/schemas...}}

The bridge runs on the Pi and speaks for the ESP32 on the broker (MQTT user esp32-z1), so the
rest of the system (edge runtime, API, ACLs) is unchanged:
    serial -> MQTT: telemetry, alarm, status                         (farm/{id}/zone/{z}/<leaf>)
    MQTT -> serial: cmd/agent, cmd/manual, alarm_ack, display (zone z), edge/heartbeat

    python -m spg.runtime.serial_link --password <esp32-z1 pw>     # port: see default_port()

Port: the ESP32's USB cable (/dev/ttyUSB0 or /dev/ttyACM0) when it shows up, else the Pi's GPIO UART
(/dev/serial0: Pi pin 8 TXD, pin 10 RXD, pin 14 GND; firmware built with SPG_LINK_UART2). The bench Pi
uses the UART because its USB ports are faulty (2026-11-30). Enable it with raspi-config: serial
hardware on, login console off.
"""
from __future__ import annotations

import argparse
import json
import os
import threading
from collections.abc import Callable
from typing import Protocol

from .bus import Bus
from .topics import Topics

MAX_FRAME = 2048
UP = {"telemetry": (0, False), "alarm": (1, False), "status": (1, True)}      # leaf -> (qos, retain)


PORTS = ("/dev/ttyUSB0", "/dev/ttyACM0", "/dev/serial0")   # USB cable first, then the GPIO UART


def default_port(exists: Callable[[str], bool] = os.path.exists) -> str:
    """The first of PORTS that exists, or /dev/ttyUSB0 (the error then names the USB cable)."""
    return next((p for p in PORTS if exists(p)), PORTS[0])


def crc16_ccitt(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def encode_frame(msg: dict | str) -> bytes:
    js = msg if isinstance(msg, str) else json.dumps(msg, separators=(",", ":"))
    b = js.encode("utf-8")
    return b + b"*%04X\n" % crc16_ccitt(b)


def decode_frame(line: bytes | str) -> dict | None:
    """The envelope dict, or None if the line is not a valid frame."""
    if isinstance(line, str):
        line = line.encode("utf-8")
    line = line.rstrip(b"\r\n")
    if len(line) < 6 or len(line) > MAX_FRAME or line[-5:-4] != b"*":
        return None
    hexpart = line[-4:]
    if not all(c in b"0123456789ABCDEF" for c in hexpart):
        return None
    body = line[:-5]
    if crc16_ccitt(body) != int(hexpart, 16):
        return None
    try:
        msg = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(msg, dict) or not isinstance(msg.get("t"), str) or not isinstance(msg.get("m"), dict):
        return None
    return msg


class Stream(Protocol):
    def readline(self) -> bytes: ...          # b"" on timeout

    def write(self, data: bytes) -> int: ...


class SerialBridge:
    def __init__(self, stream: Stream, bus: Bus, topics: Topics, zone: int = 1):
        self.stream, self.bus, self.t, self.zone = stream, bus, topics, zone
        self.rx_ok = self.rx_bad = self.tx = 0
        self._wlock = threading.Lock()
        self._stop = threading.Event()
        down = {topics.cmd_agent(zone): "cmd/agent", topics.cmd_manual(zone): "cmd/manual",
                topics.alarm_ack(zone): "alarm_ack", topics.heartbeat: "heartbeat",
                topics.display(zone): "display"}
        for topic, leaf in down.items():
            bus.subscribe(topic, lambda _t, m, leaf=leaf: self.send(leaf, m))

    def send(self, leaf: str, msg: dict) -> None:
        frame = encode_frame({"t": leaf, "m": msg})
        with self._wlock:
            self.stream.write(frame)
            self.tx += 1

    def handle_line(self, line: bytes) -> bool:
        if not line:
            return False
        env = decode_frame(line)
        if env is None or env["t"] not in UP:
            self.rx_bad += 1
            return False
        qos, retain = UP[env["t"]]
        self.bus.publish(self.t.zone(self.zone, env["t"]), env["m"], qos=qos, retain=retain)
        self.rx_ok += 1
        return True

    def run(self) -> None:
        while not self._stop.is_set():
            self.handle_line(self.stream.readline())

    def stop(self) -> None:
        self._stop.set()


def main() -> None:
    import serial   # pyserial, only needed on the Pi

    from ..config import Config
    from .bus import MqttBus

    ap = argparse.ArgumentParser(description="ESP32 UART <-> MQTT bridge")
    ap.add_argument("--port", default=None, help="default: " + " or ".join(PORTS) + ", whichever exists")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--zone", type=int, default=1)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--mqtt-port", type=int, default=1883)
    ap.add_argument("--user", default="esp32-z1")
    ap.add_argument("--password", default=None)
    ap.add_argument("--backup-host", default=None,
                    help="backup server's broker: used while the Pi's edge is down (runtime/failover.py)")
    ap.add_argument("--backup-port", type=int, default=None)
    ap.add_argument("--failover-silent-s", type=float, default=30.0,
                    help="no edge heartbeat this long -> backup (the edge's last will switches at once)")
    a = ap.parse_args()
    a.port = a.port or default_port()
    cfg = Config.load()
    t = Topics(cfg.farm["farm_id"])
    will = (t.status(a.zone), {"online": False})
    if a.backup_host:
        from .failover import FailoverBus, FailoverPolicy

        bus = FailoverBus(f"spg-serial-z{a.zone}", a.host, a.backup_host, watch_topic=t.heartbeat,
                          port=a.mqtt_port, backup_port=a.backup_port, username=a.user, password=a.password,
                          will=will, policy=FailoverPolicy(silent_after_s=a.failover_silent_s),
                          log=lambda s: print(s, flush=True))
    else:
        bus = MqttBus(f"spg-serial-z{a.zone}", a.host, a.mqtt_port, a.user, a.password, will=will)
    with serial.Serial(a.port, a.baud, timeout=1) as ser:
        SerialBridge(ser, bus, t, a.zone).run()


if __name__ == "__main__":
    main()
