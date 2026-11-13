# 📦 Prototype list: the Chick-Eye demo box

A wooden box that shows the whole Chick-Eye loop on a table: **cameras see the "flock", sensors explain why, the system acts on temperature, and the cameras check the result.** There are no live birds: yellow pompoms or toy chicks stand in for the chickens, and the detector is fine-tuned on them.

This list is for the **demo box**. The pilot pen with 5 real chicks keeps its own list in [docs/shopping_list.md](docs/shopping_list.md), and its wiring in [docs/wiring/guide.md](docs/wiring/guide.md). Both use the same ESP32, sensors, fan and pins, so parts bought for one serve the other.

> Status (13 Nov 2026): **proposal**. Nothing is bought yet. The heater (decision P1 below) must be agreed with Ala before buying it.

---

## ⚖️ 1. Decisions to settle first

| # | Question | Options | Proposal |
|---|---|---|---|
| **P1** | Does the box heat? | **A.** Fan only, as decided for the pilot ([ROADMAP.md](ROADMAP.md): "one fan only, no heater"). In the cold, the system keeps minimum ventilation and alerts the farmer. <br>**B.** Add a 12 V PTC heater on the second relay channel. | Buy the heater (cheap), and start the demo with **A**, which the current code already does. Move to **B** only if there is time: today the HAL accepts only fans (`ACTUATOR_KINDS = ("fan",)` in `edge/spg/controller/hal.py`), so a heater needs safety rules in `controller/safety.py`, firmware and agent support first. |
| **P2** | Where does vision run? | Pi (benchmarked: about 1 to 2 fps) or a laptop (D4, provisional) | **Pi.** The "chicks" are large in the image, so 320 to 480 px is enough (about 2 fps on the Pi 4). |
| **P3** | How many cameras? | 1 to 3 | **2 USB webcams** in opposite top corners. Two is the minimum to demo the cross-check and "one camera lost, the system keeps going". |

**Not a heater-cooler (Peltier) module.** It draws 5 to 6 A at 12 V, needs a reversing driver and large heatsinks on both sides, and real barns do not use one. Fan plus heater is how barns work.

**The camera never decides alone.** It proposes a bounded correction, the sensors confirm the cause, and the ESP32 enforces the safe limits, as in [design_system.md](design_system.md). If the Pi or a camera fails, the ESP32 keeps a basic thermostat running.

---

## 🛒 2. Parts

### 2.1 Control and safety (ESP32 side)

Same parts as the pilot list, except where marked.

| Part | Reference | Qty | For |
|---|---|---|---|
| Microcontroller | ESP32-DevKitC-32E (WROOM-32) | 1 + 1 spare | Safety thermostat, fan, sensors. Keeps running without the Pi |
| T/RH sensor | SHT31 (GY-SHT31-D) | 2 | One at each end of the box. Two sensors let the controller spot a faulty one |
| Reference probe | DS18B20, waterproof, + 4.7 kΩ resistor | 1 | Independent temperature, for the KPIs only |
| Fan | 12 V DC, 4-pin PWM with tachometer, 80 or 92 mm | 1 | Exhaust. The tachometer detects a stopped fan |
| Relay | 2-channel 5 V optocoupled module | 1 | Channel 1: fan. Channel 2: heater (P1-B) |
| **Heater** (P1-B) | **12 V PTC air heater, about 20 to 30 W** | 1 | Heating. A PTC element limits its own temperature. Mount it on a small metal plate, never directly on the wood |
| 12 V supply | **12 V, 5 A** (for example Mean Well LRS-50-12 or LRS-75-12) | 1 | Fan and heater. **The pilot's LRS-35-12 (3 A) is too small once a heater is added.** Without a heater, the LRS-35-12 is enough |
| Buck converter | LM2596 or MP1584, set to 5.0 V **before** connecting | 1 | 12 V to 5 V for the ESP32 and the relay |
| 12 V fuse | Inline holder + fuse (4 A with heater, 2 A without) | 1 | Protects the 12 V line |
| Resistors | 10 kΩ × 2, 33 kΩ × 1, 4.7 kΩ × 1 | 1 set | Tachometer pull-up, 12 V power-cut divider (section 3), DS18B20 pull-up |
| USB cable | USB-A to micro-USB, data capable | 1 | ESP32 to Pi link and flashing |
| Cabling | Breadboard, Dupont wires, Wago 221, terminal blocks | 1 set | Connections |

### 2.2 Vision (Pi side)

| Part | Reference | Qty | For |
|---|---|---|---|
| Edge computer | Raspberry Pi 4 Model B 8 GB + 32 GB microSD | 1 | **Already owned.** Vision, MQTT broker, log, cloud bridge |
| Pi cooling | Heatsink case with a small fan | 1 | **Needed.** Our fanless Pi reached 75 °C in open air during the benchmark. Keep the Pi **outside** the heated box |
| Cameras | USB webcam, 720p or 1080p, **wide angle**, UVC (plug and play on Linux) | 2 | One in each of two opposite top corners, both seeing the whole floor. The Pi 4 has only one camera port, so use USB |
| Third view (optional) | Raspberry Pi Camera on the CSI port | 0 or 1 | Overhead view |
| Lighting | White LED strip, 5 V or 12 V | 1 | Steady light makes detection reliable and the demo repeatable |
| Pi power | Official 15 W USB-C supply. For a portable stand: a USB-C PD power bank that delivers **5 V / 3 A** | 1 | Many power banks give only 5 V / 2.4 A: the Pi then under-volts (check `vcgencmd get_throttled` = `0x0`). A power bank cannot run the heater |

### 2.3 The box and the "flock"

| Part | Qty | For |
|---|---|---|
| Plywood box, about 60 × 40 × 40 cm | 1 | The "barn". Fan on one short side, a row of air-inlet holes on the opposite side, like tunnel ventilation |
| Clear acrylic front or lid | 1 | Judges can see inside. A lid also keeps the heat in, so changes show in minutes |
| Yellow pompoms or small toy chicks | 20 to 30 | The flock. They look more like chicks on camera than coloured cubes |
| Light, plain floor (cardboard or vinyl) | 1 | Good contrast with the chicks |
| Camera brackets | 2 | Hold the webcams firmly. A camera that moves breaks the floor calibration |

### 2.4 Not needed for the box

| Part | Why not |
|---|---|
| 230 V mains detector (PC817) | No mains wiring on a demo stand. The ESP32 watches the 12 V line instead (section 3) |
| GSM module, SIM, 18650 UPS | Power cuts are not the core story. Alerts go to the app; SMS for the pilot goes through the phone gateway (D10) |
| Second DS18B20 | Optional |
| DHT22 | Only a fallback if an SHT31 is missing |

---

## 🔌 3. Wiring changes from the pilot guide

Everything else follows [docs/wiring/guide.md](docs/wiring/guide.md): SHT31 on GPIO21/22 (addresses 0x44 and 0x45), DS18B20 on GPIO13, fan PWM on GPIO25, tachometer on GPIO34, relay channel 1 on GPIO26.

| Change | Pin | Note |
|---|---|---|
| Heater relay (P1-B) | Relay IN2 → **GPIO27** | GPIO27 is already reserved for a second relay channel in the guide |
| Power-cut sense on the 12 V line | 12 V → **33 kΩ** → **GPIO33** → **10 kΩ** → GND | About 2.8 V when the 12 V is present, 0 V when it is cut. Replaces the 230 V module. Build with `-DSPG_MAINS_PRESENT_LEVEL=HIGH` (the default in `firmware/platformio.ini` is `LOW`, for the PC817 module). Measure the pin voltage before connecting: **never above 3.3 V** |
| No GSM | GPIO16/17/18 and GPIO39 stay free | |

**Virtual try (13 Nov 2026, not yet simulated):** [docs/wiring/wokwi-box/](docs/wiring/wokwi-box/) has the same pins in [Wokwi](https://wokwi.com). Create an ESP32 project there, paste `diagram.json` and `sketch.ino`, and add `libraries.txt`. Click the DS18B20 to change the temperature: below 24 °C the heater LED lights, above 28 °C the fan goes to 100 %. The slide switch cuts the "12 V". The sketch is a small demo thermostat, not the real firmware.

**Interactive 3D model:** **[open the demo box in 3D](https://claude.ai/artifact/Xx9aZABzKzrVvBdL5ae2n3)**. Drag to look around, tap a part to see what it does, and play the demo script of section 5 scene by scene. The page's source is in [docs/prototype/web/](docs/prototype/web/).

**3D animation:** [docs/prototype/](docs/prototype/) holds the Blender scene of the box (`chickeye_box.blend`), the script that builds it (`make_box_animation.py`) and the rendered video of the demo script in section 5.

---

## 🎯 4. Fine-tuning the detector on the box

1. Fix the webcams and the lights first. The model learns these exact views, so the corner angles are not a problem as long as the cameras do not move afterwards.
2. Take **150 to 300 photos** from each webcam: chicks clustered, spread out, along the walls, one alone; lights on and dimmed; with and without a hand in the picture.
3. Label one class, `chick`, with a box tool (Label Studio or Roboflow).
4. Fine-tune from `cv-feasibility/model/yolo11n_multisource.pt` on Colab, then export to NCNN for the Pi, as in [cv-feasibility/README.md](cv-feasibility/README.md).
5. Keep 20 % of the photos aside to measure the accuracy, and re-check the Pi speed with `cv-feasibility/scripts/pi_benchmark.py`.

---

## 🎬 5. Demo script

The pompoms do not react to heat: the presenter arranges the flock, and the system reacts. Each step shows one feature.

| # | Presenter | System |
|---|---|---|
| 1 | Pushes the chicks into a tight cluster; the box is cool | Huddling + low temperature: **heats** (P1-B), or minimum ventilation + alert (P1-A) |
| 2 | Spreads the chicks along the walls; the box is warm | Spreading + high temperature: **ventilates** |
| 3 | Clusters the chicks while the temperature is normal | **Does not act.** Alerts the farmer that the behaviour is not explained by the climate. This is why the sensors matter |
| 4 | Leaves one chick alone and still while moving the others | **Red box and alert on the app** for a single odd chicken |
| 5 | Unplugs one webcam | The other camera still covers the floor; the app shows a camera fault |
| 6 | Unplugs the Pi | **The ESP32 keeps thermostat control** on its own |
| 7 | Unplugs the 12 V supply | The ESP32 detects the cut and raises an alarm |

---

## 🏭 6. From the box to a real barn

| Area | Demo box | Real barn |
|---|---|---|
| Cameras | 2 USB webcams | Waterproof IP cameras with **infrared for night**, overhead at 2.5 to 3 m, one per zone, powered over the network cable (PoE). Or the farm's **existing security cameras**. Mount them all the same way: the model does much worse on angles it has not seen |
| Vision computer | Pi 4 | Pi 4 for about 4 cameras taken in turn. **Pi 5 + Hailo** for more cameras or per-bird tracking. Sealed, cooled enclosure |
| Sensors | 2 × SHT31 | Several per zone, in **filter caps against dust and ammonia** |
| Actuators | 12 V fan (+ PTC heater) | Barn fans, heaters or brooders, cooling pads or foggers, air inlets, switched through **contactors or solid-state relays**, never directly by the ESP32. Cheapest: send setpoint corrections to the farm's **existing climate controller** instead of replacing it |
| Safety | ESP32 thermostat, 12 V cut sense | Same, plus the **230 V mains detector**, SMS (phone gateway, or a GSM module after a coverage check) and a **UPS** for the ESP32 and the SMS path |
| Network | USB and Wi-Fi | **Ethernet** where possible: metal barns weaken Wi-Fi |
| Power | Adapter, power bank | Mains, with a UPS for the controller and ideally the Pi |

---

## ✅ 7. Shopping summary

**Already owned:** Raspberry Pi 4 8 GB.

**Buy (shared with the pilot list):** ESP32 × 2, SHT31 × 2, DS18B20 × 1, 4-pin PWM fan × 1, 2-channel relay × 1, buck converter × 1, fuse and holder, resistors, USB cable, cabling.

**Buy for the box:** 12 V 5 A supply, 12 V PTC heater (P1), USB wide-angle webcams × 2, Pi heatsink case with fan, LED strip, pompoms or toy chicks, plywood, acrylic sheet, camera brackets. Optional: a 5 V / 3 A USB-C PD power bank.

**Skip for the box:** 230 V detector, GSM module, SIM, 18650 UPS, DHT22.
