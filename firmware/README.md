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
PATH="/c/msys64/ucrt64/bin:$PATH" ../edge/.venv/Scripts/pio test -e native   # 35 cases, ~45 s
```

| Suite | What |
|---|---|
| `test_vectors` | every scenario in `edge/scenarios`, more than 220,000 ticks. Must match the Python reference exactly: mode, fan %, fused T/RH, status, overrides, alarms, transitions, SMS. Floats are exchanged as hex strings, so nothing is lost. A planted bug (heat-emergency hysteresis 1.0 → 0.9 °C) is caught in 3 scenarios. |
| `test_safety_unit` | boot to minimum ventilation, fallback on agent silence, cold lockout in manual, heat emergency, DS18B20 85.0 °C rejected, the generated farm config parses |
| `test_node` | framing in/out, telemetry every 10 s with the schema fields, clock and age from the heartbeat, corrupt and foreign frames ignored, alarm outbox and re-send |
| `test_link` | CRC check value, golden frames (shared with Python), corruption, CRLF, over-long lines, loop watchdog |

## Wiring (Step 12, prepared without hardware)

**Nothing here has been wired or tested yet.** The pins come from `design_system.md` §3, and match
`src/main.cpp` for the UART. Parts are in [`docs/shopping_list.md`](../docs/shopping_list.md), and the bench
procedure is in [`docs/bench_gate1.md`](../docs/bench_gate1.md). The 230 V side must be wired by someone qualified.

```mermaid
flowchart LR
  MAINS["230 V AC"] --> PSU["LRS-35-12<br/>12 V"]
  MAINS --> PIPSU["Pi supply<br/>5.1 V"] --> PI["Raspberry Pi 4"]
  MAINS -. "sense" .-> PC817["PC817 module"]
  PSU --> ACS["ACS712<br/>in series"] --> RELAY["Relay CH1, NO"] --> FAN["12 V 4-wire fan"]
  PI -- "USB-A 5 V" --> TP["TP4056 + DW01"]
  TP <--> BAT["2 x 18650"]
  TP --> GSM["GSM module<br/>+ 1000 uF"]
  TP --> BOOST["MT3608, set to 5.0 V"]
  BOOST --> ESP["ESP32 VIN"]
  BOOST --> RELAY
  BOOST --> ACS

  SHT["SHT31 x2<br/>0x44 and 0x45"] <-- "I2C: GPIO21, GPIO22" --> ESP
  DS["DS18B20 reference<br/>4.7 k to 3V3"] -- "1-Wire: GPIO13" --> ESP
  ESP -- "PWM: GPIO25" --> FAN
  FAN -- "tach: GPIO34, 10 k to 3V3" --> ESP
  ESP -- "IN1: GPIO26" --> RELAY
  ACS -- "OUT via 10 k / 20 k: GPIO36" --> ESP
  PC817 -- "GPIO33" --> ESP
  ESP <-- "UART2 9600: GPIO17, GPIO16; RST GPIO18" --> GSM
  ESP <-- "UART 115200: TX GPIO23, RX GPIO19" --> PI
```

Common ground is required between the 12 V supply, the ESP32 and the Pi: PWM, tachometer and UART all rely on it.

### Pin map

| HAL interface (`lib/spg_safety/src/hal.h`) | Part | ESP32 pin | Notes |
|---|---|---|---|
| `THSensor` "s1" | SHT31, ADR to GND (0x44) | SDA GPIO21, SCL GPIO22, 3V3 | I²C 100 kHz, cable ≤ 1 m |
| `THSensor` "s2" | SHT31, ADR to VIN (0x45) | same bus | |
| `TempProbe` `ref_probe` | DS18B20 at chick level | GPIO13, 4.7 kΩ to 3V3 | KPIs only. `outdoor_probe` stays unused (D8) |
| `Actuator` fan | Fan PWM (blue) | GPIO25 | 25 kHz (LEDC), 3.3 V logic: check that the fan accepts it |
| `Actuator` fan | Relay IN1 | GPIO26 | Active low, fan on the NO contact. Set PWM to minimum first, then close the relay |
| `CurrentSensor` | ACS712 OUT | GPIO36 (ADC1) via 10 kΩ / 20 kΩ | 5 V supply, 2.5 V at zero current, 185 mV/A before the divider |
| `PowerMonitor` | PC817 output | GPIO33 | 3V3 supply. Active level depends on the module: check it |
| `SmsModem` | GSM TXD, RXD, RST | GPIO16 (RX2), GPIO17 (TX2), GPIO18 | 9600 baud. Supply from the TP4056 output, **never** from the ESP32's 3V3. Module depends on D10 |
| none (link to the edge) | Raspberry Pi UART | TX GPIO23 → Pi GPIO15, RX GPIO19 ← Pi GPIO14 | 115200 8N1. Disable the Pi's serial console |
| **missing from the HAL** | Fan tachometer (yellow) | GPIO34, 10 kΩ to 3V3 | Open collector: never pull it to 12 V |
| **missing from the HAL** | Battery level | GPIO39 (ADC1) via 100 kΩ / 100 kΩ | Not read by the firmware yet |
| `THSensor` fallback (optional) | DHT22 | GPIO4, 10 kΩ to 3V3 | Read at most every 2 s |

Reserved for a second fan: PWM GPIO32, tachometer GPIO35, relay GPIO27. Boot-strapping pins (0, 2, 5, 12, 15) are left free.

**The HAL needs one change before Gate 1:** it has no tachometer interface. Fan-stopped detection uses
`CurrentSensor` and `fan_monitor.amps_per_pct` (2 A at 100 %), and a 0.09 A fan is too small for an ACS712.

## Not done yet

* `pio run -e esp32dev` has **not been compiled**. It needs the ESP32 toolchain, a download of
  several hundred MB. The library builds natively with `-Wall`; `main.cpp` is thin glue.
* Real drivers and wiring checks on the bench: Step 12 (Gate 1).
* The config is compiled in. Updating it at runtime over the link and keeping it in NVS is still open.
