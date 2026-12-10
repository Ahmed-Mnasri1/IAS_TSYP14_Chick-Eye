# E7: time to danger (the house twin's "what if it failed now?")

**Label: SIM vs SIM with a wrong house. No real house was measured.** Run on 2026-12-10 with
`edge/.venv/Scripts/python experiments/e7_time_to_danger.py --runs 300`. Raw numbers: `e7_results.json`.

## What the edge does

At each decision (at most once a minute), `edge/spg/agent/outlook.py` replays the pen's house model
(`spg/sim/house.py`, parameters from `config/farm.yaml`) forward from the measured T and RH, for four
cases: nothing changes, the fan fails, the farm's heater fails, the power is cut. It returns the
minutes until the birds' felt temperature reaches the safety layer's emergency lines (heat: +5 C
felt above target, cold: -4 C), or "safe" over 2 h.

- **Where it shows:** the decision (`outlook`), the jury screen's "Time to danger" card, and the
  text of a real `fan_stopped` / `power_loss` alert ("House model: heat stress in about 12 min if not fixed").
- **Outside air:** the probe if there is one, else today's forecast min/max on a daily cosine.
- **Outside humidity:** worked out from the inside reading (inside water = outside water + the birds'
  water at the current airflow).

## How it was tested

The twin predicts the configured house. The "truth" is a different house:

- five parameters each scaled by a random factor in ±30 % (thermal mass, envelope losses, fan flow,
  infiltration, moisture buffer);
- a real outside air off the forecast by N(0, 1.5 C) on its mean and swing, which keeps moving
  during the failure, while the twin holds the forecast value;
- 2 h of normal control before the failure, so T, RH and fan are realistic;
- a random age (1–35 days), day (6–30 C mean) and hour. A day where the birds are already in danger
  before the failure is drawn again.

The ±0 % rows (true house = configured house, only the air is wrong) show the error that comes
from the outside air alone. Each row is 300 failures.

## Results

| Failure | House error | Danger caught | Missed | False danger | Median timing error | 90th pct | Within ±25 % or 5 min | Median true time |
|---|---|---|---|---|---|---|---|---|
| Fan fails | 0 % | **94.8 %** | 3 | 6 | 0.5 min | 3.5 min | 96.4 % | 13 min |
| Heater fails | 0 % | **89.1 %** | 16 | 13 | 1.5 min | 8.5 min | 80.2 % | 11.5 min |
| Power cut | 0 % | **94.5 %** | 9 | 12 | 1.0 min | 5.5 min | 93.5 % | 13 min |
| Fan fails | ±30 % | **87.5 %** | 8 | 5 | 2.0 min | 14 min | 73.2 % | 11 min |
| Heater fails | ±30 % | **84.6 %** | 24 | 15 | 2.0 min | 8.5 min | 81.1 % | 10.5 min |
| Power cut | ±30 % | **89.1 %** | 20 | 19 | 2.5 min | 15.5 min | 73.0 % | 12.5 min |

"Danger caught" = the twin also says danger, among the failures that really reached danger within
2 h. The kind of danger (heat or cold) was right in 100 % of the caught cases.

## What it means

- With a house known to within ±30 %, the twin sees **85–89 % of the failures that would harm the
  birds**, and gives the time with a **median error of 2–2.5 min** on countdowns of ~11–13 min.
- **One bug found by this experiment.** The first version assumed 60 % RH outside and missed most
  fan-failure dangers. With the fan stopped, moisture drives the felt temperature. Working the
  outside humidity out from the inside reading brought fan failures from 0/6 to 95 % caught (exact
  house) in the quick run.
- **Not a real-house result.** The pen's model is not fitted (D8: no outside probe; the pilot gives
  the data). The heater's power and thermostat are assumptions. On a farm, fit the house from two
  weeks of logs first.
- **The countdowns are short (median 11–13 min).** This is the pilot pen's model: 0.24 m3, a few
  birds, little thermal mass. A 10 000-bird house is slower. That is the reason the twin replays
  the model, rather than using a fixed rule.
