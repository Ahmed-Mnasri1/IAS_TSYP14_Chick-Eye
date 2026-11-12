# Pilot shopping list

For the pilot pen: 5 chicks, one zone (D1, provisional), one fan (D3, decided). Quantities are for one pen.
"Spare" is what we suggest buying on top, because a part failing during the 2 weeks stops the trial.

**No GSM module for the pilot (D10, decided 2026-11-12).** SMS go through an Android phone used as SMS gateway (SMSGate, local server), already tested: test SMS Delivered in about 1.5 s. Farm coverage was not checked; a GSM module stays a later option.

## Parts you listed

| Part | Reference | Qty | Spare | What it is for |
|---|---|---|---|---|
| Microcontroller | ESP32-DevKitC-32E | 1 | 1 | Safety loop, fan control, power-cut detection, SMS. Works alone if the Pi or the internet is lost |
| Temperature and humidity sensor | SHT31 (GY-SHT31-D) | 2 | 1 | Regulation at chick level. Two probes let the controller detect a bad one |
| Reference probe | DS18B20, waterproof | 1 | 1 | Independent temperature at chick level, for the KPIs only (D8). Never used for regulation |
| Fan | 12 V DC, 4-pin PWM with tachometer, 80 or 92 mm. Model to be recorded when bought | 1 | 1 | Exhaust ventilation, no direct draught on the chicks. The simulator assumes about 40 m³/h and 0.09 A (for example Arctic P8 PWM). Check that it accepts 3.3 V PWM and turns at 20 % duty |
| Mains detector | 230 V AC optocoupler module, PC817 | 1 | 1 | Instant detection of a power cut |
| Phone SMS gateway (D10) | An Android phone with a SIM that can send SMS, the SMSGate app (local server), its own charger | 1 | 0 | Alert SMS for the pilot: the ESP32 joins its Wi-Fi hotspot. Not a purchase if a spare phone exists |
| GSM module (later option, not for the pilot) | SIM800L EVB (2G) or A7670E (4G), plus a prepaid SIM | 0 | 0 | Alert SMS with no phone, after a coverage check at the farm |
| Small UPS for the controller | 2 × 18650 (Samsung INR18650-26J), TP4056 with DW01, MT3608, 1000 µF capacitor | 1 set | 1 × 18650 | Keeps the ESP32 and the modem alive during a cut so that the SMS goes out. About 30 h estimated, to measure. It does **not** power the fan or the Pi |

## Also needed for this wiring

| Part | Reference | Qty | What it is for |
|---|---|---|---|
| Relay | 2-channel 5 V optocoupled module (SRD-05VDC-SL-C) | 1 | Cuts the fan's 12 V. Only one channel is used |
| 12 V supply | Mean Well LRS-35-12 | 1 | Fan and, through the buck converter, the controller |
| Buck converter | LM2596 or MP1584 module, adjustable, 2 A or more | 1 | 12 V to 5.0 V, feeds the TP4056 charger. Set it to 5.0 V **before** connecting anything |
| 12 V fuse | Inline holder and 2 A fuse | 1 | Protects the 12 V line |
| USB cable | USB-A to micro-USB, data capable | 1 | ESP32 to Raspberry Pi link, and flashing |
| Edge computer | Raspberry Pi 4, 2 GB, 32 GB microSD, official 15 W supply | 1 | Agent, MQTT broker, log, cloud bridge (D4, provisional) |
| Fallback T/RH sensor (optional) | DHT22 / AM2302 | 1 | Only if an SHT31 is missing |
| Resistors | 10 kΩ × 3, 20 kΩ × 1, 100 kΩ × 2, 4.7 kΩ × 1, 1 kΩ × 1 | 1 set | Tachometer pull-up, battery divider, DS18B20 pull-up, bare SIM800L divider if used, PWM protection if the fan's input reads above 3.6 V |
| Enclosure | ABS IP65, about 200 × 120 × 75 mm, cable glands | 1 | Protects the electronics from dust and damp |
| Mains protection | Fuse or breaker, if the farm has none on that line | 1 | Protects the 230 V side |
| Cabling | Dupont wires, 0.75 mm² cable, Wago 221, breadboard, sleeving | 1 set | Connections |
| Pen | 80 × 60 cm, plywood and mesh | 1 | Houses the 5 chicks. Note its height: the simulator assumes 0.5 m |

## Decide with Ahmed before buying (to confirm at merge)

| Part | Why it waits |
|---|---|
| Camera and its mount | With vision on a laptop (D4, provisional), the Pi's CSI camera may not be the right one: a USB camera would plug into the laptop |
| Laptop | Must stay at the farm for the whole trial, and reach the Pi's broker |

## For the bench test

A multimeter, a USB-UART adapter, and an anemometer that reads 0.1 m/s or less (for the draught test in `docs/bench_gate1.md`).
