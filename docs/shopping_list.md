# Pilot shopping list

For the pilot pen: 5 chicks, one zone (D1, provisional), one fan (D3, decided). Quantities are for one pen.
"Spare" is what we suggest buying on top, because a part failing during the 2 weeks stops the trial.

**What we buy (materiels/, 2026-11-20):** the pilot runs on a 12 V Li-ion battery, with no mains wiring.
The corrected wiring map is [`materiels/wiring_map.png`](../materiels/wiring_map.png), the wiring guide
[`docs/wiring/guide.md`](wiring/guide.md). The firmware's default build (`esp32dev`) matches this list.

**SMS go through an Android phone used as SMS gateway (D10, decided 2026-11-12):** SMSGate in local-server mode,
the ESP32 on the phone's Wi-Fi hotspot. Already tested: test SMS Delivered in about 1.5 s. No GSM module is bought.

## Parts on our wiring map

| Part | Reference | Qty | Spare | What it is for |
|---|---|---|---|---|
| Battery | 3S Li-ion pack, 12.6 V full, about 2,500 mAh or more (3 matched 18650 cells, same model and batch) | 1 | 0 | Feeds the fan and, through the buck, the ESP32 and sensors. About 15 h at 2,500 mAh (estimate, to measure at Gate 1 test 10) |
| BMS | 3S Li-ion BMS **with balancing**, 10 A or more | 1 | 1 | Over-charge, over-discharge and short-circuit protection. It cuts off only at 2.5–3.0 V per cell: the ESP32 warns much earlier |
| Fuse | Blade fuse holder and **3 A** fast fuses (not 10 A) | 1 | 3 fuses | At the pack's P+. 3 A protects the thin fan wires; 10 A would not |
| Fan | 12 V DC, 4-pin PWM with tachometer, 80 or 92 mm. Model to be recorded when bought | 1 | 1 | Exhaust ventilation, no direct draught on the chicks. The simulator assumes about 40 m³/h and 0.09 A (for example Arctic P8 PWM). Must turn at 20 % duty |
| Buck converter | LM2596 or XL4015, adjustable, 3 A | 1 | 1 | 12 V to 5.0 V for the ESP32. Set it to 5.0 V **before** connecting anything |
| Microcontroller | **ESP32-DevKitC V4** (ESP32-WROOM-32E), genuine | 1 | 1 | Safety loop, fan control, battery watch, SMS through the phone. Works alone if the Pi or the internet is lost. A clone may lack the USB diode D3 (guide, step 3) |
| T/RH sensor | SHT31 (GY-SHT31-D) | 1 | 1 | Control probe s1 at chick level, I²C 0x44, powered from 3V3 |
| T/RH sensor | DHT22 / AM2302, 3-pin module | 1 | 1 | Second probe s2, fused with the SHT31 so that a bad probe is detected. Powered from 3V3 |
| Edge computer | Raspberry Pi 4 Model B **8 GB** (already owned), 32 GB microSD | 1 | 0 | Agent, MQTT broker, log, cloud bridge, camera stream. The board is settled; where vision runs is D4, provisional |
| Pi cooling | Heatsinks plus a 5 V fan, or a heatsink case with a fan | 1 | 0 | Without a fan, the CPU reached 75 °C in under a minute of vision at 1 fps (`cv-feasibility/README.md`). Keep the Pi outside the heated box |
| Pi power | USB-C PD power bank, **5 V / 3 A**, 20,000 mAh | 1 | 0 | Its own supply, never joined to the buck's 5 V. About 15–20 h: recharge daily. Check `vcgencmd get_throttled` = `0x0` |
| USB cable | USB-A to micro-USB, data capable | 1 | 1 | ESP32 to Pi link, and flashing |

## Missing from the map: buy these too

| Part | Reference | Qty | Why |
|---|---|---|---|
| **Charger** | Li-ion **3S 12.6 V CC/CV** charger, 1 to 2 A, with a plug matching the pack | 1 | No charger on the map. Never a lead-acid charger or a plain 12 V adapter |
| NPN transistor | BC547 or 2N2222 | 2 | Drives the fan's PWM input, which is pulled up to 3.3–5 V inside the fan (guide, step 5) |
| Resistors | 1 kΩ × 2, 10 kΩ × 4, 47 kΩ × 1 | 1 set | NPN base, NPN base pull-up, tachometer pull-up, DHT22 pull-up if the module has none, battery divider (47 k / 10 k) |
| Capacitor | 100 nF ceramic | 2 | Across the divider's 10 kΩ |
| Common ground | Wago 221 (5-way) | 2 | One terminal block for every GND, taken from the BMS's P− |
| Enclosure | ABS IP65, about 200 × 120 × 75 mm, cable glands | 1 | Dust and damp. The pack outside the hot zone, never on the litter |
| Cabling | Dupont wires, 0.75 mm² cable for 12 V, breadboard, heat-shrink | 1 set | Connections |
| Pen | 80 × 60 cm, plywood and mesh | 1 | Houses the 5 chicks. Note its height: the simulator assumes 0.5 m |

## Phone SMS gateway (D10)

| Part | Qty | Note |
|---|---|---|
| An Android phone with a SIM that can send SMS, the SMSGate app (local server), its own charger | 1 | Not a purchase if a spare phone exists. The ESP32 joins its hotspot |

## Optional, not on the pilot

Each has a switch in `firmware/include/spg_hardware.h` (build `esp32dev_full`). Without them the firmware runs normally; the guide's appendix says what each one adds.

| Part | Without it |
|---|---|
| DS18B20 waterproof probe + 4.7 kΩ (D8) | `t_ref_c` is null; the KPIs use the control probes and say so |
| Relay module on the fan's 12 V | The fan cannot be fully stopped. No effect in normal use (never below 20 %), but `fan_stuck_on` cannot be raised |
| PC817 mains detector | No mains on the pilot: the pack voltage gives `power_loss`, `battery_low` and `battery_critical` instead |

## Decide with Ahmed before buying (to confirm at merge)

| Part | Why it waits |
|---|---|
| Camera and its mount | Vision on the Pi or on a laptop (D4, provisional). The app's Camera tab works today on Ahmed's recording; a USB UVC camera plugs into either |
| Laptop | Only if vision runs on it: must stay at the farm for the whole trial, and reach the Pi's broker |

## For the bench test

A multimeter, and an anemometer that reads 0.1 m/s or less (for the draught test in `docs/bench_gate1.md`).
