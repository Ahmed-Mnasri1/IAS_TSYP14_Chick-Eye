# Economics: one model, two benefits

**Status 2026-11-28: estimates. Every price is to be replaced by a quote, and every farm figure by the
Zaghouan farm's own data (visit: flock size, flocks per year, fan nameplates, electricity bill, mortality).**

The poster, the Phase 2 report, the pitch deck and the energy experiment (E2) quoted different money
figures. They were not wrong; they measured **two different benefits that need two different
investments**. This page keeps them apart. Quote it, not the individual documents.

## Reference farm (assumed)

| Item | Value | Status |
|---|---|---|
| Birds per house | 10,000 broilers | assumed, confirm at visit |
| Flocks per year | 5 to 6 (42-day cycle plus cleaning) | the overview used 5, E2 used 6: both shown |
| Fans | 8 single-speed fans of 1.1 kW, on a thermostat | assumed, read the nameplates |
| Electricity | 0.341 TND/kWh (STEG low-voltage tier) to 0.472 TND/kWh (average cost, 2025) | replace with the bill |
| Grid CO2 | 0.467 kg/kWh (Tunisia, 2024) | lowcarbonpower.org |

## Benefit A: fewer birds lost (monitoring kit)

| | Value | Evidence |
|---|---|---|
| Investment | ≈ 2,300 TND: 4 IR cameras, Pi 5, ESP32, T/RH probes, phone gateway | retail estimate, no quotes yet |
| Benefit | **up to ≈ 4,400 TND/yr**: deaths fall 16.5 % (Daniel et al. 2024 [11]) out of ≈ 26,500 TND/yr lost today | **literature transfer, not measured** |
| Payback | **about 6 months, if** the 16.5 % holds on this farm | scenario |
| Environment | ≈ 410 birds a year not lost: ≈ 825 kg of live weight, or ≈ 1,100 kg of feed not wasted on birds that die (two views of the same birds, do not add them) | estimate |

To turn this into a measurement: mortality and culls per flock before and after, on the pilot house.

## Benefit B: less fan electricity (variable-speed fans)

This benefit needs the fans to run at variable speed: a drive (VFD) per fan, or EC fans. The
monitoring kit alone does not give it.

| | 6 flocks/yr | 5 flocks/yr | Evidence |
|---|---:|---:|---|
| Fan energy, farm thermostat | 23,880 kWh/yr | 19,900 kWh/yr | SIM (E2) |
| Fan energy, SPG variable speed | 15,180 kWh/yr | 12,650 kWh/yr | SIM (E2) |
| Saved | **8,700 kWh/yr (−36 %)** | 7,250 kWh/yr | SIM, equal comfort |
| Money saved | **2,970 to 4,110 TND/yr** | 2,470 to 3,420 TND/yr | two tariffs |
| CO2 avoided | **4.1 t/yr** | 3.4 t/yr | 0.467 kg/kWh |
| Motor starts avoided | ≈ 25,000 /yr | ≈ 21,000 /yr | SIM, wear and inrush, not costed |

**Investment: not quoted yet.** Instead of guessing it, we state the break-even: for a payback of 2
years, the drives and their installation must cost less than **≈ 5,000 to 8,000 TND** for the whole
house (2 x the yearly saving). For a payback of 3 years, less than ≈ 7,400 to 12,300 TND. Action:
ask a supplier for 8 drives sized for 1.1 kW single-phase fans, plus installation.

Where the saving comes from: mostly minimum ventilation. Moving 20 % of the air with a fan at 20 %
speed costs about 2 % of its power; an on/off timer moving the same air costs 20 %. The SPG ESP32's
own staged fallback, without any camera, already saves more (−56 %) but is 2.8 % less comfortable:
**the energy gain comes from variable speed, not from the camera.** The camera's value is benefit A
and the alerts.

## What to say in one sentence

"The monitoring kit costs about 2,300 dinars and pays back in about six months if deaths fall as much
as in the published study; separately, putting the fans on variable speed saves about a third of fan
electricity, 3,000 to 4,000 dinars and 4 tonnes of CO2 a year in our simulation."

Sources: `experiments/REPORT.md` (E2), `experiments/results/e2_energy/e2_results.json`,
our project overview notes (mortality estimate), poster ref [11].
