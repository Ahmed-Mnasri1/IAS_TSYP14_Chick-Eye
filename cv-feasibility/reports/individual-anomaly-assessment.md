# How reliably can Chick-Eye flag one chicken for review?

**Engineering assessment · 26 November 2026**

Chick-Eye can flag possible panting in a particular chicken on recorded video. Its best tested setting detected two of three labelled panting episodes and generated 90 additional review events in ten minutes of annotated footage. At that rate, a farmer would have too many clips to inspect. The evidence supports offline review and a prototype demonstration. Reliable individual-bird notifications still require better behaviour recognition and field validation. [Evaluation data](../results/panting_v2/evaluation.json)

## What the system measures

The panting classifier takes three short-spaced crops of the same bird and scores visible panting. Three consecutive positive one-second observations on one track trigger a review event. The evaluation used annotated bird boxes, which isolates the behaviour classifier from errors in finding and tracking the bird. The separate Raspberry Pi tests measured tracking continuity. These experiments do not yet give an end-to-end accuracy figure for a live camera alert. [Training and evaluation notebook](../notebooks/individual_panting_v2_colab.ipynb) · [Pi tracking report](../results/pi_identity_replay/report.md)

The software also scores reduced movement, unusual body shape and distance from nearby birds. These are hand-set rules. For example, a stationary bird can receive a lower movement-anomaly score when its whole zone is resting. Their accuracy against human-labelled incidents remains unknown. An alert from one of these rules identifies behaviour worth inspecting; its score cannot establish the cause or diagnose illness. [Behavioural scoring code](../scripts/behavioral_digital_twin.py)

## What changed when we retrained

The original classifier frequently flagged inactive and sleeping birds. The retraining experiment gave five times the usual weight to 288 such examples the original model had flagged, among 6,257 training windows from four videos. We also tested a cheaper change: raising the original model's alert threshold from 0.336 to 0.553. Threshold selection used separate validation clips. All three settings below were evaluated on the same ten held-out videos. [Experiment notebook](../notebooks/individual_panting_v2_colab.ipynb)

| Setting | Labelled panting episodes detected | Unmatched review events | Inactive or sleeping windows falsely flagged |
|---|---:|---:|---:|
| Original classifier | 2 of 3 | 136 | 1,035 |
| Original classifier with recalibrated threshold | 2 of 3 | 90 | 722 |
| Retrained classifier | 2 of 3 | 300 | 2,139 |

A window is one scored observation of one bird. An unmatched review event is a sustained alert that could not be paired with a labelled panting episode on that track. These counts answer different questions: 722 misclassified windows do not mean 722 notifications. Incomplete annotations can also leave genuine behaviour unmatched. [Metric definitions and results](../results/panting_v2/evaluation.json) · [Evaluation implementation](../notebooks/individual_panting_v2_colab.ipynb)

Threshold adjustment removed 46 unmatched events while retaining the same two detected episodes. Retraining performed worse. The retrained model also used a different training set, so this comparison cannot isolate the effect of weighting alone. The ten test videos contained 5,629 scored windows, but all 44 positive windows came from two tracks in one video. That is too little independent positive evidence to estimate performance at another farm. [Evaluation data](../results/panting_v2/evaluation.json) · [Dataset and annotation protocol](https://github.com/decide-ugent/big-broiler-dataset)

## Will the red box still identify the bird?

On one overhead recording, the Pi's original tracker ID still pointed to the correct chicken in **50 of 52** eligible checks after 30 seconds and **36 of 48** after 60 seconds. In two of the one-minute checks the ID pointed to a different labelled bird. In a harder experiment restricted to 28 actual ID changes, searching for ten seconds with one-update confirmation found the correct bird at least once in seven trials and showed a known wrong bird at least once in three. A trial could count in both categories. These were seeded tracking checks; the two long Pi replays generated zero actual anomaly alerts. [Trial methods, outcomes and visual example](../results/pi_identity_replay/report.md)

For a demonstration, show the time, zone and box on the original incident clip. If live identity becomes uncertain, a last-confirmed location gives the farmer a useful lead without attaching the incident to another bird's history.

## Decision and next experiment

Keep the recalibrated original classifier as the offline baseline. The validation target was at least 50% of labelled sustained episodes recovered with at most two unmatched reviews per observed camera-hour. Neither candidate met it. On the held-out test, 90 unmatched reviews in ten minutes corresponds to 540 per observed camera-hour. This short, annotation-limited exposure is a benchmark rate; a field alert rate requires continuous footage from the intended camera. [Validation and test results](../results/panting_v2/evaluation.json)

The next question is whether the camera resolves the open beak clearly enough to distinguish panting from ordinary rest. The public footage includes a panting crop with the head at the box edge and an overhead view where the beak is difficult to see. Compare head crops and whole-bird crops on the same independently labelled birds, record when an observer cannot see the beak, and include resting and drinking near equipment. Choose the threshold on validation clips, then report missed bouts, unmatched events per camera-hour and wrong-bird overlays on fresh farm footage. [Source crop examples](../results/panting_v2/visibility.jpg)
