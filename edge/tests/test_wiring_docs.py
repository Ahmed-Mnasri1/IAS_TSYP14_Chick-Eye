"""The wiring guide, the bench sketches, the README pin map, the Wokwi diagram, the shopping list and the
firmware's hardware switches must agree with the parts we buy (docs/hardware/, 2026-11-20)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PINS_H = (ROOT / "firmware/tests_bench/include/bench_pins.h").read_text(encoding="utf-8")
HW_H = (ROOT / "firmware/include/spg_hardware.h").read_text(encoding="utf-8")
README = (ROOT / "firmware/README.md").read_text(encoding="utf-8")
GUIDE = (ROOT / "docs/wiring/guide.md").read_text(encoding="utf-8")
SHOPPING = (ROOT / "docs/hardware/shopping_list.md").read_text(encoding="utf-8")
GATE1 = (ROOT / "docs/bench_gate1.md").read_text(encoding="utf-8")
PIO = (ROOT / "firmware/platformio.ini").read_text(encoding="utf-8")
DIAGRAM = json.loads((ROOT / "docs/wiring/wokwi/diagram.json").read_text(encoding="utf-8"))

PINS = {m[0]: int(m[1]) for m in re.findall(r"constexpr int PIN_(\w+) = (\d+);", PINS_H)}
PILOT = ["SDA", "SCL", "DHT", "FAN_PWM", "TACH", "BATTERY"]
OPTIONAL = ["ONEWIRE", "RELAY", "MAINS", "LINK_RX", "LINK_TX"]
WOKWI_NAME = {39: "VN"}
README_PIN_MAP = README[README.index("### Pin map"):README.index("Optional parts keep their pins")]


def hw_default(name: str) -> str:
    return re.search(rf"#define {name} (\S+)", HW_H).group(1)


def wokwi_net(part_pin: str) -> set[str]:
    """Every part pin wired directly to this one."""
    found = set()
    for a, b, *_ in DIAGRAM["connections"]:
        if a == part_pin:
            found.add(b)
        if b == part_pin:
            found.add(a)
    return found


def test_the_expected_pins_are_defined():
    assert PINS == {"SDA": 21, "SCL": 22, "DHT": 4, "FAN_PWM": 25, "TACH": 34, "BATTERY": 39,
                    "ONEWIRE": 13, "RELAY": 26, "MAINS": 33, "LINK_RX": 16, "LINK_TX": 17}


@pytest.mark.parametrize("name", PILOT + OPTIONAL)
def test_readme_and_guide_use_each_pin(name):
    assert f"GPIO{PINS[name]}" in README
    assert f"GPIO{PINS[name]}" in GUIDE


@pytest.mark.parametrize("name,part", [
    ("SDA", "s1:SDA"), ("SCL", "s1:SCL"), ("DHT", "dht:SDA"), ("FAN_PWM", "ledFan:A"), ("TACH", "tach:CLK"),
    ("BATTERY", "batt:SIG"),
])
def test_wokwi_uses_the_pilot_pins(name, part):
    pin = PINS[name]
    assert f"esp:{WOKWI_NAME.get(pin, pin)}" in wokwi_net(part)


def test_wokwi_sensors_are_powered_from_3v3():
    assert "esp:3V3" in wokwi_net("s1:VCC") and "esp:3V3" in wokwi_net("dht:VCC")
    assert "esp:GND.2" in wokwi_net("s1:AD0")


def test_firmware_defaults_are_the_pilot_parts():
    """esp32dev = the pilot: the DHT22 alone, status LCD, no relay, no mains sense, no DS18B20, battery, NPN
    stage, USB."""
    assert hw_default("SPG_HW_SENSOR1") == "SPG_SENSOR1_DHT22"
    assert hw_default("SPG_HW_SENSOR2") == "SPG_SENSOR2_NONE"
    assert hw_default("SPG_HW_LCD") == "1"
    assert hw_default("SPG_HW_TACH") == "1"
    assert hw_default("SPG_DHT_PIN") == "PIN_DHT"
    assert hw_default("SPG_HW_RELAY") == "0"
    assert hw_default("SPG_HW_MAINS_SENSE") == "0"
    assert hw_default("SPG_HW_DS18B20") == "0"
    assert hw_default("SPG_HW_BATTERY") == "1"
    assert hw_default("SPG_HW_FAN_PWM_INVERTED") == "1"
    assert hw_default("SPG_LINK_UART2") == "0"
    assert hw_default("SPG_LINK_RX_PIN") == "PIN_LINK_RX" and hw_default("SPG_LINK_TX_PIN") == "PIN_LINK_TX"
    assert float(hw_default("SPG_BATT_R_TOP_KOHM")) == 47.0 and float(hw_default("SPG_BATT_R_BOTTOM_KOHM")) == 10.0


def test_the_battery_divider_keeps_the_pin_under_the_adc_limit():
    top, bottom = float(hw_default("SPG_BATT_R_TOP_KOHM")), float(hw_default("SPG_BATT_R_BOTTOM_KOHM"))
    assert 12.6 * bottom / (top + bottom) < 2.45     # 11 dB attenuation stays linear up to ~2.45 V
    assert "47 kΩ" in GUIDE and "47 kΩ" in README_PIN_MAP


@pytest.mark.parametrize("env", ["esp32dev", "esp32dev_full", "esp32dev_minimal", "esp32dev_uart2",
                                 "esp32dev_sim800l", "esp32dev_sht31", "esp32dev_lilygo",
                                 "esp32dev_2wire", "esp32dev_lilygo_2wire"])
def test_every_hardware_configuration_has_a_build(env):
    assert f"[env:{env}]" in PIO


def test_the_guide_points_to_the_wiring_page():
    """The pictures live in pilot_wiring.html (the old 01-08 diagrams were removed on 2026-11-28)."""
    assert "pilot_wiring.html" in GUIDE and (ROOT / "docs/wiring/pilot_wiring.html").is_file()
    assert not re.findall(r"!\[[^\]]*\]\(([^)]+\.png)\)", GUIDE)


def test_the_corrected_wiring_map_is_in_docs_hardware():
    for f in ("wiring_map.png", "wiring_map.svg", "parts_list.md"):
        assert (ROOT / "docs" / "hardware" / f).is_file()


def test_every_bench_test_named_in_the_guide_exists():
    ini = (ROOT / "firmware/tests_bench/platformio.ini").read_text(encoding="utf-8")
    names = re.findall(r"\*\*Test(?: \d)? ?: `(\w+)`", GUIDE)
    assert {"i2c_scan", "sht31", "dht22", "battery", "fan_pwm", "tach"} <= set(names)
    for env in names:
        assert f"[env:{env}]" in ini


@pytest.mark.parametrize("text", [README, GUIDE, SHOPPING])
def test_removed_parts_stay_out_of_the_wiring(text):
    assert "ACS712" not in text and "MOSFET" not in text and "TP4056" not in text and "MT3608" not in text


@pytest.mark.parametrize("text", [SHOPPING, GATE1, README_PIN_MAP])
def test_no_sim800l_on_the_pilot(text):
    """D10: SMS through the phone gateway. The SIM800L is a later option in the code only."""
    assert "SIM800L" not in text and "GPIO18" not in text


def test_the_electrical_warnings_are_in_the_guide():
    section0 = GUIDE[GUIDE.index("## 0."):GUIDE.index("## 1.")]
    for must in ("3V3", "NPN", "10 kΩ vers 3V3", "2,5-3,0 V", "12,6 V CC/CV", "3 A", "diode D3"):
        assert must in section0, must


def test_the_status_screen_library_is_pinned():
    """The LCD driver needs hd44780; an unpinned library would change under a rebuild."""
    assert "duinowitchery/hd44780@1.3.2" in PIO


def test_the_lilygo_bench_links_to_the_pi_over_uart_on_13_33():
    """Tested on the bench on 2026-11-30 (Pi pins 8/10/14): the bench Pi's USB ports are faulty."""
    env = re.search(r"^\[env:esp32dev_lilygo_2wire\](.*?)(?=^\[|\Z)", PIO, re.S | re.M).group(1)
    for flag in ("-DSPG_LINK_UART2=1", "-DSPG_LINK_RX_PIN=13", "-DSPG_LINK_TX_PIN=33"):
        assert flag in env
    assert "UART2 on GPIO13/33" in README and "pin 8" in README and "pin 14" in README
