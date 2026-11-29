Salut Ahmed, j'ai fait un audit complet de main (docs/AUDIT_MAIN.md sur la branche ala). Tous les tests passent, mais voici ce qu'il te reste pour que la vision s'intègre avec mon agent :

1. Valider le contrat vision v1 (docs/vision-contract.md) et répondre à ses 8 points ouverts. On en parle en réunion.
2. Le publisher MQTT : un message par zone toutes les ~10 s sur zone/{z}/vision, selon vision.schema.json, avec boîtes, track ids et frame_wh. C'est le plus important.
3. Le flag image_quality.
4. Des tests pour ton code, retirer device=0 codé en dur dans video_test.py (ça ne marche que sur GPU NVIDIA), et ajouter lap dans requirements.txt.
5. Le benchmark sur le Pi 4B est fait (pi_benchmark.py, commit 513a971) : 1,12 image/s à 640 px avec suivi. C'est trop lent pour un suivi fiable des oiseaux. Prochaine étape : décider D4 ensemble, vision sur le laptop, ou tester une résolution plus basse ou un Pi 5. La caméra à acheter en dépend.
6. Les alertes santé : le flag « immobile 30 s » marque 6 oiseaux sur 8, il faut comparer chaque oiseau avec sa zone dans le temps, plus des clips de 10 s max.
7. Le halètement : dis-moi si tu peux le mesurer, sinon on le retire du pilote.
8. La nuit et la faible lumière : IR ou lampe allumée, à tester sur une vidéo sombre.
9. Passer les gros fichiers .mp4 et .pt (≈ 200 Mo) sur Git LFS ou en release.
10. Après l'installation de la caméra : annoter environ 200 images de Zaghouan, réentraîner, et calibrer la Gate 2 ensemble.

Les points 1, 2 et 5 sont prioritaires. Quand es-tu dispo pour la réunion ?

---

## Status of Ala's 10 points (2026-11-29)

| # | Point | Status | Evidence / next step |
|---|---|---|---|
| 1 | Vision contract v1, 8 open points | **open** | Meeting needed. Blocks the first end-to-end run. |
| 2 | MQTT publisher | done | `cv-feasibility/scripts/vision_publisher.py`, schema test in `edge/tests/test_vision_publisher_contract.py` |
| 3 | `image_quality` flag | done | `dark`, `lighting_event`; thresholds at Gate 2 |
| 4 | Tests, `device=0`, `lap` | done | 6 vision test files, `device=0` removed, `lap==0.5.14` pinned in `cv-feasibility/requirements.txt` (2026-11-29) |
| 5 | Pi 4 speed, decision D4 | **measured with cooling (2026-11-29)** | Heatsinks + fan: 1.86 / 3.98 fps at 640 / 320 px with ~225 birds; the five-bird pilot twin runs 1.35x real time on the Pi, 1 h soak never throttled ([report](cv-feasibility/results/pi4_cooled_report.md)). D4 can be: Pi 4 for the pilot pen. |
| 6 | Relative "odd bird" rule, short clips | done in code, **not on real pilot birds** | Twin `mode="relative"` (`experiments/E4`: 28x fewer false alerts than "still 30 s" on real-calibrated tracks); 5 s clips (`E6`) |
| 7 | Panting | **partly**: 2 of 3 episodes found, 90 extra review events in 10 min, positives from only 2 tracks | `cv-feasibility/individual-anomaly-assessment.md`. Not reliable enough for farmer alerts; see the plan below. |
| 8 | Night / low light | **open** | Test on a dark video once the camera (IR or lamp) is chosen |
| 9 | Big files to Git LFS | **open** | `.git` is 419 MB |
| 10 | Annotate ~200 Zaghouan frames, retrain, Gate 2 | **blocked**: no camera installed yet | |

---

## Review of the Codex plan (per-chicken digital twin)

**Verdict: the method is right; the scope is not.** It is a sound research plan for the months after
the competition, but it does not say what can exist by **12 December** (13 days), and it leans on one
dataset that cannot do what it needs.

What it gets right, and we keep:
* Three separate outputs: **novelty** (unusual movement), **current behaviour** (what the bird does now),
  **forecast risk** (what is likely next). Never mix them into one "illness probability".
* Labels must be independent, time-stamped and tied to one verified bird; splits by day, bird and
  flock, with overlapping windows of one episode kept in one split.
* Simple models first (logistic regression, gradient-boosted trees), calibrated probabilities, a threshold
  set against an **alert budget the farmer agrees to**.
* Distillation is the right tool for the Pi; **reinforcement learning is not** (no sequential decision
  with a reward yet). Agreed.
* Shadow mode, frozen model, prediction scored only after its follow-up window closes.

What must change:

1. **The teacher cannot see panting.** The checked ChickenAct / VideoMAE checkpoint
   ([Hugging Face](https://huggingface.co/amirivojdan/khoroos_action_videomae_base)) has 15 classes:
   body shaking, drinking, dust bathing, feeding, head scratching, litter pecking, litter scratching,
   pooping, preening, resting, running, standing, stretching, walking, wing flapping. **No panting, no
   sick or abnormal class.** It drops to 0.73 macro-F1 on an unseen farm (0.92 on seen farms).
   Panting labels exist in **Big Broiler** (behaviour #13 of 23, per-frame, with tracks). So: ChickenAct
   teaches the everyday behaviours, Big Broiler teaches panting.
2. **Licences.** ChickenAct and its checkpoint are **CC BY-NC-SA 4.0** (non-commercial); Big Broiler is
   **AGPL-3.0**. Fine for the competition and research; a paid "kit + subscription" cannot ship weights
   trained on them without permission. Say so in the business slide.
3. **"Probability of illness" cannot be trained or validated now.** There is no public dataset of
   tracked broilers with confirmed individual disease outcomes, and five healthy chicks for two weeks
   will produce almost no sick events. What we *can* predict and check is **thermal discomfort**: the
   onset of sustained panting, with temperature and humidity as drivers. Illness stays "acting
   strangely, please check" (novelty + behaviour), never a disease probability. The longer-term health
   target (gait) is a 2027 study, not a December deliverable.
4. **Identity is the real bottleneck, and for five birds it is cheap to solve.** Mark each chick with a
   different colour of livestock marker on its back. That gives a verified bird ID without re-ID
   research, so each bird really has its own twin. (On a 10,000-bird farm this does not scale; there the
   twin is per zone plus per track, as E4 shows.)
5. **Nothing can start without a camera.** "Replay a recording of the five pilot birds" assumes a
   recording that does not exist. Buying the camera (D4) is step zero.
6. **Panting needs pixels.** The beak must be resolvable: about 40+ px across the head. Choose the
   camera height and lens for that, and test before buying more.
7. **Unverified references.** Four links in the Codex plan could not be opened (the sites blocked the
   check): the heat-load study (PMC13463861), the repeated-gait study (PubMed 36584623), the early-gait
   prediction paper (S0168169926002462) and the MVBroTrack article (S0168169925005411). Open each
   by hand and confirm its title and content before citing it.

---

## Revised plan

### A. By 12 December: a real per-bird twin on the pilot pen, in shadow mode

Goal for the final: **five marked chicks, each with a live twin on screen (position, behaviour, time
since drinking/feeding, inactivity relative to the others), climate logged beside it, a panting score
per bird, and one honest table of what was observed.** No farmer notifications from the forecast yet.

| Days | Task | Done when |
|---|---|---|
| 1–2 | Buy and mount the camera (D4) above the pen. Mark the five chicks with five colours that nothing else in the pen has (run `pilot_twin.py --calibrate` on the empty pen first), under white light, not a red heat lamp. Draw the feeder and drinker zones (`equipment_rois_frac`). Start recording continuously with T/RH from the SHT31 and DHT22. | 24 h of video + climate on disk, timestamps aligned |
| 2–4 | **Per-bird timeline.** Detector at 320 px + colour ID per box → bird 1–5. Log per second: position, speed (60 s displacement), zone (feeder, drinker, other), visibility, nearest-neighbour distance. Twin in `mode="relative"` for inactivity and isolation. **Code done 2026-11-29** (`cv-feasibility/scripts/pilot_twin.py`, 9 tests). On real farm video with painted marks: blue, green, yellow 245/245 correct; purple failed against the farm's own pink marks ([results](cv-feasibility/results/pilot_twin/README.md)). | Replay of a crossing keeps the right colour on the right bird; timeline checked by hand on 10 random minutes **(still to do on the pilot recording)** |
| 3–6 | **Panting teacher.** Fine-tune a crop classifier on Big Broiler panting vs resting, sleeping, drinking, standing (whole camera setups held out). Start from the existing `individual_panting_v2` model; use ChickenAct's checkpoint for the everyday classes only. | Per-class precision and recall on held-out setups, with the confusion matrix. **Done 2026-11-29** ([results](cv-feasibility/results/panting_v3/README.md)): 10 training videos, split by video. Same camera setup: AP 0.24–0.29 over two runs vs v2 0.13 (chance 0.13); camera-change augmentation did not help. **New camera setup: at chance**, so pilot labels and fine-tuning are required. |
| 5–8 | **Student on the Pi.** Distil the teacher into a small crop model (MobileNet-class, 3 frames of one bird) trained on teacher scores + human labels; export INT8 NCNN; run on the 5 crops at 1 Hz. | Same held-out clips: student within 5 points of teacher; Pi latency and temperature logged over 1 h. **Done 2026-11-29**: float student 33 ms per bird on the Pi (4 threads); INT8 halves accuracy for 10 % speed, not used; 1 h soak passed ([report](cv-feasibility/results/pi4_cooled_report.md)). |
| 6–10 | **Label the pilot.** Two people label panting / not panting on sampled one-minute windows per bird (random windows + every high-score window), blind to the model. | Count of reviewer-confirmed episodes per bird, stated honestly even if small. **Tools done 2026-11-29**: `pilot_twin.py --save-windows`, `label_windows.py` (export a one-file HTML session, P/N/U keys, CSV; `import`; `agree` for Cohen's kappa), `panting_train.py --finetune` (from the v3 student, split by day). Tested end to end on MVBroTrack video. |
| 8–11 | **Forecast baseline.** "Will this bird start sustained panting in the next 15 min?" from felt-temperature error and its trend, flock at-walls/huddling, and the bird's own last 30 min. Logistic regression, calibrated; compare climate-only vs + flock vs + own history. If there are too few onsets, report it and show the model on Big Broiler episodes instead. | Table: n episodes, recall, false alerts per bird-day, warning time, for the three feature sets. **Code done** (`cv-feasibility/scripts/twin_forecast.py`, tests). On synthetic days, with 1 false alert per bird-day allowed, it catches at most 7 % of onsets: expect onset forecasting to be hard. |
| 10–13 | App and pitch: per-bird card (colour, behaviour now, panting score, risk, evidence clip); one slide with the numbers above, including what failed. | Demo runs from a recording if the live pen misbehaves. **Pitch done 2026-11-29**: `?cut=5` (12 slides, `pitch/SCRIPT_5MIN.md` with Q&A answers) and `?cut=8` (18 slides, `pitch/SCRIPT_8MIN.md`); results, twin, impact and limitations slides updated. The app's per-bird card is Ala's. |

What we will claim in the final: a per-bird twin that runs on the Pi for five identified birds, a
panting score measured against human labels, and a forecast evaluated on N episodes. What we will not
claim: illness prediction, or results at farm scale.

### B. After the final (January–March 2027): the Codex plan, at farm scale

Steps 1–6 of the Codex plan as written, with the corrections above:
1. Zaghouan house: identity without paint (re-ID across occlusions, tested with MVBroTrack's ground
   truth), several flocks, days split by date.
2. Teacher on ChickenAct + Big Broiler + Zaghouan labels; leave-one-farm-out evaluation.
3. Forecast of panting onset with individual history, calibrated per horizon, alert budget agreed
   with the farmer.
4. Gait study with dated individual gait scores (only with a vet and a protocol).
5. Active learning: review uncertain clips, teacher–student disagreements, and random ordinary clips;
   the independent test set never enters the selection loop.
6. RL only if a real sequential choice appears (for example which crop to process next under a fixed
   Pi budget), with a measured reward.

### Files this plan creates

* `cv-feasibility/scripts/panting_data.py`, `panting_train.py`, `panting_compare_v2.py`: **done** as scripts run on the laptop GPU (not Colab notebooks). ChickenAct everyday classes not added yet.
* `cv-feasibility/scripts/twin_forecast.py`: **done** (calibrated logistic regression and gradient-boosted trees)
* `cv-feasibility/scripts/pilot_twin.py` (colour ID, per-bird timeline, twin, Pi runtime): **done**, with `pilot_twin_markcheck.py` and `cv-feasibility/configs/pilot_zones.json` (placeholder zones: draw the real ones on the first frame)
* `cv-feasibility/results/pilot_twin/` (timelines, labels, evaluation table)

Not yet tracked in git: `cv-feasibility/individual_anomaly_colab.ipynb`,
`cv-feasibility/chickeye_track_anomaly_v1.npz`, `cv-feasibility/results/track35_review/`
(the novelty baseline the Codex plan starts from). Commit them with a short README line before
building on them.
