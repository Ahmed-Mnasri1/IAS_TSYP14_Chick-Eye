# Gate 1 bench test: safety validated, no animals

**Status: not run. Fill in as you go.** Gate 1 must pass before any chick arrives (`docs/design/pilot-pen-design.fr.md` §9).

| | |
|---|---|
| Date(s) | |
| Tested by | |
| Firmware commit | |
| Config commit (`config/*.yaml`) | |
| Fan model and measured current at 100 % | |
| SMS gateway phone, SIM operator and SMSGate version (D10) | |
| Build env and `HW:` line printed at boot | `esp32dev`: |

**Safety.** The pilot runs on a 3S Li-ion pack (no mains). Fuse 3 A at P+, sensors and pull-ups on 3V3 only, the buck's 5 V never joined to the power bank's 5 V: `docs/wiring/guide.md`, section 0. Disconnect the pack (pull the fuse) before touching the wiring.

**How to record.** Give n for every rate, and record every failure with its cause. With no failure in n trials, the upper bound on the failure rate is about 3/n (30 % for n = 10).

Timings expected from `config/safety.yaml` and `config/farm.yaml`: power-loss debounce 2 s, battery alarms after 30 s below the limit (11.1 V low, 10.5 V critical), fan fault delay 20 s, agent command TTL 120 s, edge timeout 90 s, SMS when the app is unreachable after 30 s, SMS when unacknowledged after 120 s.

## Before starting

| Check | Result | Notes |
|---|---|---|
| Common ground from the BMS's P− (never B−) to the buck, the fan and the ESP32 | | |
| Fuse 3 A at P+ | | |
| Pack voltage at P+ / P− (11 to 12.6 V), and the charger stops at 12.6 V | | Measured: V |
| Buck output set to 5.0 V, before connecting the ESP32 | | Measured: V |
| SHT31 and DHT22 powered from 3V3; DHT22 DATA ≤ 3.3 V | | |
| Fan PWM through the NPN stage; fan speed rises with the PWM % | | |
| Battery divider: midpoint ≤ 2.6 V, `battery` sketch within 0.1 V of the multimeter | | Read: V / meter: V |
| USB diode test (guide, step 3): under 1 V on the cable's 5 V | | Measured: V |
| `pio run -e esp32dev` compiles | | |
| Real SMS numbers come from `config/secrets.local.yaml`, not a committed file | | |
| Real drivers replace the stubs in `firmware/src/main.cpp`, including the tachometer | | Required for test 3 |
| Wiring steps and tests of `docs/wiring/guide.md` all passed | | |

## Tests

### 1. Boot goes to minimum ventilation (n ≥ 10)

Power up the ESP32 with the Pi off (insert the fuse). Pass: the fan stays at or below minimum ventilation during the boot (the NPN's base pull-up holds the PWM low until the firmware runs) and never spins at 100 %.

| Trial | Fan slow during boot? | Fan % after boot | Peak seen | Pass? |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |
| 6 | | | | |
| 7 | | | | |
| 8 | | | | |
| 9 | | | | |
| 10 | | | | |

### 2. 12 V supply cuts and low battery (n ≥ 10 cuts, n ≥ 3 per battery level)

**Cuts.** With the Pi on and the USB cable in (the ESP32 stays up on the Pi's USB through the diode D3), pull the fuse. Pass: every cut detected as `power_loss` ("12 V supply lost"), no `fan_stopped` on top, and an SMS received through the phone gateway. Target: under 60 s.

| Trial | Cut at | Detected at | SMS received at | Delay (s) | Only power_loss? | Recovered? |
|---|---|---|---|---|---|---|
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |
| 4 | | | | | | |
| 5 | | | | | | |
| 6 | | | | | | |
| 7 | | | | | | |
| 8 | | | | | | |
| 9 | | | | | | |
| 10 | | | | | | |

Detected: __ / n. SMS received: __ / n. Median delay: __ s. Maximum: __ s.

**Battery levels.** Replace the pack by an adjustable bench supply (current limit 1 A) on P+ / P−. Pass: `battery_low` pushed to the app after 30 s at 11.0 V; `battery_critical` with an SMS after 30 s at 10.4 V; both clear above the limit + 0.3 V; the fan never changes.

| Level | Trial | Set at (V) | Telemetry battery_v | Alarm | After (s) | App? | SMS? | Cleared at (V) |
|---|---|---|---|---|---|---|---|---|
| Low, 11.0 V | 1 | | | | | | | |
| Low | 2 | | | | | | | |
| Low | 3 | | | | | | | |
| Critical, 10.4 V | 1 | | | | | | | |
| Critical | 2 | | | | | | | |
| Critical | 3 | | | | | | | |

### 3. Blocked fan (n ≥ 5)

Block the blades gently, or unplug the fan's +12 V wire (not the fuse: that is test 2). Do not hold a running fan by hand. Pass: `fan_stopped` raised and an SMS sent.

| Trial | Blocked at | Alarm at | Delay (s, target about 20) | App alert? | SMS at | Cleared after the fault was removed? |
|---|---|---|---|---|---|---|
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |
| 4 | | | | | | |
| 5 | | | | | | |

### 4. Unplugged probes (n ≥ 3 each)

| Case | Trial | Status reported | Fan behaviour | Alarm | SMS? | Pass? |
|---|---|---|---|---|---|---|
| s1 (SHT31) unplugged: keeps the DHT22, degraded | 1 | | | | | |
| s1 unplugged | 2 | | | | | |
| s1 unplugged | 3 | | | | | |
| s2 (DHT22) unplugged: keeps the SHT31, degraded after 10 s | 1 | | | | | |
| s2 unplugged | 2 | | | | | |
| s2 unplugged | 3 | | | | | |
| Both unplugged: holds last %, never below minimum, critical alarm | 1 | | | | | |
| Both unplugged | 2 | | | | | |
| Both unplugged | 3 | | | | | |
| No DS18B20 on the pilot: `t_ref_c` null in telemetry, regulation unchanged | 1 | | | | | |

### 5. Pi unplugged, then back (n ≥ 5)

Pass: falls back to the thermostat (mode A) after the 120 s TTL, SMS once the edge has been silent 90 s, returns to AUTO after 2 good commands.

| Trial | Pi off at | FALLBACK at | Delay (s) | Fan follows the thermostat? | SMS? | Pi on at | AUTO at |
|---|---|---|---|---|---|---|---|
| 1 | | | | | | | |
| 2 | | | | | | | |
| 3 | | | | | | | |
| 4 | | | | | | | |
| 5 | | | | | | | |

### 6. Internet cut (n ≥ 3)

Pass: fan unaffected, the app shows "Farm offline" after 180 s, nothing lost after the link returns, alerts reach the farmer by SMS meanwhile.

| Trial | Duration (s) | Fan unchanged? | Banner at (s) | Data caught up? | SMS during the cut? |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |

### 7. Manual, then back to automatic (n ≥ 3)

Sign in with the `farmer` account. Pass: manual is applied and confirmed, the cold lockout still applies in manual, and "back to automatic" returns to AUTO.

| Trial | Manual % | Tap to applied (s) | Cold lockout held? | Tap to AUTO (s) |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |

### 8. Cold and heat alarms (n ≥ 3 each)

Warm or cool the probes (no flame; a hair dryer at a distance, or an ice pack in a bag). Age target: __ °C.

| Case | Trial | Threshold | Reading at alarm | Fan response | App? | SMS? |
|---|---|---|---|---|---|---|
| Cold emergency (target − 4): fan at minimum | 1 | | | | | |
| Cold emergency | 2 | | | | | |
| Cold emergency | 3 | | | | | |
| Heat emergency (target + 5, or > 35 °C): fan at 100 % | 1 | | | | | |
| Heat emergency | 2 | | | | | |
| Heat emergency | 3 | | | | | |

### 9. Minimum ventilation calibration (empty pen)

Pass: the fan starts and keeps turning at the chosen duty, and air speed at chick level stays at or below 0.15 m/s. If 20 % fails, update `min_vent_pct` in `config/age_curve.yaml` and repeat tests 1 and 3.

| PWM % | Starts from rest? | Tach (rpm) | Air speed at chick level, near the inlet (m/s) | Far from the inlet (m/s) | Measured flow (m³/h), if possible |
|---|---|---|---|---|---|
| 10 | | | | | |
| 15 | | | | | |
| 20 | | | | | |
| 30 | | | | | |
| 50 | | | | | |
| 100 | | | | | |

Lowest stable duty: __ %. Chosen minimum ventilation: __ %. Pen height: __ m. Simulator values to update in `config/farm.yaml`: flow, height.

### 10. Battery runtime and charging

| Check | Result |
|---|---|
| Full pack (12.6 V), fan at minimum ventilation: time to `battery_low` (estimate about 15 h at 2,500 mAh) | __ h |
| Time from `battery_low` to `battery_critical`, and from `battery_critical` to the BMS cut-off | __ h / __ h |
| SMS still sent at `battery_critical` | |
| Charger on while running: charge ends at 12.6 V, nothing resets, cells balanced (each within 0.05 V) | |
| Power bank: Pi runtime on a full charge; does the Pi reboot when the power bank is plugged in to charge? | __ h / yes / no |

### 11. Watchdog and link

| Check | n | Result |
|---|---|---|
| ESP32 hung on purpose: resets within 10 s, returns to minimum ventilation | | |
| USB frames corrupted on purpose are ignored | | |
| Duration of the fan stop during an ESP32 restart | | __ s |

## Gate 1 verdict

| Criterion | Evidence | Pass? |
|---|---|---|
| Every 12 V cut detected, SMS delay recorded (n, 3/n); battery alarms at the right voltages | Test 2 | |
| A blocked fan triggers an SMS | Test 3 | |
| An unplugged probe or Pi falls back safely, and mode A returns after each fault | Tests 4, 5 | |
| Boot goes to minimum ventilation | Test 1 | |
| Cold alert works | Test 8 | |
| Minimum ventilation calibrated, no direct draught | Test 9 | |

**Decision:** pass / fail. Signed: ________ Date: ________

Open issues and fixes:
