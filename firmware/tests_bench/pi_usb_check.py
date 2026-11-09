"""Checks the USB link from the Raspberry Pi, with the main firmware flashed on the ESP32.

Counts valid frames for 60 s and looks for a reboot of the ESP32 caused by opening the port.

    cd edge && .venv/bin/python ../firmware/tests_bench/pi_usb_check.py --port /dev/ttyUSB0
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import serial

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "edge"))
from spg.runtime.serial_link import decode_frame  # noqa: E402

BOOT_MARKS = (b"rst:0x", b"ets Jun", b"ets Jul")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/ttyUSB0")
    ap.add_argument("--seconds", type=int, default=60)
    a = ap.parse_args()
    good = bad = boots = 0
    with serial.Serial(a.port, 115200, timeout=1) as ser:
        end = time.monotonic() + a.seconds
        while time.monotonic() < end:
            line = ser.readline()
            if not line:
                continue
            if any(m in line for m in BOOT_MARKS):
                boots += 1
            env = decode_frame(line)
            if env is None:
                bad += 1
            else:
                good += 1
                print(env["t"], flush=True)
    print(f"trames valides : {good}, lignes ignorees : {bad}, redemarrages vus : {boots}")
    ok = good > 0 and boots == 0
    print("RESULTAT : OK" if ok else "RESULTAT : A VERIFIER")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
