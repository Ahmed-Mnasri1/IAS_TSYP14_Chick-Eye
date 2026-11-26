# Can the farmer find the same chicken after an alert?

On a ten-minute overhead recording, the Raspberry Pi publisher retained the correct bird's ID in 50 of 52 eligible checks after 30 seconds and 36 of 48 after 60 seconds. Twice at 60 seconds the original ID pointed to another labelled bird. The longest uninterrupted sequence of matched sampled observations for one bird lasted 313.12 seconds. Individual alerts should carry an incident image or clip, the time and the zone. Identity across a break needs confirmation before histories are combined.

## Hardware replay

The Pi 4B ran the workspace publisher and twin on two continuous 1920 × 1080, 25 FPS Big Broiler recordings, once each. It used YOLO11n multisource NCNN at 480 pixels, confidence 0.35, persistent ByteTrack, a 5 FPS tracking target and a 10-second reporting interval. An instrumentation wrapper recorded frame indices and tracked boxes, and intercepted MQTT locally. The publisher produced 58 reports per recording and zero anomaly alerts. Follow-up checks below are hypothetical alert times. These tests measure identity, not the sensitivity of an anomaly detector. One hardware temperature reading during the overhead run was 83.7 °C.

| Measurement | Angled, clip 055 | Overhead, clip 091 |
|---|---:|---:|
| Source duration | 608.76 s | 600.00 s |
| Tracking updates | 871 | 832 |
| Achieved tracking rate over sampled span | 1.43 FPS | 1.39 FPS |
| Distinct tracker IDs emitted | 32 | 36 |
| Median tracked-box count per update | 10 | 8 |
| Matched visible reference observations | 92 / 156 | 4,987 / 5,125 |
| ID changes across adjacent matched observations | 2 / 72 | 2 / 4,790 |

Angled labels cover selected short segments. At 113.68 s the bird labelled 2405 matched tracker ID 14. At 114.24 s it matched ID 19. Overhead labels cover eight birds across the recording. Bird 3557 matched nine tracker IDs at different times. Missing observations can hide switches, so the adjacent-change count alone understates fragmentation.

## Farmer follow-up checks

At each whole minute, take the first processed frame and select birds with matched labels. At 30 and 60 seconds, use the first processed frame at or after the target time, within three seconds. Include a trial only if the original bird has a visible reference label at the endpoint. Each bird can contribute multiple trials. An endpoint success does not establish continuous identity between checks.

| Overhead configuration | Distinct IDs | Correct at 30 s | Correct at 60 s | Original ID on a different labelled bird at 60 s |
|---|---:|---:|---:|---:|
| Current publisher | 36 | 50 / 52 | 36 / 48 | 2 |
| One tracker update per 10 s | 28 | 47 / 51 | 35 / 49 | 0 |
| Shorter lost-track buffer, 8 updates | 36 | 50 / 52 | 36 / 48 | 1 |
| Looser matching, match_thresh 0.90 | 15 | 51 / 52 | 41 / 49 | 2 |
| Current publisher plus experimental ID handoff | 30 | 50 / 52 | 36 / 48 | 2 |

Of the 48 one-minute checks with the current publisher, nine found the bird under another ID and one was unresolved. Looser matching improved endpoint retention on this recording but increased observed changes between adjacent matches from two to four. Settings comparisons replayed the overhead run's cached detector inputs through ByteTrack on the Pi. The default replay reproduced every live track ID on every sampled frame. The sparse comparison used the first available detection frame in each ten-second bucket. These single-clip alternatives are exploratory.

## Reconnecting a changed ID

An offline experiment replayed the detections in time order. It linked a new ID to a recently missing ID only when the match was unique in both directions, the gap was at most three seconds, the new box area was 0.67–1.5 times the earlier area, and the centre moved no more than half the earlier box diagonal. Each identity could belong to only one visible track at a time.

On the overhead recording the rule made six handoffs. One was verifiable at both endpoints and correct: raw IDs 39 and 61 both matched reference bird 3557 at the handoff around 530 s. The other five lacked a matched reference at one or both endpoints. The angled recording produced one unverifiable proposal. This evidence is insufficient to enable automatic history merging. The production publisher and its settings were unchanged by the experiment.

## Evidence and scope

### Red-box recovery after a tracker ID change

A second Pi experiment seeded a red box on a known bird, then tried to locate it using its last position, size and colour histogram. The matcher could choose any candidate regardless of ID or leave the box off. It used original video pixels and cached Pi detections. Reference labels selected the test events and scored the answers. Each natural-change trial began at the last matched observation before a changed ID and ended at the next match within ten seconds. This tests recovery given a correctly seeded alert. It does not measure anomaly detection or the time needed to recover after an initial abstention.

| Natural ID changes | Correct box | Wrong labelled bird | Box with unverified identity | Box withheld |
|---|---:|---:|---:|---:|
| Overhead, position and size | 6 | 2 | 0 | 15 |
| Overhead, position, size and appearance | 4 | 0 | 0 | 19 |
| Angled, position, size and appearance | 1 | 0 | 1 | 0 |

In the angled case with an unverified selection, the chosen box differed from the reference-matched target box. In separate overhead trials sampled every 30 seconds, the appearance matcher compared endpoints after ignoring intermediate observations. It selected the correct box in 103/103 eligible trials after three seconds and 104/109 after ten seconds, withholding five boxes. Most of these easier trials retained the original tracker ID. The overhead birds carry visible colour marks, so appearance-based recovery needs testing on unmarked birds.

[Verified overhead example](redbox-example.jpg) · [Overhead results](overhead-redbox.json) · [Angled results](angled-redbox.json) · [Evaluation script](../../scripts/evaluate_redbox_recovery.py)

### Ten-second search with several reference views

The Pi compared two rules on 28 actual ID changes with complete ten-second windows: 23 overhead, two angled, and three in a separate MVBroTrack camera-9 recording. Two further events ended too close to the end of that recording. Each trial started at the last reference-matched observation before the ID change. The search used up to four recent views, bounding-box size, colour and a short motion prediction. The first rule displayed a box after one qualifying match. The second required the same candidate on consecutive updates. The reference identities were used to select and score trials.

| Confirmation rule | Correct at least once by 3 s | By 5 s | By 10 s | Ever boxed a known wrong bird | Ever displayed an unverifiable box | Withheld throughout |
|---|---:|---:|---:|---:|---:|---:|
| One update | 5 | 6 | 7 | 3 | 12 | 13 |
| Two updates | 4 | 5 | 6 | 3 | 9 | 15 |

Columns overlap. A later recovery cannot erase a wrong box. Only two one-update trials and three two-update trials recovered the target with every displayed box verified correct. Of the 19 overhead losses where the earlier single-attempt appearance matcher abstained, continued searching recovered one with the first rule and zero with the second.

Some camera-9 birds had colour marks. For a separate unmarked-bird check, one bird beside a feeder in PIO recording 0004 was followed manually on a tracker-blind contact sheet. In a fixed-stride replay with a forced three-second observation gap, the first confirmed correct box appeared at 3.20 s or 3.85 s, respectively, after the seed. Later boxes extended beyond the manually verified span. This one stationary target retained its raw tracker ID and contributes no natural-ID-change trials to the table.

The tested rules remain experimental. Use the incident clip and last confirmed location after identity becomes uncertain. The next comparison should test a bird-specific appearance descriptor on manually labelled crossings of unmarked birds.

[Per-trial outcomes and feeder reference points](search-results.json) · [Ten-second search evaluation](../../scripts/evaluate_redbox_search.py)

Frame indices are zero-based. At each sampled frame the evaluator matched boxes one-to-one against visible reference labels by maximising the number of matches with IoU at least 0.50, then total IoU. Unmatched reference birds remain in the coverage denominator. The compressed CSVs record the reference and assigned ID per eligible observation. The JSON includes settings, counts, per-bird results and handoff checks. Camera setups from this dataset family were represented during model development. Performance on the pilot farm remains unmeasured.

[Big Broiler dataset](https://datasets.ilabt.imec.be/broilertracking/) · [Scores](scores.json) · [Overhead matches](overhead-matches.csv.gz) · [Angled matches](angled-matches.csv.gz)
