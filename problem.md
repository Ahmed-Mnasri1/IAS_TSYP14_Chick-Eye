# 🎯 Our problem and how it scores

> 📅 *28 Oct 2026. Companion to [overview.md](overview.md) and [anomaly-detection-plan.md](anomaly-detection-plan.md).*

---

## 🐔 1. What problem are we tackling?

> [!TIP]
> **Short answer: chicken anomalies are the core. Power cuts are the context, not the problem we solve.**

### 😟 Our problem

- 🌡️ In a poultry house, the climate (temperature + humidity) is controlled by a thermostat that never looks at the chickens.
- 👀 The chickens show discomfort first (panting, huddling, moving to the walls), but nobody sees it between the farmer's rounds or at night.
- ⏰ So heat or cold stress is caught late and fixed by guessing, which costs growth and lives.

### 💡 Our solution

- 📷 A camera detects abnormal chicken behaviour.
- 💧 Temperature + humidity sensors tell us why (too hot, too humid, too cold, draught, or not a climate problem).
- 🌀 The system automatically adjusts fans, cooling, heating, then the camera checks that the chickens recovered.
- 📱 A mobile app alerts the farmer to abnormal behaviour and keeps them updated on temperature, humidity and equipment ([overview.md](overview.md) §5).
- 🟥 The camera also spots a single chicken acting strangely (still, alone, limping, beak open while the air is fine), puts a red box on it and sends the farmer a video clip on the app. The farmer checks it; we don't name diseases ([overview.md](overview.md) §4.5).

```mermaid
flowchart LR
    S["📷 SEE<br/>birds huddle, pant<br/>or crowd the walls"] --> D["🌡️ DIAGNOSE<br/>T & RH give<br/>the cause"]
    D --> A["🌀 ACT<br/>fans, pads<br/>or heater"]
    A --> V["✅ VERIFY<br/>camera checks<br/>birds recovered"]
    V -- "not recovered" --> AL["🚨 ALARM<br/>farmer's phone"]
    V -- "recovered" --> S
```

**How to read it:** this is the whole idea in one loop. The thermostat today only has the middle two boxes (read the air, act). We add the camera at **both ends**: it starts the loop when the birds show discomfort, and it closes the loop by checking they are comfortable again. If they aren't, a human is called.

### ⚡ Where power cuts fit

- 📊 Summer 2026 (heat + humidity + power cuts, ≈13 % of output lost) is our motivation and context.
- 🔌 Power cuts are one cause of climate failure. Our system detects one when fans don't respond, and raises an alarm.
- 🚫 It is not the main subject: power backup products already exist, and power cuts alone don't involve the chickens.

### 🏭 Why this fits IAS

- 🔁 It's closed-loop automatic control of an industrial process, not just monitoring.
- ⛓️ It uses a sensor (camera + T/RH) → controller → actuator (fans, heaters) chain with safety limits.
- 🚨 It covers alarms, motor loads and energy use: core IAS topics.

> [!NOTE]
> **In one sentence:** *we turn chicken behaviour into an automatic, safe correction of temperature and humidity.*

---

## 🏆 2. Will this score well, and is it promising?

**Yes, it's a strong and promising direction, but not a guaranteed top score.** Here's an honest view against the score sheet. The point estimates are ours, not official.

### 🖼️ Phase 1: poster (25 pts), estimate ≈ 21–23

*(Final merged poster, see [overview.md](overview.md) §7.)*

| | Criterion | Our view |
|:---:|---|---|
| ✅ | **Problem clarity** | Strong now; one clear problem, one clear question. |
| ✅ | **Industrial relevance** | Good, since the summer 2026 crisis plus "process control" framing fits IAS. |
| ⚠️ | **AS-IS accuracy** | Still the weakest point, but better. The final poster uses the farmer's estimates (2–4 checks a day, none at night; 2–6 h to react). The equipment details (one thermometer, pads on a timer) still need confirming on site. |
| ✅ | **Standards and alternatives** | Solid (EU limits, ISA alarms, weighted matrix with sensitivity). |
| ⚠️ | **Patents** | 3, each checked on Google Patents. One of them (US 11,744,223 B2) is close to our idea, so we must explain the difference well (overview §7). |

### 🚀 Phases 2–3 (75 pts): promising, because

- ✅ The hardest part already works: chicken detection in real time on real video.
- ✅ The closed loop (camera → fans/heater) can be built on a bench in November.
- ✅ Winter is an advantage: young chicks huddling from cold give real cases to test safely.
- ⚠️ **Biggest risk:** "quantified impact" (20 pts). We can't prove fewer deaths by December. We must measure what we can (detection time, response time, time in the right temperature/humidity, energy) and estimate losses avoided with formulas.
- ⚠️ We depend on access to the Zaghouan farm.

```mermaid
pie showData
    title "Where the 100 points are"
    "Phase 1 · poster" : 25
    "Phase 2 · report, PoC, talk" : 45
    "Phase 3 · MVP + impact" : 20
    "Phase 3 · pitch" : 10
```

**How to read it:** the poster is only a quarter of the total. Three quarters are earned by building and measuring, and the single biggest slice we can still lose is the 20 points for *quantified* impact. That's why every phase logs numbers we can measure ourselves.

### ⚡ Quick wins before 30 Oct (biggest score gains)

1. 📞 **Ala calls the Zaghouan farmer** to confirm the AS-IS:
   - What controller is used, and how many sensors?
   - Are there pads or foggers, and is humidity measured?
   - Who checks the birds at night?
   - What happened this summer?

   Replacing our assumptions with his answers is worth the most points.
2. 🔎 **A 1-hour patent search on Espacenet** to add 1–2 more relevant patents.
3. 🕶️ **Keep the poster anonymous**: no team or member names; submit the PDF.

> [!IMPORTANT]
> **Bottom line:** the framing is right for IAS and realistic to build. Confirming the AS-IS with the real farmer is what turns it from good into top-3.
