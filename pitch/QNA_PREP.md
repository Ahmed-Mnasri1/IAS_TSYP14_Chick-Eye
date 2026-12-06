# Q&A preparation: Smart Poultry Guardian (Team Chick-Eye)

Questions a jury is likely to ask, with short answers we can defend. Every number comes from the
Phase 2 report (`livrable 2/rapport_v3/main.tex`), `ERRATA.md`, `docs/economics.md` or
`experiments/SCORECARD.md`. Rule for every answer: say **"simulation"**, **"estimate"** or
**"public farm video"** when the number is one. A number we cannot defend costs more than it earns.

Answer shape: one sentence of answer, one sentence of evidence, stop.

---

## A. The problem and the idea

**1. What problem do you solve, in one sentence?**
A broiler house is regulated on one air-temperature probe while the birds, which show stress first, are
only checked by hand 2–4 times a day and never at night; we let a camera read the flock, regulate on
temperature *and* humidity, and keep a safety controller that never depends on the AI.

**2. Who is your target user?**
Small-to-medium commercial farms of 1,000–5,000 birds (78 % of Tunisian farms raise fewer than 10,000
per cycle). Too many birds to watch one by one, no smart monitoring installed. Field partner: a broiler
farm in Zaghouan.

**3. What are the four bottlenecks (B1–B4) in your report?**
B1 blind controller (never sees panting, huddling, a bird down); B2 humidity ignored; B3 human-only watch
(stress seen 2–6 h late); B4 no check that a correction worked, a stopped fan is found late.

**4. Why does humidity matter so much?**
At the same air temperature, birds feel about +2.5 °C more at 40 % RH and **+8 °C at 85 % RH**. Our
analysis shows a thermostat under-ventilates on **22.6 %** of the temperature–humidity range. So the agent
regulates the *felt* temperature, not the air reading.

**5. What signs do the birds give?**
Cold → huddling. Heat → spreading to the walls and panting. Draught → leaving a wall. Crowding the feeder
is normal and must not trigger an action. One bird still while the others move may be unwell: that goes
to the farmer, never to an automatic action.

## B. State of the art and solution choice (report §2)

**6. What already exists? Why is this new?**
Research (82 YOLO poultry studies, 20 open datasets reviewed) detects the signs but stops at a label.
Commercial controllers (Big Dutchman, Fancom) act on air temperature; camera products don't drive the
climate. We close the loop: see → decide with T and RH → act within hard limits → verify the birds recovered.

**7. A patent already uses cameras to steer ventilation (US 11,744,223 B2). Aren't you copying it?**
Yes, it exists: Zhejiang University, 2023; it sets air-outlet valves from presence and standing/lying per
pen area. We differ on four points: temperature and humidity fused into felt temperature, the camera
verifies the result, an independent ESP32 safety layer with SMS, and single-bird alerts to the farmer.

**8. Explain your comparison table (A / B / C).**
A = smarter thermostat (still blind), B = camera alerts only (farmer still acts by hand), C = closed loop.
Weighted scores 3.25 / 3.45 / **4.00**; C stays first even if any single weight is tripled.

**9. The poster gave option C 4.15, the report 4.00. Why the change?**
After benchmarking the Pi 4 we lowered C's "feasible by December 2026" score from 4 to 3, because
per-bird tracking does not run in full real time on the Pi 4. C still ranks first. We changed the score
because the measurement told us to.

**10. C's weakest score is safety. How do you fix that?**
C is built on top of A: a plain thermostat on an independent ESP32 always runs, and the AI can only
*request* a change. The ESP32 is the only device wired to the fan.

## C. Architecture and safety (report §3, §7)

**11. Walk us through the architecture.**
Camera → Raspberry Pi 4 (detection, tracking, fusion, decision agent, alarm manager, services talking
checked JSON over an authenticated MQTT broker) → ESP32 (owns fan and probes, clamps every request) →
Firebase → bilingual app. SMS if nobody answers.

**12. What are the three levels of the decision agent?**
L1 rules (default): fan stage from felt temperature. L2 predictive: acts on the temperature expected a
few minutes ahead. L3 behaviour: the camera may move the request by **at most one stage, never on
behaviour alone**; it runs in shadow mode until validated on a farm.

**13. What happens if the Raspberry Pi crashes?**
The ESP32 runs its own thermostat when the Pi is silent for 120 s. In 20 crash runs (simulation of our
real control code): ESP32 in charge after 101–129 s, farmer told in 91–124 s, **fan never below minimum
ventilation, 20 of 20**, back to automatic in 40 s.

**14. Is the comfort as good while the ESP32 runs alone?**
No, and we say it: felt temperature in band 65.3 % vs 75.5 % on the same days without a crash. It is a
safe fallback, not the optimum.

**15. What if the internet is down?**
The alert still reaches the farmer by SMS from a phone gateway wired to the ESP32. In the live demo, an
"internet lost" SMS arrives in about 20–30 s.

**16. What if the ESP32 itself dies?**
Be honest: the fail-safe must be "dead controller = full ventilation" at the hardware level (a pull-down
on the driver input so a floating pin means fan on). State what the bench build does today.

**17. How do you know the firmware is correct?**
The C++ firmware matches a Python reference on more than 220,000 simulated control steps, and about 770
automated tests cover vision, edge, firmware, app and cloud.

**18. Why does the AI explain its decisions?**
Trust and checking (B4). Every decision has one sentence, e.g. "Fan 60 % because 29.4 °C is above the
step-up point of 28.0 °C (age 21 days)." It is shown in the app under **Why?**.

**19. Which standards did you follow?**
EU Directives 2007/43/EC and 98/58/EC (broiler welfare), WOAH welfare indicators (Terrestrial Code
ch. 7.10), ANSI/ISA-18.2 / IEC 62682 for alarm management.

## D. Vision models (report §4)

**20. What does 0.97 mAP50 mean, and on what data?**
Mean average precision at 50 % box overlap: 0.97 for bird detection on the ChickenDet house, a poultry
house **never seen in training**. Data was split by whole video so test footage never appears in training.

**21. Why YOLO11n and not a bigger model?**
We tested it: YOLO11s on one dataset still failed on angled cameras. Retraining the small YOLO11n
(5.3 MB) on **three datasets from three countries** lifted angled cameras from 0.38 to 0.97.
**Data diversity was the fix, not model size.** Small also means it runs on a Pi.

**22. Is the 0.97 on angled cameras a true out-of-distribution result?** *(trap)*
No. The angled-camera 0.97 is on set-ups also seen in training (different videos). Our fully unseen test
is the ChickenDet house: 0.97. Say this before they find it.

**23. The poster said 0.88 mAP50 on test images. Which is right?**
The poster's 0.88 was on 452 **validation** images of one dataset after a 2-epoch model; ~15 % were
near-duplicates of training images (0.888 on the clean 329). The report's 0.97 is the later model, on an
unseen house. The poster is superseded.

**24. What is knowledge distillation and why did you use it?**
A small student (MobileNetV3-small) learns from a large teacher (EfficientNet-B0) by imitating its soft
predictions as well as the human labels: L = (1−α)·CE + α·T²·KL, with T = 2, α = 0.5. The teacher is too
slow for the Pi; the student runs at **30 ms per bird** and scored **0.514 vs 0.498** macro AP.

**25. How can the student beat the teacher?**
Soft targets carry information about which behaviours are similar and act as regularisation; the
difference is small (0.016) on 8,192 windows from 7 unseen videos. We claim "as good and much faster",
not "much better".

**26. 0.51 macro AP sounds low.**
It is over 10 behaviours where chance is about 0.10, so ~5× chance. Eating and drinking reach 0.84,
dust bathing is found at 71× chance. The weak class is panting (0.10).

**27. Your panting model fails on a new camera. Why should we trust it?**
We don't, yet. That's why panting is kept **out of the control loop**. It works on known cameras; on a
new set-up it's near chance. In our tests three labelled videos from a new camera were enough to restore
accuracy, so the pilot will label its own birds and fine-tune first.

**28. What does Figure (b), the flock time budget, prove?**
It checks the live chain on the Pi: in a 10-minute run, the flock's time budget matches human labels
within 2.5 points for every behaviour. It does **not** measure per-bird accuracy; that is Figure (a).

**29. How does the abnormal-bird "digital twin" work?**
Each bird is compared with **its own flock at the same moment**: how much less it moves than its
neighbours (ignored when the whole flock rests), how far it stays from the others, how its posture
differs. Alert only if it persists, max once per bird per hour. It never names a disease; the farmer
confirms or rejects.

**30. Why not a simple rule like "still for 30 seconds"?**
On real tracks of 130 healthy broilers it flags **64 %** of them — broilers rest most of the time. Our
twin gives **3.4 vs 94.0** false alerts per 100 bird-hours (28× fewer).

**31. Is the 28× on real sick birds?** *(trap)*
No. It's semi-synthetic: a flock whose motion statistics are fitted to real broiler tracks, with
abnormal birds injected. It finds 90 % of isolated birds and 100 % of abnormal postures, but **0 % of
lethargic birds** at this threshold (63 % overall). Real sick-bird validation is Phase 3.

**32. How does multi-camera fusion work?**
Detections from the cameras are projected onto one floor map and duplicates merged: 94 % precision,
7 cm position error. In the video: 197 boxes from four cameras become 104 unique birds.

## E. Edge / Raspberry Pi 4 (report §5)

**33. How fast is it on the Pi?**
Detection + tracking of ~225 birds, Pi 4 CPU only, NCNN: **3.98 fps at 320 px**, 2.74 at 480, 1.86 at
640, with heatsinks and a fan (peak 53 °C, never throttled). Fanless it was 2.02 / 1.47 / 1.12. The flock
indices need only 1 fps.

**34. The poster said ~7 fps. Where did that go?**
That was Ultralytics' published figure for a Pi 5, not our measurement. Ours is the Pi 4 above.

**35. Where does the Pi's time go?**
At 320 px: decode 64 ms, inference 100 ms (41 %), tracking 66 ms. Since inference is only 41 %, we read
the camera's smaller substream to cut decoding time.

**36. Doesn't a 36-pixel bird lose accuracy?**
The same bird shrinks from 217 to 36 px yet keeps the same ID for the whole minute and loses only 0.07 in
confidence, for 8× more updates per second.

**37. How reliable is it?**
8.9 hours unattended without a crash; camera and power cuts recovered automatically; 10 birds analysed
every second for 10 minutes without interruption. Honest limit: no multi-day soak yet.

**38. Why no AI accelerator?**
Cost and availability for a small farm; we proved the CPU is enough for flock indices. Phase 3: Pi 5 +
Hailo to track every bird in real time.

## F. App and alarms (report §6)

**39. What does the farmer see?**
Live felt temperature vs the age band, the camera view with every bird boxed, alerts with a picture and
a clip, the reason behind the fan speed, history charts (6 h – 7 days), manual control, read-aloud
assistant, in English and Arabic.

**40. Why Arabic?**
The farmer's language; an alarm he can't read in a hurry is no alarm.

**41. Can the farmer override the system from the phone?**
Yes, but the command goes to the ESP32, which applies it **within its safety limits** and reports the
speed it actually applied. The phone can't push the fan below minimum ventilation.

**42. How do you avoid alarm fatigue?**
ISA-18.2 principles: persistence before alerting, one alert per bird per hour, acknowledge in the app to
stop escalation; SMS only if nobody acknowledges (120 s in the design, 20 s in the demo build).

**43. Why send a 10-second clip instead of streaming?**
On real farm video the clip buffer uses 2 MB of RAM, 0.9 MB per alert: about 3,000× less data than
streaming for 5 alerts a day. Rural bandwidth matters.

## G. Validation and the prototype (report §7)

**44. How much is real and how much is simulated?**
Vision: real public farm video, held out by video. Pi speed and reliability: real hardware. Control,
energy and safety: **our real control code running in a fault-injecting simulator** with a house model
not yet calibrated on the Zaghouan farm. Abnormal-bird twin: semi-synthetic. Bench demo: real hardware.

**45. Fan stops: how fast is the farmer warned?**
In simulation: alarm in 20 s, phone in 25 s, SMS at 140 s — vs 2–6 hours today.

**46. Does the agent beat a thermostat on comfort?**
Never worse in 14 scenarios, up to +10.8 points of time in the comfort band in heat (simulation). Over a
full year, discomfort hours are about equal (+1.4 %); the gain is in humid heat. We dropped an earlier
"−45 % discomfort" idea because the data didn't support it.

**47. Can you detect a fan that spins but moves no air (broken belt)?**
Partly. A tachometer sees 0 % of these. Our physics "house twin" catches 83–92 % of severe cases with 0
false alarms in 16 test days, but after a median 81–127 minutes, not minutes. Still faster than rounds
every 2–6 h. Partial faults aren't caught yet.

**48. What does your bench prototype show?**
ESP32, T/RH probe, 12 V fan, Raspberry Pi, camera above a model pen with 3D-printed chicks, Android app:
- chicks gather in the centre (huddling = cold) → fan slows to the 20 % minimum, never lower, in ~10–15 s,
  app shows the new speed and the reason;
- one chick flipped / apart → no climate action; the bird is flagged in the app (red box until
  acknowledged);
- internet cut → the alert still arrives by SMS.

**49. Is the demo detector the same YOLO you trained?** *(trap)*
No, and say so: printed figures don't look like real birds, so the bench uses a simple colour-based
detector for the prints. The YOLO detector is validated on real farm video (0.97). The demo proves the
**loop** (camera → agent → ESP32 → fan → app/SMS), not the detector.

**50. Does temperature move the fan in the demo?**
In the demo build, no: room temperature is shown on the ESP32 screen, the huddle drives the fan, so the
jury sees the camera's effect clearly. In the real system, L1 (felt temperature) is the default and the
camera only shifts it by one stage.

**51. Have you tested on a real farm?** *(answer truthfully)*
Not the closed loop yet. Models: public farm video from three countries. Farm: interview with our
Zaghouan partner (Oct. 2026). Phase 3 = install the camera there and run a 10-day trial with and without
the agent. If someone visited the house, give the date and what was measured.

## H. Impact and economics (report §8)

**52. How much does it cost?**
Bench prototype: about **810 TND** in parts (report). Barn kit (4 IR cameras, Pi 5, ESP32, T/RH probes,
phone gateway): about **2,300 TND**, retail estimate, no quotes yet.
⚠ The 5- and 8-minute scripts say 960 TND, the report and 7-minute script say 810. **Pick one before the
final and say it everywhere.**

**53. Six months payback — really?**
Only if deaths fall as much as in the published study (−16.5 %, Daniel et al. 2024) on a 10,000-bird
house losing ~26,500 TND a year: up to ~4,400 TND/year saved. It's a **literature transfer**, not
measured; the pilot will measure mortality before and after.

**54. And the 36 % energy saving?**
Separate benefit, separate investment: it needs variable-speed fans (drives or EC fans). Simulated at
equal comfort: −36 % fan energy, 8,700 kWh, 3,000–4,100 TND and 4.1 t CO₂ per house per year, ~25,000
motor starts avoided. Drives not quoted yet: for a 2-year payback they must cost under ~5,000–8,000 TND.

**55. So what does the camera add? The ESP32's staged thermostat alone saves 56 %.**
Correct — **the energy gain comes from variable speed, not the camera**. The camera does what a
thermostat can't: humid heat stress, a fan that spins but moves no air, a bird that is unwell, and
checking the flock recovered.

**56. Where does the energy saving come from physically?**
Mostly minimum ventilation. Fan power scales roughly with the cube of speed: moving 20 % of the air at
20 % speed costs ~2 % of full power; an on/off timer moving the same air costs ~20 %.

**57. The poster says 1,100 kg, the report 825 kg. Which?**
Same ~410 birds a year, two views: 825 kg of live weight not lost, or 1,100 kg of feed not wasted on
birds that die. Don't add them.

**58. Environmental impact?**
4.1 t CO₂ avoided per house per year (grid 0.467 kg/kWh) from the fans, plus ~410 birds and ~1.1 t of feed
not wasted (estimate).

## I. Challenge focus areas and next steps (report §9)

**59. How does it answer Resilient / Efficient & Sustainable / Digitalised?**
Resilient: independent safety controller, backup thermostat, SMS without internet, self-recovering
services (20/20 safe, 8.9 h unattended). Efficient: variable-speed ventilation on felt temperature, fewer
birds lost (−36 % fan energy, 4.1 t CO₂). Digitalised: edge AI on a low-cost board, explained decisions,
cloud history, bilingual app, ~770 tests.

**60. What's next?**
Phase 3 at the Zaghouan farm: install the camera, fine-tune behaviour models on a few labelled local
videos, a 10-day trial with and without the agent measuring mortality, comfort, energy and false alarms.
Then Pi 5 + Hailo for real-time per-bird tracking, infrared cameras for the night.

**61. What is the biggest limitation of your work?**
No closed-loop result on live birds yet: control and safety are simulated on a house model not
calibrated on the farm, panting doesn't generalise to new cameras, and the abnormal-bird twin is
semi-synthetic. Each has a concrete Phase 3 test.

**62. What would you do differently?**
Get farm footage from our own camera earlier: the panting result showed that local fine-tuning matters
more than any model change.

## J. Quick-fire (one line each)

| Question | Answer |
|---|---|
| Night monitoring? | Not yet: IR cameras and 24 h runs are Phase 3. |
| Does the system diagnose disease? | Never. It flags a bird that behaves differently; the farmer decides. |
| What if the camera is dirty or blocked? | Vision is advisory: L1 on felt temperature keeps running, and the camera can move the fan by one stage at most. |
| Why MQTT? | Lightweight, local, services restart independently; authenticated broker, checked JSON. |
| Why Firebase? | Real-time sync and push notifications to the phone without running our own server. |
| How many birds per camera? | ~225 in the dense test house; 4 cameras fused for a house. |
| Bird age taken into account? | Yes: the comfort band and the ESP32 clamps follow the flock's age curve. |
| Minimum ventilation? | 20 % fan speed floor, enforced in ESP32 firmware, not by the AI. |
| Data privacy? | Video stays on the Pi; only indices, alerts and short clips leave the farm. |
| Team roles? | *(fill in: who did vision, edge, firmware, app, hardware)* |

---

### Numbers not to say
- "~7 fps on the Pi" (that's Ultralytics' Pi 5 figure), "0.2 fps", "6–7 fps projected".
- "−45 % discomfort hours", "fault detected in 8–10 min", "SIL-1" (from the withdrawn brainstorm).
- "< 2 min to spot heat stress" on real birds (only measured for equipment faults in simulation).
- "0.88 on test images" (it was validation).
