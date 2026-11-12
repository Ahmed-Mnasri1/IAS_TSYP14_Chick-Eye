"""The wiring guide, the bench sketches, the README pin map and the Wokwi diagram must agree."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PINS_H = (ROOT / "firmware/tests_bench/include/bench_pins.h").read_text(encoding="utf-8")
README = (ROOT / "firmware/README.md").read_text(encoding="utf-8")
GUIDE = (ROOT / "docs/wiring/guide.md").read_text(encoding="utf-8")
SHOPPING = (ROOT / "docs/shopping_list.md").read_text(encoding="utf-8")
DIAGRAM = json.loads((ROOT / "docs/wiring/wokwi/diagram.json").read_text(encoding="utf-8"))

PINS = {m[0]: int(m[1]) for m in re.findall(r"PIN_(\w+) = (\d+);", PINS_H)}
WOKWI_NAME = {39: "VN"}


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
    assert PINS == {"SDA": 21, "SCL": 22, "ONEWIRE": 13, "FAN_PWM": 25, "RELAY": 26, "MAINS": 33,
                    "TACH": 34, "BATTERY": 39, "GSM_RX": 16, "GSM_TX": 17, "GSM_RST": 18}


@pytest.mark.parametrize("name", list(PINS))
def test_readme_and_guide_use_each_pin(name):
    assert f"GPIO{PINS[name]}" in README
    assert f"GPIO{PINS[name]}" in GUIDE


@pytest.mark.parametrize("name,part", [
    ("SDA", "s1:SDA"), ("SCL", "s1:SCL"), ("SDA", "s2:SDA"), ("SCL", "s2:SCL"), ("ONEWIRE", "ds:DQ"),
    ("FAN_PWM", "ledFan:A"), ("RELAY", "relay:IN"), ("MAINS", "mains:2"), ("TACH", "tach:CLK"),
    ("BATTERY", "batt:SIG"), ("GSM_RX", "gsm:D1"), ("GSM_TX", "gsm:D0"), ("GSM_RST", "gsm:D2"),
])
def test_wokwi_uses_the_same_pins(name, part):
    pin = PINS[name]
    assert f"esp:{WOKWI_NAME.get(pin, pin)}" in wokwi_net(part)


def test_wokwi_address_pins_select_two_different_addresses():
    assert "esp:GND.2" in wokwi_net("s1:AD0")
    assert "esp:3V3" in wokwi_net("s2:AD0")


def test_every_image_in_the_guide_exists_as_png_and_svg():
    images = re.findall(r"!\[[^\]]*\]\(([^)]+\.png)\)", GUIDE)
    assert len(images) == 8
    for img in images:
        assert (ROOT / "docs/wiring" / img).is_file()
        assert (ROOT / "docs/wiring" / img).with_suffix(".svg").is_file()


def test_every_bench_test_named_in_the_guide_exists():
    ini = (ROOT / "firmware/tests_bench/platformio.ini").read_text(encoding="utf-8")
    for env in re.findall(r"\*\*Test(?: \d)? ?: `(\w+)`", GUIDE):
        assert f"[env:{env}]" in ini


@pytest.mark.parametrize("text", [README, GUIDE, SHOPPING])
def test_removed_parts_stay_out_of_the_wiring(text):
    assert "ACS712" not in text and "MOSFET" not in text
