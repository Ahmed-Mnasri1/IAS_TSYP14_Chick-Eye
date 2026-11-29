# Final pitch: 5 minutes, 13 slides

Open the deck with **`?cut=5`** (`npm --prefix pitch/deck run dev`, then `http://localhost:5181/?cut=5`).
The full 34-slide deck (no `?cut`) stays open in a second tab for Q&A. English, 5 min + 5 min Q&A
(challenge rules). About 640 spoken words plus a 30 s video at 130 words per minute; rehearse with a timer.

Every number below is in `experiments/SCORECARD.md`, `ERRATA.md`, `docs/economics.md` or
`cv-feasibility/results/panting_v3/README.md`. Say "simulation" or "estimate" where the slide does.

| # | Slide | Time | Say |
|---|---|---:|---|
| 1 | Cover | 0:10 | "We are Chick-Eye. We built Smart Poultry Guardian, a system that watches the birds, not just the air." |
| 2 | The problem | 0:25 | "In Tunisia a farmer checks a broiler house two to four times a day, never at night. When a fan stops or the air turns humid, two to six hours can pass before anyone reacts, and birds suffer within minutes. Last summer's heat waves killed whole houses in Zaghouan and Nabeul. The thermostat, the farmer's eyes and the logbook never talk to each other." |
| 3 | What birds tell us | 0:25 | "Birds show stress before the thermometer does. Huddling: cold. Spreading and panting: heat. Leaving a wall: a draught. Crowding the feeder is normal, and we must not react to it. And one bird still while the others move may be unwell: that one goes to the farmer, never to an automatic action." |
| 4 | Our solution | 0:20 | "Smart Poultry Guardian closes the loop: observe the flock, understand it with temperature and humidity together, act on ventilation, and inform the farmer. The same camera then checks that the birds recovered." |
| 5 | How it works | 0:25 | "Cameras are fused into one floor map; on a barn our detector never saw, it finds birds at 0.97 mAP. An agent on a Raspberry Pi turns behaviour, temperature and humidity into one fan decision with a reason. Humidity matters: at the same temperature, birds feel two and a half degrees too hot at 40 % humidity, and eight at 85 %." |
| 6 | Control and safety | 0:20 | "The fan is driven by an ESP32 with hard limits in firmware. If the Pi dies, the ESP32 runs a plain thermostat on its own: in twenty crash tests it took over in about two minutes, the fan never dropped below minimum ventilation, and the farmer got an SMS in about ninety seconds, without internet." |
| 7 | Per-bird twin | 0:25 | "For the single odd bird, each chick in our pilot pen carries a colour mark, so it has its own twin: where it is, how much it moves compared with the others, when it last drank, and a panting score. On real farm footage, a naive 'still for thirty seconds' rule flags two thirds of healthy birds; comparing each bird with its flock cuts false alerts twenty-eight times." |
| 8 | What our tests say | 0:25 | "We measured honestly. Trained on ten farm videos and tested on five others, our panting model ranks panting twice as well as our first one on familiar cameras. On a camera setup it had never seen, it is no better than chance. So before any panting alert reaches a farmer, the pilot labels its own birds and we fine-tune. Until then it is a suggestion to check, never a diagnosis." |
| 9 | Live demo | 0:35 | Speaker A talks, speaker B moves the chicks (see the slide notes; the phone stands by the jury). "Chicks spread: calm, fan at base speed. We gather them: the fused map sees the crowd. The fan reacts, and the phone says why." **If the box fails, say so in one line: the video on the next slide shows the same idea on a real barn.** |
| 10 | Video demo | 0:30 | Plays by itself, 30 s, silent: talk over it. "Four cameras in a real broiler house. Each sees part of the flock, many birds twice. We fuse them: 197 boxes become 104 unique birds on one floor map. From that map, each bird gets its own record: how much it moves, where it stands, whether it stays still while the others move." If asked: the per-bird risk shown is a concept preview. |
| 11 | Cost | 0:20 | "The prototype is about 960 dinars of parts. A barn kit is about 2,300. If deaths fall as much as in the published study, that pays back in about six months on a 10,000-bird farm. Separately, variable-speed fans save about a third of fan electricity in our simulation." |
| 12 | Impact | 0:20 | "A fan or power failure raises an alarm in under two minutes instead of hours. A watch that never sleeps. About four tonnes of CO2 a year less per house from the fans alone. Next: the Zaghouan pilot, then forecasting stress before it shows." |
| 13 | Thank you | 0:10 | "Technology should help farmers see what they cannot watch all day. Thank you." |
|   | **Total** | **4:50** | 10 s spare for clicks |

## Q&A: the questions a jury rehearsal found hardest

| Question | Short answer (then point to the source) |
|---|---|
| "Show the ESP32 cutting the fan and sending the SMS on real hardware." | Show the Gate 1 video if it exists. If not: "The firmware's C++ matches our Python reference tick by tick on 11 of 14 scenarios; the bench test is our next step, here is the checklist." `docs/bench_gate1.md` |
| "Pull the ESP32's power at 34 °C: what does the fan do?" | Know the answer from the bench before the final. Today a hung ESP32 with its pin floating can leave the fan slow, because of the 10 kΩ pull-up on the transistor; the fix is one resistor to ground so a dead controller means full ventilation. |
| "What exactly does the camera add? The ESP32 staged thermostat alone saves 56 % energy." | "The energy saving comes from variable speed, not from the camera. The camera does what a thermostat cannot: it sees humid heat stress, a fan that spins but moves no air, and one bird that is unwell." `docs/economics.md`, E1, E3 |
| "US 11,744,223 B2 already uses cameras and posture to steer ventilation." | "Yes, Zhejiang University, 2023. It sets outlet valves from presence and standing or lying. We fuse temperature and humidity into felt temperature, verify the birds recovered, keep an independent safety controller with SMS, and alert on single birds." |
| "Six-month payback, or two years?" | "Two benefits, two investments. The monitoring kit pays back in about six months only if mortality falls as in the published study, which our pilot will measure. Variable-speed fans pay back in about two years if the drives cost under 5,000 to 8,000 dinars." `docs/economics.md` |
| "Your panting model fails on a new camera. Why trust it?" | "We don't, yet. That result is why the pilot labels its own birds before any alert reaches a farmer. Our tools for that are ready: recording, labelling, fine-tuning." `results/panting_v3` |
| "Did you stand in the Zaghouan house?" | Answer truthfully with the date of the visit and what you measured there. |
