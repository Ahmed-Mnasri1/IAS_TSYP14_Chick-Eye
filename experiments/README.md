# experiments/: newideas.md, tested

Seven experiments that turn the ideas of [`newideas.md`](../docs/design/newideas.md) into measurements.
Results: [REPORT.md](REPORT.md). Claim-by-claim verdicts: [SCORECARD.md](SCORECARD.md).

| Script | Idea | Data | Runtime (laptop) |
|---|---|---|---|
| `e1_closed_loop_faults.py` | closed-loop verification, tach-blind fan faults | SIMULATION | ~11 min |
| `e2_energy_economics.py` | PWM vs bang-bang: energy, TND, CO2, comfort | SIMULATION | ~8 min |
| `e3_psychrometric_map.py` | (T, RH) decision map, THI, ESI | analysis | seconds |
| `e4_digital_twin_benchmark.py` | behavioural twin A_i(t) vs naive rules | REAL tracks + semi-synthetic | ~6 min |
| `e5_watchdog_failover.py` | Pi crash, ESP32 takeover | SIMULATION | ~4 min |
| `e6_evidence_clip_benchmark.py` | 5-s evidence clip buffer | REAL video | ~1 min |
| `e7_time_to_danger.py` | house twin: minutes left if the fan, heater or power failed now | SIMULATION vs a wrong house | ~10 min (`--runs 300`) |
| `build_scorecard.py` | writes SCORECARD.md from the results | - | seconds |

Run with the vision venv (numpy, matplotlib, OpenCV, PyYAML), from the repository root:

```powershell
cv-feasibility/.venv/Scripts/python experiments/e3_psychrometric_map.py
```

Each experiment writes to its own folder in [`results/`](results/): `eN_results.json`, its figure and, for
the long runs, the console log `eN_run.log`. E7 also has a README with its method and table.

Every script takes `--quick` (except E3, E6) for a smoke run. Then rebuild the scorecard:

```powershell
cv-feasibility/.venv/Scripts/python experiments/build_scorecard.py
```

E4 and E6 need the MVBroTrack sample in `cv-feasibility/heldout/mvbrotrack` (fetched by
`cv-feasibility/scripts/fetch_mvbrotrack.py`).

Rules: the experiments import `edge/spg` and `cv-feasibility/scripts` read-only. Variants (a fan that
spins but moves no air, a farm bang-bang thermostat, a camera seeing part of the flock) are made by
wrapping simulator objects at run time in `common.py`. All assumptions (tariff, grid CO2, house size,
fan power, affinity exponent) are in `common.ASSUMPTIONS` with their source.

Tests for the code changed alongside (relative-mode twin, JPEG ring buffer, scorecard fixes, simulator
hooks): `cv-feasibility/tests/test_newideas_upgrades.py`.
