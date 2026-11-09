# firmware: ESP32 safety controller (PlatformIO)

C++ port of `edge/spg/controller/safety.py`, the tested Python reference. The native tests replay
every controller tick of every scenario and require the two to agree. Real drivers are ROADMAP Step 12.

| Path | Role |
|---|---|
| `lib/spg_safety/src/safety.{h,cpp}` | `SafetyController`: sensor validation, modes, hard limits, fan and power supervision, SMS (1:1 port) |
| `lib/spg_safety/src/spg_config.{h,cpp}` | config + age curve, parsed from JSON |
| `lib/spg_safety/src/hal.h` | HAL interfaces (T/RH, fan actuators, tachometer, mains, SMS, optional DS18B20 probes) |
| `lib/spg_safety/src/link.{h,cpp}` | Serial framing (D5 = wired, over USB): `<json>*<CRC16>\n`, line reader, loop watchdog |
| `lib/spg_safety/src/node.{h,cpp}` | everything the ESP32 does except hardware: dispatch, ticking, telemetry, clock sync from the heartbeat, alarm outbox |
| `src/main.cpp` | ESP32 entry point: link to the Pi on `Serial` (USB port, 115200), hardware task watchdog (10 s), **stub drivers** |
| `tests_bench/` | One small sketch per subsystem, for wiring step by step. See [`docs/wiring/guide.md`](../docs/wiring/guide.md) |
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

**Nothing here has been wired or tested yet.** The step-by-step guide with diagrams is
[`docs/wiring/guide.md`](../docs/wiring/guide.md). The pins come from `design_system.md` §3. Parts are in
[`docs/shopping_list.md`](../docs/shopping_list.md), and the bench procedure is in
[`docs/bench_gate1.md`](../docs/bench_gate1.md). The 230 V side must be wired by someone qualified.

```mermaid
flowchart LR
  MAINS["230 V AC"] --> PSU["LRS-35-12<br/>12 V"]
  MAINS --> PIPSU["Pi supply<br/>5.1 V"] --> PI["Raspberry Pi 4"]
  MAINS -. "sense" .-> PC817["PC817 module"]
  PSU --> FUSE["Fuse 2 A"] --> RELAY["Relay CH1, NO"] --> FAN["12 V 4-wire fan"]
  FUSE --> BUCK["Buck, set to 5.0 V"] --> TP["TP4056 + DW01"]
  TP <--> BAT["2 x 18650"]
  TP --> GSM["GSM module<br/>+ 1000 uF"]
  TP --> BOOST["MT3608, set to 5.0 V"]
  BOOST --> ESP["ESP32 VIN"]
  BOOST --> RELAY

  SHT["SHT31 x2<br/>0x44 and 0x45"] <-- "I2C: GPIO21, GPIO22" --> ESP
  DS["DS18B20 reference<br/>4.7 k to 3V3"] -- "1-Wire: GPIO13" --> ESP
  ESP -- "PWM: GPIO25" --> FAN
  FAN -- "tach: GPIO34, 10 k to 3V3" --> ESP
  ESP -- "IN1: GPIO26" --> RELAY
  PC817 -- "GPIO33" --> ESP
  ESP <-- "UART2 9600: GPIO17, GPIO16; RST GPIO18" --> GSM
  ESP <-- "USB, 115200" --> PI
```

Common ground is required between the 12 V supply, the ESP32 and the Pi: PWM and tachometer rely on it, and the USB cable carries it to the Pi. Take it from the TP4056's OUT−, never from B−.

### Pin map

| HAL interface (`lib/spg_safety/src/hal.h`) | Part | ESP32 pin | Notes |
|---|---|---|---|
| `THSensor` "s1" | SHT31, ADR to GND (0x44) | SDA GPIO21, SCL GPIO22, 3V3 | I²C 100 kHz, cable ≤ 1 m |
| `THSensor` "s2" | SHT31, ADR to VIN (0x45) | same bus | |
| `TempProbe` `ref_probe` | DS18B20 at chick level | GPIO13, 4.7 kΩ to 3V3 | KPIs only. `outdoor_probe` stays unused (D8) |
| `Actuator` fan | Fan PWM (blue) | GPIO25 | 25 kHz (LEDC), 3.3 V logic. If the fan's input reads above 3.6 V, add 1 kΩ in series |
| `Actuator` fan | Relay IN1 | GPIO26 | Active low, fan on the NO contact. Set PWM to minimum first, then close the relay |
| `Tachometer` | Fan tachometer (yellow) | GPIO34, 10 kΩ to 3V3 | Open collector, 2 pulses per turn: never pull it to 12 V. `fan_monitor` in `config/safety.yaml` decides when the fan counts as stopped |
| `PowerMonitor` | PC817 output | GPIO33 | 3V3 supply. Active level depends on the module: check it |
| `SmsModem` | GSM TXD, RXD, RST | GPIO16 (RX2), GPIO17 (TX2), GPIO18 | 9600 baud. Supply from the TP4056 output, **never** from the ESP32's 3V3 or 5V. Module depends on D10 |
| none (link to the edge) | Raspberry Pi USB-A | Micro-USB (`Serial`, through the CP2102N) | 115200 8N1, `/dev/ttyUSB0` on the Pi. Normal cable: do not cut its 5 V wire |
| **missing from the HAL** | Battery level | GPIO39 (ADC1) via 100 kΩ / 100 kΩ | Not read by the firmware yet |
| `THSensor` fallback (optional) | DHT22 | GPIO4, 10 kΩ to 3V3 | Read at most every 2 s |

Reserved for a second fan: PWM GPIO32, tachometer GPIO35, relay GPIO27. Boot-strapping pins (0, 2, 5, 12, 15) are left free.

**Power.** The LRS-35-12 feeds the fan through the relay, and a buck converter feeds the TP4056. The ESP32's 5V pin and the
relay run from the MT3608. The GSM module runs directly from the battery, so an SMS can still leave during a power cut.

## Not done yet

* `pio run -e esp32dev` has **not been compiled**. It needs the ESP32 toolchain, a download of
  several hundred MB. The library builds natively with `-Wall`; `main.cpp` is thin glue.
* Real drivers and wiring checks on the bench: Step 12 (Gate 1).
* The config is compiled in. Updating it at runtime over the link and keeping it in NVS is still open.
