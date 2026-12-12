# Scorecard: newideas.md claims vs measurements

Generated 2026-12-12 by `experiments/build_scorecard.py` from `experiments/results/*`. Verdicts are computed from the result files. SIM = simulation of the real control code with an uncalibrated house model; REAL = real farm data; SEMI-SYNTH = synthetic flock calibrated on real tracks.

**9 PASS out of 17 checks.** Read the FAIL and PARTIAL rows before quoting any number.

| Claim | Target | Measured | Verdict | Evidence |
|---|---|---|:---:|---|
| MTTD, fan motor stop / power cut (pilot scenarios) | < 120 s | fan_failure 20.0 s (SMS 140.0 s), power_cut 5.0 s (SMS 35.0 s) | **PASS** | SIM |
| Closed-loop verification: fan spins, air does not move (belt / shutter) | detect within 8-10 min (newideas.md) | house twin: 83-92 % of severe faults, median 127 min worst case, 0 false alarms in 16 test days; tachometer 0 %; partial faults (flow x0.5) not detected | **FAIL** | SIM |
| ... same, against the farm's baseline (manual rounds every 2-6 h) | faster than mean 120 min | median 81-127 min | **PARTIAL** | SIM |
| Fan energy, PWM vs bang-bang (same weather, same comfort) | 12-18 % saving | 36.4 % (n=2.5) to 39.2 % (n=3); 8701 kWh/yr per 10 000-bird house | **PASS** | SIM |
| Cost and CO2 per 10 000-bird house and year | quantified | 2967-4107 TND, 4.1 t CO2, payback 0.8-2.0 years | **PASS** | SIM + stated assumptions |
| Thermal Discomfort Hours vs bang-bang | -45 % (newideas.md) | +1.4 % over the year (equal comfort); humid warm days 51 vs 54 degC-h | **FAIL** | SIM |
| Fan motor starts avoided (wear, inrush) | not claimed | 25446 starts/yr (bang-bang) -> 0 (PWM) | **PASS** | SIM |
| Temperature-only control misses humid heat | show it | thermostat under-ventilates on 22.6 % of the (T, RH) envelope; same 22.5 C feels +2.5 C at 40 % RH and +8.0 C at 85 % RH | **PASS** | ANALYSIS |
| Farmer told that the Pi / agent died | < 120 s (app or SMS) | agent_crash: median 109 s, max 124 s, edge_down: median 91 s, max 95 s | **PARTIAL** | SIM |
| Pi / agent crash -> ESP32 takes over | <= TTL 120 s + 10 s, fan never below minimum | takeover median 113 s (max 129 s); fan floor respected in 100 % of 20 runs; back to AUTO in 40 s | **PASS** | SIM |
| ... comfort while the ESP32 runs alone | close to normal | felt T in band 65.3 % vs 75.5 % same days without crash | **PARTIAL** | SIM |
| Naive 'immobile 30 s' rule on real healthy broilers | low false alarms | flags 63.8 % of 130 healthy birds (MVBroTrack) | **FAIL** | REAL |
| Behavioural twin A_i (relative mode) false alerts | far below the naive rule | 3.4 vs 94.0 per 100 bird-hours (28x fewer) | **PASS** | SEMI-SYNTH |
| Behavioural twin recall (abnormal birds found) | all three symptom types | 63 % overall; by type {'lethargic': 0.0, 'isolated': 0.9, 'posture': 1.0} | **PARTIAL** | SEMI-SYNTH |
| 5 s evidence clip on the edge | light enough for a Pi | 1.99 MB RAM, 1.0 ms/frame, export 0.089 s, 0.9 MB per alert; 5 alerts/day = 3067x less data than streaming | **PASS** | REAL VIDEO, laptop |
| Time to danger: house twin foresees a fan / heater / power failure | most dangers caught, timing within minutes | fan fails 87.5 % caught, heater fails 84.6 % caught, power cut 89.1 % caught (house model 30 % wrong); median timing error 2.0-2.5 min | **PASS** | SIM vs SIM |
| CRT (flock re-disperses < 8 min after actuation) | < 8 min | needs real birds: the simulator's behaviour curves are invented | **NOT MEASURED** | - |

Details, method and limits: [REPORT.md](REPORT.md).
