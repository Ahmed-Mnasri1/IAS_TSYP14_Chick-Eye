# Gate 1 bench test: safety validated, no animals

**Status: not run. Fill in as you go.** Gate 1 must pass before any chick arrives (`design_system.md` §9).

| | |
|---|---|
| Date(s) | |
| Tested by | |
| Firmware commit | |
| Config commit (`config/*.yaml`) | |
| Fan model and measured current at 100 % | |
| GSM module and operator (D10) | |

**Safety.** The 230 V side is wired and checked by someone qualified, inside the closed enclosure, with protection on the line. Unplug mains before touching the wiring.

**How to record.** Give n for every rate, and record every failure with its cause. With no failure in n trials, the upper bound on the failure rate is about 3/n (30 % for n = 10).

Timings expected from `config/safety.yaml` and `config/farm.yaml`: mains debounce 2 s, fan fault delay 20 s, agent command TTL 120 s, edge timeout 90 s, SMS when the app is unreachable after 30 s, SMS when unacknowledged after 120 s.

## Before starting

| Check | Result | Notes |
|---|---|---|
| Common ground between the 12 V supply, the ESP32 and the Pi | | |
| Buck output set to 5.0 V, before connecting the TP4056 | | Measured: V |
| MT3608 output set to 5.0 V, before connecting the ESP32 | | Measured: V |
| Fan accepts 3.3 V PWM | | |
| PC817 output level with mains on and off | | On: / Off: |
| `pio run -e esp32dev` compiles | | |
| Real SMS numbers come from `config/secrets.local.yaml`, not a committed file | | |
| Real drivers replace the stubs in `firmware/src/main.cpp`, including the tachometer | | Required for test 3 |
| Wiring steps and tests of `docs/wiring/guide.md` all passed | | |

## Tests

### 1. Boot goes to minimum ventilation (n ≥ 10)

Power up the ESP32 with the Pi off. Pass: PWM is set to minimum **before** the relay closes, and the fan never spins at 100 %.

| Trial | PWM before relay? | Fan % after boot | Peak seen | Pass? |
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

### 2. Simulated power cuts (n ≥ 10)

Cut the mains upstream. Pass: every cut detected, and an SMS received. Target: under 60 s.

| Trial | Cut at | Detected at | SMS received at | Delay (s) | Text says cold risk? | Recovered? |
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

### 3. Blocked fan (n ≥ 5)

Block the blades gently, or cut the fan's 12 V after the relay. Do not hold a running fan by hand. Pass: `fan_stopped` raised and an SMS sent.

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
| s1 unplugged: keeps s2, degraded | 1 | | | | | |
| s1 unplugged | 2 | | | | | |
| s1 unplugged | 3 | | | | | |
| s2 unplugged: keeps s1, degraded | 1 | | | | | |
| s2 unplugged | 2 | | | | | |
| s2 unplugged | 3 | | | | | |
| Both unplugged: holds last %, never below minimum, critical alarm | 1 | | | | | |
| Both unplugged | 2 | | | | | |
| Both unplugged | 3 | | | | | |
| DS18B20 unplugged: KPI value null, regulation unchanged | 1 | | | | | |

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

### 10. Controller UPS

| Check | Result |
|---|---|
| Mains cut with full batteries: runtime until the ESP32 stops (estimate about 30 h) | __ h |
| SMS still sent at a low battery level | |
| Charge ends correctly while powering the load (TP4056) | |

### 11. Watchdog and link

| Check | n | Result |
|---|---|---|
| ESP32 hung on purpose: resets within 10 s, returns to minimum ventilation | | |
| UART frames corrupted on purpose are ignored | | |
| Duration of the fan stop during an ESP32 restart | | __ s |

## Gate 1 verdict

| Criterion | Evidence | Pass? |
|---|---|---|
| Every simulated power cut detected, SMS delay recorded (n, 3/n) | Test 2 | |
| A blocked fan triggers an SMS | Test 3 | |
| An unplugged probe or Pi falls back safely, and mode A returns after each fault | Tests 4, 5 | |
| Boot goes to minimum ventilation | Test 1 | |
| Cold alert works | Test 8 | |
| Minimum ventilation calibrated, no direct draught | Test 9 | |

**Decision:** pass / fail. Signed: ________ Date: ________

Open issues and fixes:
