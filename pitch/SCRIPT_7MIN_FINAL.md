# Chick-Eye: Smart Poultry Guardian — 7-Minute Stage Script (Submitted 31-Slide Deck)

**Speakers:** May Ben Ahmed (**May**) & Rami Nefzi (**Rami**) — Team Chick-Eye, IEEE IAS SUP'COM Student Branch Chapter  
**Submitted Deck:** 31 slides (`deck29.html` + distillation slides at **20–21**)  
**Target Time:** **6:50 – 7:00** total (~800 spoken words = ~5:25 speaking + ~0:40 live-demo run/wait + ~0:22 video narration + ~0:25 pauses & clicks)  
**Handoffs:** **3 total** (`May` Slides 1–10 → `Rami` Slides 11–22 → `May` Slides 23–24 Live Demo → `Rami` Slides 25–31 Video Demo, Business & Close)

> **How this script adapts to the submitted slides:**
> - **Glide past quickly (2–3 s, don't dwell):** Slide 3 (Timeline), Slide 8 (*Why not others*—you already answered it on Slide 7), and the 3 section dividers (Slides 11, 23, 26).
> - **Don't get trapped on numbers:** On Slide 16 (*Fusion*), highlight `203 → 108` and `±7 cm / 0.94`, and don't linger on `1.9 ID switches` (save it for Q&A if asked). On Slide 27 (*Cost*), state clearly that `6 months` is a literature transfer and `−36%` is a variable-speed simulation—disarming the jury before they ask.
> - **Handle the `02:47 AM` vs Night Vision gap gracefully:** Emphasize that the `02:47 AM` problem is *why* 24/7 monitoring matters (ESP32 + T/RH probes already run 24/7 at night), and on Slide 29 frame infrared cameras as the immediate Phase 3 hardware swap for night *vision*.

---

## Time Budget

| Block | Speaker | Slides | Duration | Focus |
|---|---|---|---:|---|
| **1. Hook & Problem** | **May** | 1 – 10 | 1:55 | Intro, 2:47 AM hook, national loss, research gap, target market, 5 bird signals |
| **2. Engineering & App** | **Rami** | 11 – 22 | 2:30 | Closed loop, architecture & ESP32 safety, YOLO/fusion/Pi 4, twin, measurements, distillation, app |
| **3. Live Box Demo** | **May** | 23 – 24 | 0:50 | Real cameras, real fan, 3D-printed chicks (35–45 s live reaction + SMS) |
| **4. Video, Business & Close** | **Rami** *(+ May final line)* | 25 – 31 | 1:55 | Narrated MVBroTrack video, cost/BMC, honest limits, roadmap, 2:47 AM callback |
| **Total** | | **31** | **7:10** | Trim ~10 s where needed |

---

## Full Script

### BLOCK 1 — MAY (Slides 1–10 | 0:00 – 1:55)

**[Slide 1 — Cover | 0:00 – 0:12]**  
*(Smile, eye contact with the jury.)*  
**May:** "Respected jury, dear attendees, I am **May Ben Ahmed**, and this is my teammate **Rami Nefzi**. We are representing **Team Chick-Eye**, from the **IEEE IAS SUP'COM Student Branch Chapter**, and this is **Smart Poultry Guardian**."

**[Slide 2 — Hook | 0:12 – 0:30]**  
*(Click to Slide 2. Let the 3 lines appear.)*  
**May:** "We are in Pen B, 3am in the morning , Nobody is in the barn.  
A chicken can't call a doctor. It can't send a notificationand It can't certainly tell anyone it feels unwell."  
*(Click: box turns red, headline swaps. Short beat.)*  
"But a camera can notice for it."

**[Slide 3 — Timeline | 0:30 – 0:33]** *(Glide past in 3 s—just click through as you speak.)*  
**May:** "Here is how we went from a real farm problem to a working prototype.; our presentaion will be as it follows : the problem, the research&market , solution and how it works and finally business and steps ahead"

**[Slide 4 — Why it matters | 0:33 – 0:46]**  
**May:** "That night is not hypothetical. Broilers make up **63%** of Tunisia's poultry meat, and this summer's heat waves wiped out **13%** of national output—reaching **100%** mortality in some units in Zaghouan and Nabeul."

**[Slide 5 — The problem | 0:46 – 1:00]**  
**May:** "Why? Not negligence but blindness. A farmer checks the house two to four times a day, **never at night**. Two to six hours pass before anyone reacts, yet birds suffer within ten minutes. Thermostat, farmer, and logbook never talk to each other."

**[Slide 6 — Research & the gap | 1:00 – 1:18]**  
**May:** "Science tried: 82 YOLO studies, 90% per-bird behaviour accuracy. Yet papers stop on lab rigs; industrial controllers read only the air; farmers check by hand."  
*(Click: table wipes out, "The gap" appears.)*  
"Papers stop at a label—*panting*. **None turns that label into a climate action and verifies the birds recovered.** That is our gap."

**[Slides 7–8 — Target market & Why | 1:18 – 1:35]** *(Glide past Slide 8 in 2 s—don't re-explain what Slide 7 already showed.)*  
*(Slide 7: Click 1 → red flash; Click 2 → green target.)*  
**May:** "**78%** of Tunisian farms raise fewer than 10,000 birds. We start with **1,000 to 5,000 birds**: large enough that you cannot watch every bird by eye, yet without heavy industrial automation."  
*(Click past Slide 8 smoothly in 2 seconds.)*

**[Slides 9–10 — Today's systems & What birds tell us | 1:35 – 1:55]**  
*(Slide 9: Click to reveal the 3 red tags.)*  
**May:** "Today's thermostat reads air temperature, never the birds."  
*(Slide 10: Click through the 5 cards briskly.)*  
"But Birds speak first: **huddling** means cold; **spreading and panting** mean heat; **leaving a wall** means a draught; **crowding the feeder** is normal—so we never react; and **one bird still while others move** goes to the farmer, never to an automatic fan change.  
*(Turn to Rami, open hand.)*  
."

---

### BLOCK 2 — RAMI (Slides 11–22 | 1:55 – 4:25)

**[Slides 11–12 — Part II Divider & Our Solution | 1:55 – 2:10]** *(Skip Slide 11 divider in 1 click.)*  
**Rami:** "Now for the engineering part. We built a closed loop: **Observe, Understand, Respond, Inform**—and the camera closes the loop by verifying the flock actually recovered."

**[Slide 13 — How it works | 2:10 – 2:22]**  
**Rami:** "Cameras fuse into one floor map; Edge AI detects every bird; an agent combines behaviour with temperature and humidity, then an ESP32 drives the fan safely and explains every decision."

**[Slide 14 — Camera network | 2:22 – 2:47]** *(4 crisp clicks, one layer per sentence.)*  
**Rami:** "**1:** Behind the scenes YOLO11n detects every bird per camera. **2:** ByteTrack tracks each ID and the Raspberry Pi fuses views into one floor map over MQTT. **3:** The ESP32 reads the T/RH probes, applies the Pi's target within hard firmware limits, and reads the tachometer. **4:** **Safety never depends on the Pi**: if the fan hits zero rpm, the ESP32 alarms in 20 seconds, and if nobody answers, it sends an SMS itself—even with no Pi and no internet."

**[Slides 15–16 — Detector & Multi-camera fusion | 2:47 – 3:07]** *(Don't linger on Slide 16's `1.9 ID switches`.)*  
**Rami:** "Can cheap hardware do it? Our **5.3 MB** YOLO11n, trained across three countries, reaches **0.97 mAP50** on a barn it never saw."  
*(Click to Slide 16.)*  
"And on real multi-camera footage, fusion collapses **203 raw boxes into 108 unique birds** within **7 cm** and **0.94 precision**.and a **100%** floor coverage."

**[Slide 17 — Edge quality | 3:07 – 3:19]** *(Keep it punchy—one clear trade-off.)*  
**Rami:** "On the edge, dropping to a 320-pixel substream shrinks a bird from 217 to 36 pixels—losing just **0.07 confidence** while delivering **8× more updates** with the same tracker ID."

**[Slide 18 — Per-bird digital twin | 3:19 – 3:33]**  
**Rami:** "For a single sick bird, a naive 'still for 30 seconds' rule falsely flags many healthy broilers. Comparing each bird's movement, isolation, posture, and 0.84-second panting windows **against its own flock** cuts false alerts. And we never diagnose: we flag, the farmer confirms."

**[Slide 19 — Measurements | 3:33 – 3:50]**  
**Rami:** "Here is what we measured and where: **3.98 fps** for ~225 birds on a cooled Pi 4 with no accelerator; **1.35× real time** on the five-bird pipeline; a **1-hour soak with zero throttling**; and **20 out of 20** simulated Pi crash tests where the ESP32 kept the fan above minimum ventilation."

**[Slide 20 — Behaviour Model (Better Than Guessing) | 3:50 – 4:00]** *(Short.)*  
**Rami:** "Across 10 behaviours on 7 unseen videos, the model hits **0.51** average precision versus **0.10** by chance—spotting feather pecking at **15×** chance."

**[Slide 21 — Distillation (Teacher → Student) | 4:00 – 4:10]** *(Short.)*  
**Rami:** "To run that on the Pi, we distilled an **EfficientNet-B0** teacher into a **5.9 MB MobileNetV3-small** student: **30 ms per bird**, beating its teacher (**0.514 vs 0.498**), kept in float after INT8 halved panting accuracy."

**[Slide 22 — Farmer app | 4:10 – 4:25]**  
**Rami:** "Everything reaches our bilingual **Flutter** app—English and Arabic, with spoken audio—backed by **Firebase** roles and **177 automated tests**. Every alert includes a red box, a clip, and a timeline, and the farmer's confirmation feeds back as a label.  
*(Gesture to the box.)*  


---

### BLOCK 3 — MAY (Slides 23–24 Live Demo | 4:25 – 5:15)

**[Slides 23–24 — Proof Divider & Live Box Demo | 4:25 – 5:15]** *(Skip Slide 23 divider in 1 click. Keep Slide 24 on screen for ~45 s while the box runs.)*  
**May:** "And now let's show it LIVE .In front of you is our physical exhibit: real cameras, an ESP32, a real 12 V PWM fan with tachometer, and 3D-printed chicks—connected live to our Android app."

1. *(Gather chicks in the centre; click 1 on slide.)*  
   **May:** "**First:** the chicks gather in the centre—huddling. Watch the fan and the phone: within seconds, the agent detects the crowd, ramps the fan down toward minimum ventilation—never below **20%**—and the phone updates with the new speed and *Why*."  
   *(While waiting 10–15 s for the physical fan/phone to settle, keep talking smoothly:)*  
   "Note the engineering distinction: in demo mode the camera acts alone in seconds so you can see it live; on a real farm, the thermometer must agree and the behaviour must persist for five minutes."

2. *(Separate one chick apart/on its side; click 2 on slide.)*  
   **May:** "**Second:** one chick stays apart and still. The fan stays steady—climate does not overreact—while the app flags that single bird." *(5–8 s for alert.)*

3. *(Cut internet / trigger offline fallback; click 3 on slide.)*  
   **May:** "**Third:** we cut the internet—and the critical alert still reaches the farmer by **SMS**." *(5 s to confirm.)*

*(Step back, gesture to Slide 25.)*  
**Ma:** "And here is that exact same pipeline on real commercial barn footage—Rami."

---

### BLOCK 4 — RAMI (+ MAY ON FINAL LINE) (Slides 25–31 | 5:15 – 7:10)

**[Slide 25 — Video demo | 5:15 – 5:40]** *(The 20 s silent video autoplays; narrate calmly in sync.)*  
- *(0:00–0:06)* **Rami:** "Real four-camera barn footage—every bird detected."  
- *(0:06–0:11)* **Rami:** "Fusion turns **197 boxes into 104 unique birds** on one floor map."  
- *(0:11–0:16)* **Rami:** "The digital twin isolates **Bird #026**."  
- *(0:16–0:20)* **Rami:** "It walked 3 cm against the flock's 13 cm median, and sits 0.71 m from its nearest neighbour."  
- *(Phone slides in)* **Rami:** "Seconds later, the farmer gets the alert: still 28 s, activity −78%. A concept preview on public footage, not a farm measurement."

**[Slides 26–28 — Cost & Business Model | 5:40 – 6:15]** *(Skip Slide 26 divider in 1 click. Be upfront on Slide 27's numbers so Q&A can't catch you.)*  
**Rami:** "Is it affordable? Our prototype electronics cost **810 TND**. A barn kit is estimated at **2,300 TND** against **26,500 TND** lost yearly on a 10,000-bird reference house. If deaths fall by the published **16.5%**, payback is roughly **6 months**—a literature transfer we will validate in our pilot. Separately, variable-speed drives save **36%** of fan energy in simulation."  
*(Click to Slide 28.)*  
"Our business model starts with small-to-medium broiler farms of **1,000 to 5,000 birds**, Our value proposition is simple: spot stress hours earlier, act on climate automatically and safely, and explain every decision on the farmer's phone."

**[Slides 29–30 — Limitations & What's next | 6:15 – 6:50]**  
**Rami:** "Finally, what we haven't yet solved plainly:  
Our T/RH and ESP32 safety layer already runs 24/7, but **night vision** still needs infrared cameras; **panting** drops to chance on unseen camera setups, so it stays out of the control loop; and **real-farm validation** is pending."  
*(Click to Slide 30.)*  
"That is our Phase 3 roadmap "Hopefully": fine-tune on our own footage, move to **Pi 5 + Hailo** for full-house per-bird tracking, add **infrared cameras**, and run our **10-day A/B trial in Zaghouan**."

**[Slide 31 — Thank you & Q&A Loop | 6:50 – 7:10]**  
*(May steps forward beside Rami. The 24 s Q&A loop video plays silently behind them.)*  
**May:** "Back to 2:47 a.m., Pen B. A chicken still can't call a doctor."  
*(2-second pause.)*  
**Rami:** "But now, someone is watching."  
**Both:** "We are **Team Chick-Eye**. Thank you—we are ready for your questions."
