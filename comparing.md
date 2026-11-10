# 🖼️ Comparing the Phase 1 posters

*29 Oct 2026. Updated the same evening with a third draft (the v2 pptx) and the final merged poster.*
- *Ala's poster: [poster/TSYP14_IAS_Phase1_Poster_preview.pdf](poster/TSYP14_IAS_Phase1_Poster_preview.pdf).*
- *Your poster: [poster/Smart-Poultry-Guardian_TSYP14_Poster.pdf](poster/Smart-Poultry-Guardian_TSYP14_Poster.pdf).*
- *Third draft: [poster/Smart_Poultry_Guardian_Phase1_Poster_v2.pptx](poster/Smart_Poultry_Guardian_Phase1_Poster_v2.pptx).*
- *All three use the official template and its 9 sections. Ala's 18-page project note was also read; its English version is in [poster/](poster/).*
- ***Final merged poster:** [poster/final.pdf](poster/final.pdf) (last section).*

---

## ⚖️ Short verdict

- **Both posters are good and close.** Neither is clearly better overall.
- **Ala's is stronger on honesty and real data:**
  - the farmer's own numbers;
  - a realistic pilot;
  - a clear safety story.
- **Yours is stronger on what the score sheet checks:**
  - the chosen solution wins its own comparison table;
  - the TO-BE map uses the same notation as the AS-IS map;
  - it includes our own test results and impact in numbers;
  - it is already anonymous.
- **Ala's version can't be submitted as it is**, because it shows team names (see below).
- **Best option:** submit yours, after adding 4–5 things from Ala's (last section).

**🎲 Rough Phase 1 guess (ours, not official):**
- yours ≈ 20–22 / 25;
- Ala's ≈ 18–21 / 25, once the names are removed.

> [!WARNING]
> Ala's poster and the v2 pptx both carry names or "[Team Name]" in the header or the PDF metadata. Any one of these can get a submission rejected, so anonymity is checked first, before quality.

---

## 👀 At a glance

| | Ala's poster | Your poster |
|---|---|---|
| Title | Behaviour-in-the-loop ventilation against heat stress | Smart Poultry Guardian: vision-in-the-loop T & RH control |
| What it controls | Ventilation, from temperature + behaviour | Temperature and humidity (fans, pads, heater), from behaviour |
| Test scope | 5 chicks, 0.5 m² pen, 2 weeks | One zone of a real broiler house, Nov–Dec |
| Baseline numbers | 2–4 checks/day, 2–6 h delay (**from the farmer**) | 74 % time at right temperature (another study), 2 checks/day (EU minimum) |
| Comparison table | A wins (3.75), but **C is selected** (3.65) | **C wins (4.15)** and is selected |
| TO-BE map | Architecture blocks (sensors → AI → controller → app) | Swimlane, same style as the AS-IS |
| Own test results | None | Chicken detector: mAP50 0.88, 65 ms per frame on CPU |
| Impact | Targets for the pilot (≥ 90 % in range, kit ≤ 615 TND) | Estimates (< 2 min, ≈ 4,400 TND/yr, ≈ 825 kg/yr) |
| Mobile app | Yes (alerts, history, manual override) | Not named |
| Anonymous | **No** | Yes |

---

## 📘 Ala's poster

**💪 Strongest points**
- ✅ **Real farm data.** The baselines (2–4 checks a day, none at night, and 2–6 h before anyone reacts) come from the Zaghouan farmer, and the poster cites the interview. The AS-IS score rewards exactly this.
- ✅ **The farm has agreed to host the test** (stated in Ala's note). This is a big advantage.
- ✅ **Honest tone.** Targets are set before testing, and the poster claims no gain yet. Judges who look for rigour will like it.
- ✅ **Better standard choice.** The WOAH animal-welfare code (ch. 7.10) lists the behaviour signs a camera can see: huddling or spreading, panting, wing spreading. It is a strong reason to use a camera, and your poster doesn't have it.
- ✅ **Newest closest science.** Guo et al. 2026 uses panting rate to correct the temperature birds actually feel.
- ✅ **Clear safety story.** "Remove the AI layer and you get mode A": the basic controller always works without the AI, and there is a backup thermostat.
- ✅ **Mobile app included** as the top layer: alerts, history and remote manual mode.
- ✅ **Richer AS-IS map.** It has 5 lanes, including vet and records, and counts power or water cuts and the missing event log as a bottleneck.
- ✅ **Cheap, buildable pilot** with a costed kit (495–615 TND).

**🩹 Weak points (honest)**
- ❌ **Not anonymous.** The header shows:
  - "R. Touati · A. Jouili";
  - "IEEE IAS Student Chapter, SUP'COM";
  - the placeholders "[Team Name]" and "[Member 3]".

  The PDF's hidden author field also says "Iskandar Ghorbel", inherited from the template. Any one of these can get the submission rejected.
- ❌ **The comparison table picks the loser.** A scores 3.75 and C 3.65, yet C is selected. The argument "C would score 3.80 if it made no more false alarms" is clever, but a judge grading "comparative methodology" sees the table and the conclusion disagree.
- ⚠️ **5 chicks in a 0.5 m² pen looks like a lab test, not an industrial process.** This can cost points on industrial relevance. Ala's own note admits it is "not very close to an industrial building".
- ⚠️ **The title doesn't match the test.**
  - The title says "against heat stress".
  - The pilot uses chicks in November, which need warmth and won't face natural heat stress.
  - The note itself says the heat threshold used (THI 30.6) doesn't apply to chicks.
  - Humidity appears only inside THI.
- ⚠️ **TO-BE is an architecture diagram, not a process map.** Judges can't put it next to the AS-IS map to see what changed at each step.
- ⚠️ **One patent is described wrongly** in the note: "US 11,744,223 B2: the camera reads airflow ribbons, not behaviour". I checked [Google Patents](https://patents.google.com/patent/US11744223B2/en). Claim 1 also uses the camera to detect whether animals are present in each pen and whether they stand or lie, then adjusts the air outlets. So it is **close prior art** to mode C and must be addressed, not dismissed. Your poster describes it correctly.
- ⚠️ **No own results.** Our detector test is in the repo, but the poster doesn't use it.
- ⚠️ **Impact has no estimated gain.** "kWh / day" has no number at all.
- ⚠️ **Layout and readability:**
  - lots of empty space in the approach and impact boxes;
  - slightly smaller text (19 pt typical vs 21 pt);
  - "[ QR ]" and "TSYP Code: [to add]" still to fill in.

**🛠️ Tips to improve it**
1. **Remove all names, "SUP'COM" and "[Team Name]" first.** Then clear the author in the PDF properties.
2. **Make the selection follow the table.**
   - Either score "C built on A" as its own column,
   - or set the weights from B1–B4 *before* scoring and accept the result.
   - Don't select an option that loses its own table.
3. **Match the title to the test:** "behaviour-in-the-loop climate control (heat *and* cold)". Chicks in November are a cold-stress case.
4. **Redraw the TO-BE as a swimlane** with the same lanes as the AS-IS. Keep the architecture as a small inset.
5. **Fix US 11,744,223 B2.** Describe it correctly, then state the difference: zone T/RH diagnoses the cause, the camera checks recovery, and the controller stays deterministic.
6. **Add one line of our evidence** (mAP50 0.88, 65 ms per frame on CPU) to section 7.
7. **Show the pen as step 1 of a scale-up:** pen → one zone → whole house. This answers the "not industrial" objection.

---

## 📗 Your poster

**💪 Strongest points**
- ✅ **Anonymous and clean:** no names, and the hidden PDF data is scrubbed.
- ✅ **Consistent method.** C wins the comparison (4.15 vs 3.35 and 3.05). It stays first even if any single weight is tripled or set to zero.
- ✅ **TO-BE in the same swimlane style as the AS-IS,** with B1–B4 marked as removed. The before/after is easy to read.
- ✅ **Humidity really is in the loop.** Humidity is its own bottleneck (B2), backed by the Aviagen figure: at 80 % RH, chicks need air 9 °C cooler. It covers heat, humid heat and cold, which matches our core framing.
- ✅ **Our own evidence:** a chicken detector at mAP50 0.88, running in 65 ms per frame on a CPU. Few teams will have results in Phase 1.
- ✅ **Impact in numbers,** with the assumptions written under them.
- ✅ **Real industrial scale:** one zone of a real broiler house.
- ✅ **Concrete standards:** EU 2007/43/EC limits and ISA-18.2 alarms.
- ✅ **Easier to read:** bigger text and fewer words.

**🩹 Weak points (honest)**
- ⚠️ **Baselines don't come from our farm.**
  - "74 %" comes from one commercial house in another study.
  - "2 / day" is the EU legal minimum.

  Ala has the farmer's real numbers.
- ⚠️ **The AS-IS map is still an assumption** ("to confirm on site").
- ⚠️ **The impact numbers borrow a 16.5 % mortality cut from a different study and context.** In big bold type, they can look over-claimed next to Ala's caution.
- ⚠️ **The table can look tuned for C.** The heaviest criterion (30 %) is the one where C gets 5/5, and the scores have no stated evidence.
- ⚠️ **"One zone of a real house by December" is ambitious.** The farm agreed to a small pen test; a full zone isn't confirmed.
- ⚠️ **Missing compared with Ala's:**
  - WOAH ch. 7.10;
  - Guo et al. 2026;
  - the mobile app;
  - the "works without AI" safety story;
  - the power-cut alert.
- ⚠️ **Small text inside the TO-BE map.** Check that it is readable from 1 m when printed.

**🛠️ Tips to improve it**
1. **Use the farmer's numbers as baselines:** 2–4 checks/day with none at night, and 2–6 h before reacting. Keep 74 % as background.
2. **Add WOAH ch. 7.10** to Standards and **Guo et al. 2026** to Literature (Ala verified both).
3. **Name the mobile app** in section 8, in one line: alerts with a clip, live T/RH, confirm or reject.
4. **Add the fail-safe line:** "the basic controller runs without the AI; remove the AI and you get approach A."
5. **Label the impact numbers "estimate, to be measured"** next to them, not only in the small print. Or add Ala's pilot target (≥ 90 % of time in range).
6. **Show the path:** small pen pilot (Ala's) → one zone → whole house.
7. **Give a one-line reason for each weight** in the comparison table, tied to B1–B4.

---

## 📙 The third draft (v2 pptx)

**💪 Strongest points**
- ✅ **The clearest wording of the three.** The title *"turning chicken behaviour into an automatic, safe correction of temperature and humidity"* and the line *"the controller never looks at the chickens"* say the problem in one breath.
- ✅ **Simple approaches.** A, B and C are written so a non-specialist gets the difference at once.
- ✅ **The most honest matrix.** C scores *lower* than A and B on safety and feasibility, and still wins (4.00). A judge trusts a table where the winner has visible weaknesses.
- ✅ **A clear decision rule:** hot + panting → cool; cold + huddling → heat; otherwise alert the farmer.
- ✅ **Power cuts in the right place:** one cause of climate failure, detected when the fans don't respond.
- ✅ **A third relevant patent,** US 11,350,610 B2. I checked it: a camera compares behaviour with normal images, then zooms on the abnormal area.

**🩹 Weak points (honest)**
- ❌ **Not anonymous:**
  - "[Team Name]" is still in the header;
  - reference [11] names a team member ("A. Jouili, scoping note");
  - the hidden author is "Iskandar Ghorbel", from the template.
- ❌ **Text overflows** in sections 1, 2 and 4: lines run into the next box when printed.
- ⚠️ **Impact has no numbers:** "time in range", "loss avoided", "kWh" are labels only.
- ⚠️ **The TO-BE is an architecture diagram**, not a map in the AS-IS notation.
- ⚠️ **Baselines are weak:** "~10 min" and "+3 °C max" are literature and law, not the farm's numbers.
- ⚠️ **No own results**, and "over 90 % of one Bizerte flock" rests on one press article that we haven't checked.

---

## 🏁 Final poster: what came from where (built)

**📁 Files:**
- [poster/final.pdf](poster/final.pdf) (submit this);
- [poster/Smart-Poultry-Guardian_TSYP14_Poster_final.pptx](poster/Smart-Poultry-Guardian_TSYP14_Poster_final.pptx) (editable);
- [poster/Smart-Poultry-Guardian_TSYP14_Poster_final_preview.png](poster/Smart-Poultry-Guardian_TSYP14_Poster_final_preview.png) (preview).

```mermaid
flowchart LR
    Y["📗 Your poster<br/>layout · swimlanes<br/>our evidence · numbers<br/>anonymity"] ==>|base| F
    A["📘 Ala's poster<br/>farmer baselines · WOAH<br/>fail-safe · pen pilot · app"] -->|5 additions| F
    V2["📙 v2 pptx<br/>plain wording · A/B/C<br/>honest matrix · decision rule"] -->|6 additions| F
    V3["👁️ Poster v3<br/>chick-distribution panels<br/>detector on unseen flock"] -->|vision figures| F
    F(["🏁 poster/final.pdf"])
```

**How to read it:** the thick arrow is the skeleton. Your poster gives the final layout and method; the other three drafts each feed in the parts they did best. The lists below say exactly what each arrow carries.

**🧱 Base:** your poster (template use, swimlanes in the same notation, our evidence, impact in numbers, anonymity).

**📘 From Ala's:**
- the farmer's baselines in section 2: **2–4 checks a day, none at night; 2–6 h to react**;
- WOAH ch. 7.10 (it literally lists huddling, panting and wing spreading as signs of thermal discomfort) and Guo et al. 2026;
- the fail-safe: "C is built on A, so with the AI off, A still runs";
- the pen pilot as step 1 of the scope (pen → one zone → whole house);
- the app as the top layer, now a "farmer + app" lane in the TO-BE and one line in section 8.

**📙 From the v2 pptx:**
- the plain-language subtitle and problem sentence;
- the simple A/B/C wording, plus a ✓/✗ line for each: *sees the birds · fixes T & RH itself · checks birds recover*;
- its honest matrix structure (C weaker on safety), with criteria tied to B1–B4: **C 4.15, B 3.45, A 3.25** (C feasibility raised to 4 on 30 Oct);
- the decision rule, turned into a table in section 8;
- power cut as one cause (in B4 and the decision table), Malone's "~10 min" and US 11,350,610 B2.

**👁️ From poster v3 (computer vision):**
- **section 1:** three chick-distribution panels, all with the same thermostat reading of 26 °C: huddled (too cold), spread (comfortable), at the walls (too hot). This is the problem in one picture.
- **section 7:** our detector on a real, unseen flock, with the share of birds per zone and four evidence tiles.
- **section 8:** small versions of the same panels in the decision table, so the reader sees how a camera picture becomes an action.

**⏳ Still open:**
- **The pen vs zone decision** is now shown as a path: pen first, then one zone.
- **The farmer's numbers** must be documented at the visit.
- **Fill in the TSYP code.**
