"""UART framing (Python twin of firmware/lib/spg_safety/src/link.cpp) and the serial <-> MQTT
bridge. The golden frames are the same as in firmware/test/test_link: both sides must agree."""
import pytest

from spg.runtime.bus import LocalBroker
from spg.runtime.serial_link import SerialBridge, crc16_ccitt, decode_frame, default_port, encode_frame
from spg.runtime.topics import Topics

HB = '{"t":"heartbeat","m":{"alive":true,"cloud_ok":false}}'
MAN = '{"t":"cmd/manual","m":{"mode":"MANUAL","fan_pct":40,"user":"ala"}}'
T = Topics("zaghouan-01")


def test_crc_check_value():
    assert crc16_ccitt(b"123456789") == 0x29B1


def test_golden_frames_match_the_firmware():
    assert encode_frame(HB) == (HB + "*B0D8\n").encode()
    assert encode_frame(MAN) == (MAN + "*EE3D\n").encode()
    assert encode_frame({"t": "heartbeat", "m": {"alive": True, "cloud_ok": False}}) == (HB + "*B0D8\n").encode()


def test_decode_round_trip_and_crlf():
    assert decode_frame(encode_frame(MAN))["m"]["fan_pct"] == 40
    assert decode_frame((HB + "*B0D8\r\n").encode())["t"] == "heartbeat"


@pytest.mark.parametrize("line", [
    MAN.replace("40", "41") + "*EE3D\n",     # payload changed
    MAN + "*ee3d\n",                          # lower-case hex
    MAN + "\n",                               # no CRC
    "*29B1\n",                                # too short
    MAN + "*EE3\n",                           # truncated CRC
    '"just a string"*' + "%04X" % crc16_ccitt(b'"just a string"') + "\n",   # valid CRC, not an envelope
])
def test_decode_rejects_bad_frames(line):
    assert decode_frame(line) is None


class FakeSerial:
    def __init__(self, lines=()):
        self.inbox = [l if isinstance(l, bytes) else l.encode() for l in lines]
        self.written: list[bytes] = []

    def readline(self) -> bytes:
        return self.inbox.pop(0) if self.inbox else b""

    def write(self, data: bytes) -> int:
        self.written.append(data)
        return len(data)


@pytest.fixture
def rig():
    broker = LocalBroker()
    ser = FakeSerial()
    bridge = SerialBridge(ser, broker.client("esp32-z1"), T, zone=1)
    edge = broker.client("edge")
    got = []
    edge.subscribe(f"{T.root}/#", lambda t, m: got.append((t, m)))
    return broker, ser, bridge, edge, got


def test_esp32_frames_reach_the_broker(rig):
    broker, ser, bridge, edge, got = rig
    tel = {"t": "telemetry", "m": {"ts": "2026-11-26T12:00:00Z", "zone": 1, "fan_pct": 30.0}}
    assert bridge.handle_line(encode_frame(tel))
    assert bridge.handle_line(encode_frame({"t": "status", "m": {"online": True}}))
    assert (T.telemetry(1), tel["m"]) in got
    assert (T.status(1), {"online": True}) in got
    assert bridge.rx_ok == 2 and bridge.rx_bad == 0


def test_bad_or_unexpected_frames_are_dropped(rig):
    broker, ser, bridge, edge, got = rig
    for line in (b"garbage\n", encode_frame({"t": "cmd/agent", "m": {"fan_pct": 100}}),   # ESP32 can't command
                 encode_frame(MAN)[:-3] + b"00\n"):
        assert not bridge.handle_line(line)
    assert bridge.rx_bad == 3 and got == []


def test_edge_messages_are_framed_to_the_esp32(rig):
    broker, ser, bridge, edge, got = rig
    edge.publish(T.cmd_agent(1), {"zone": 1, "seq": 7, "fan_pct": 45.0, "stage": 2, "ttl_s": 120})
    edge.publish(T.heartbeat, {"ts": "2026-11-26T12:00:00Z", "alive": True, "cloud_ok": True})
    edge.publish(T.cmd_agent(2), {"zone": 2, "seq": 1, "fan_pct": 99.0, "stage": 5, "ttl_s": 120})   # other zone
    frames = [decode_frame(w) for w in ser.written]
    assert [f["t"] for f in frames] == ["cmd/agent", "heartbeat"]
    assert frames[0]["m"]["seq"] == 7 and bridge.tx == 2


def test_run_loop_reads_until_stopped():
    broker = LocalBroker()
    lines = [encode_frame({"t": "alarm", "m": {"ts": "2026-11-26T12:00:00Z", "zone": 1, "type": "power_loss",
                                               "active": True}})]
    ser = FakeSerial(lines)
    bridge = SerialBridge(ser, broker.client("esp32-z1"), T)
    got = []
    broker.client("edge").subscribe(T.alarm(1), lambda t, m: (got.append(m), bridge.stop()))
    bridge.run()
    assert got and got[0]["type"] == "power_loss"


@pytest.mark.parametrize("present,expected", [
    ({"/dev/ttyUSB0", "/dev/serial0"}, "/dev/ttyUSB0"),   # the USB cable wins when the ESP32 is on it
    ({"/dev/ttyACM0"}, "/dev/ttyACM0"),
    ({"/dev/serial0"}, "/dev/serial0"),                   # the bench Pi: GPIO UART, USB ports unusable
    (set(), "/dev/ttyUSB0"),
])
def test_the_bridge_finds_the_esp32_port(present, expected):
    assert default_port(present.__contains__) == expected
