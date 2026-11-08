# firmware: ESP32 safety controller (PlatformIO)

C++ port of `edge/spg/controller/safety.py`, the tested Python reference. The native tests replay
every controller tick of every scenario and require the two to agree. Real drivers are ROADMAP Step 12.

| Path | Role |
|---|---|
| `lib/spg_safety/src/safety.{h,cpp}` | `SafetyController`: sensor validation, modes, hard limits, fan and power supervision, SMS (1:1 port) |
| `lib/spg_safety/src/spg_config.{h,cpp}` | config + age curve, parsed from JSON |
| `lib/spg_safety/src/hal.h` | HAL interfaces (T/RH, fan actuators, current, mains, SMS, optional DS18B20 probes) |
| `lib/spg_safety/src/link.{h,cpp}` | UART framing (D5 = wired UART): `<json>*<CRC16>\n`, line reader, loop watchdog |
| `lib/spg_safety/src/node.{h,cpp}` | everything the ESP32 does except hardware: dispatch, ticking, telemetry, clock sync from the heartbeat, alarm outbox |
| `src/main.cpp` | ESP32 entry point: Serial2 (RX GPIO19, TX GPIO23, 115200), hardware task watchdog (10 s), **stub drivers** |
| `include/spg_config_json.h` | generated from `config/*.yaml` by `edge/tools/export_firmware_config.py` |

The Pi side of the link is `edge/spg/runtime/serial_link.py`. It uses the same framing and the
same golden test values, and bridges serial ↔ MQTT as the `esp32-z1` user.

## Tests (no hardware)

Needs a host `g++` (Windows: MSYS2 `ucrt64` on `PATH`) and PlatformIO (`pip install platformio`,
already in `edge/.venv`).

```bash
cd edge && .venv/Scripts/python tools/export_vectors.py        # ~45 s, ~110 MB, git-ignored
cd ../firmware
PATH="/c/msys64/ucrt64/bin:$PATH" ../edge/.venv/Scripts/pio test -e native   # 32 cases, ~45 s
```

| Suite | What |
|---|---|
| `test_vectors` | 11 scenarios, about 220,000 ticks. Must match the Python reference exactly: mode, fan %, fused T/RH, status, overrides, alarms, transitions, SMS. Floats are exchanged as hex strings, so nothing is lost. A planted bug (heat-emergency hysteresis 1.0 → 0.9 °C) is caught in 3 scenarios. |
| `test_safety_unit` | boot to minimum ventilation, fallback on agent silence, cold lockout in manual, heat emergency, DS18B20 85.0 °C rejected, the generated farm config parses |
| `test_node` | framing in/out, telemetry every 10 s with the schema fields, clock and age from the heartbeat, corrupt and foreign frames ignored, alarm outbox and re-send |
| `test_link` | CRC check value, golden frames (shared with Python), corruption, CRLF, over-long lines, loop watchdog |

## Not done yet

* `pio run -e esp32dev` has **not been compiled**. It needs the ESP32 toolchain, a download of
  several hundred MB. The library builds natively with `-Wall`; `main.cpp` is thin glue.
* Real drivers and wiring checks on the bench: Step 12 (Gate 1).
* The config is compiled in. Updating it at runtime over the link and keeping it in NVS is still open.
