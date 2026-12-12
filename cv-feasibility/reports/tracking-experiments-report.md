# 🆔🐔 Chicken tracking on PIO: from one bird to the whole flock with unique IDs

*Chick-Eye · experiment report and protocol · 2026-11-06*

## 📌 Summary

Following one chicken is within reach now. Giving every chicken a unique ID that lasts more than a few seconds is not, and that is what these experiments must fix.

- **Already proven (PIO, Oct 2026):** our YOLO11n detector finds birds at mAP50 0.88. Detection plus ByteTrack tracking runs faster than real time on real 1080p CCTV.
- **The weak link:** on 3 minutes of video with about 245 birds, the tracker created 2,236 IDs. The median ID lived 5.8 s, and only 11.5 % lasted over 60 s.
- **What is missing:** PIO has boxes on still images but no identity labels on video. We cannot yet measure ID quality with standard metrics (IDF1, HOTA, ID switches).

The plan has four stages, each with a pass/fail gate:

1. **Step 0:** cut three short PIO clips and hand-label identities on a small region.
2. **Phase A:** follow one chosen bird for 3 minutes without losing it.
3. **Phase B:** track all birds and tune detector, frame rate and tracker until IDs persist.
4. **Phase C:** stitch broken tracks offline and test whether identity can survive tens of minutes.

If Phase C fails, anomaly rules stay at zone level, which is what the project already assumes.

```mermaid
flowchart LR
    S0["Step 0<br/>3 clips + identity labels"] --> G0{"Labels done,<br/>effort measured?"}
    G0 -->|yes| A["Phase A<br/>follow one bird"]
    A --> GA{"Success rate ≥ 0.9<br/>over 180 s?"}
    GA -->|yes| B["Phase B<br/>all birds, unique IDs"]
    GA -->|no| A
    B --> GB{"IDF1 ≥ 0.7 and<br/>median track life ≥ 60 s?"}
    GB -->|yes| C["Phase C<br/>long-term identity"]
    GB -->|no| B
    C --> GC{"≥ 50 % of birds keep<br/>one ID ≥ 10 min?"}
    GC -->|yes| P["Per-bird anomaly rules"]
    GC -->|no| Z["Zone-level rules only"]
```

**How to read it:** each diamond is a pass/fail gate. Failing a gate loops back to tune that phase again, except the last one: if long-term identity can't be reached, the project doesn't stall, it just keeps its anomaly rules at zone level (the safe default it already uses).

> [!NOTE]
> The gate thresholds are proposals. Revise them once the Phase B baseline (B1) has been measured.

> [!TIP]
> 🆕 **First sign of progress (9 Nov, Colab):** with YOLO11s trained for 30 epochs, the same 180 s of 0002.mp4 gave **896 IDs** (was 2,236), a **median track life of 15.1 s** (was 5.8 s) and **28.3 %** of tracks over 60 s (was 11.5 %), with ByteTrack unchanged ([results/colab_30ep/video_y11s_30ep/summary.json](../results/colab_30ep/video_y11s_30ep/summary.json)). A better detector alone almost tripled track life, but it is still far from the 60 s gate.

---

## 🏁 1. Starting point

We start from a working detector and one tracking run; nothing here is about identity accuracy yet.

**Dataset: PIO** ([Boniche et al., *Scientific Data* 2026](https://www.nature.com/articles/s41597-026-07114-5); [Zenodo 10.5281/zenodo.16686320](https://doi.org/10.5281/zenodo.16686320), CC-BY-4.0). Overhead 1080p cameras about 2 m above broiler houses in Panama, weeks 1 to 6.

| File | Content | Size | Use here |
| --- | --- | --- | --- |
| data.rar | 1,487 images, 327,289 bird boxes (YOLO format) | 1.5 GB | Train and validate the detector |
| Test 2025.rar | Images from a later, unseen flock | 71 MB | Check the detector generalises |
| 0002.mp4 | One raw Hikvision CCTV recording, 1080p, 30 fps, H.265 | 1.06 GB | All tracking experiments |
| Videos 2023.rar | More raw 24/7 recordings | 5.3 GB | Extra clips if 0002.mp4 is not enough |

The videos carry a 40-byte vendor header ("IMKH"). Strip it before OpenCV can read them: `tail -c +41 in.mp4 > out.ps`.

**Detector: YOLO11n fine-tuned 2 epochs on a laptop** ([model/yolo11n_pio_epoch2.pt](../model/yolo11n_pio_epoch2.pt), numbers from [results/eval_results.json](../results/eval_results.json)).

| Measure | Value |
| --- | --- |
| mAP50 / mAP50-95 (validation) | 0.882 / 0.528 |
| Precision / recall | 0.879 / 0.805 |
| Count error per image | 21.6 birds (19.1 %) |
| Latency, 1080p frame | 87 ms GPU, 65 ms CPU |

Recall 0.805 means about one bird in five is missed in a given frame. Every miss is a chance for the tracker to drop that bird's ID.

**Tracking run: [scripts/video_test.py](../scripts/video_test.py)** on the first 180 s of 0002.mp4 ([results/video_test/summary.json](../results/video_test/summary.json)). Settings: 5 fps sampling, imgsz 640, conf 0.25, Ultralytics ByteTrack with default settings.

| Measure | Value |
| --- | --- |
| Birds per frame (median) | 245 |
| Track IDs created in 180 s | 2,236 (about 9 per real bird) |
| Median track lifetime | 5.8 s |
| Tracks lasting over 60 s | 11.5 % |
| Processing speed | 93 ms per sampled frame, 0.61 × real time |

Two side findings matter for tracking. Light changes at about 104 s and 111 s wash the image out, so detections drop and many tracks die at once. A naive 30 s "immobile" rule flagged about 130 resting birds, so per-bird rules need long, reliable tracks before they mean anything.

Two settings of that run probably cost IDs and are tested first in Phase B:

- **conf 0.25.** ByteTrack recovers birds through a second matching pass on low-confidence boxes (0.1 to 0.25). Filtering at 0.25 before the tracker removes exactly those boxes.
- **track_buffer 30 frames.** Ultralytics keeps a lost track for `track_buffer` frames. At 5 fps that is 6 s, close to the 5.8 s median lifetime. That match is suggestive, not proven.

---

## 🧠 2. Key concepts

A tracker does not recognise a chicken; it only links today's box to the closest box from the previous frame. That is why IDs break so easily in a flock of look-alike birds.

| Task | Question it answers | Output | Tools we use |
| --- | --- | --- | --- |
| Detection | Where are the birds in this one frame? | Boxes, no IDs | YOLO11n / YOLO11s |
| Single-object tracking (SOT) | Where is *this* bird now? | One box per frame for one chosen bird | OpenCV CSRT, or detector + gating |
| Multi-object tracking (MOT) | Which box is which bird, for all of them? | Boxes with an ID that should stay fixed | ByteTrack, BoT-SORT (Ultralytics) |

**How a tracker keeps an ID (tracking by detection).** Each frame, the detector gives boxes. A Kalman filter predicts where each known bird should be. Boxes are matched to predictions by overlap (IoU). A matched track keeps its ID; an unmatched box starts a new ID. An unmatched track waits `track_buffer` frames, then is deleted. If the bird reappears after that, it gets a new ID.

```mermaid
stateDiagram-v2
    [*] --> New: unmatched box, confidence ≥ new_track_thresh
    New --> Tracked: matched again next frame
    Tracked --> Tracked: matched (same ID)
    Tracked --> Lost: no matching box
    Lost --> Tracked: matched within track_buffer frames (ID kept)
    Lost --> Removed: track_buffer frames pass
    Removed --> [*]: bird returns later = NEW ID (ID switch)
```

**How to read it:** follow one bird's ID through its life. As long as a box keeps matching it, the ID stays in *Tracked*. One missed detection sends it to *Lost*, and it has `track_buffer` frames to be found again. If that clock runs out, the ID is deleted, and when the same bird is detected again it gets a brand-new ID. That last arrow is where most of our 2,236 IDs come from.

**What "unique ID" can mean here:**

- **Within a continuous track (realistic now).** A bird keeps its ID while it stays visible and detected. This is what Phases A and B target.
- **Across short breaks (realistic with work).** A bird keeps its ID through a missed detection, an occlusion or a light flash. Phase B tuning and Phase C stitching target this.
- **Across hours or days (not realistic from overhead RGB alone).** Broilers of one flock look almost identical from above. Long-term identity would need physical marks or a close-up camera (Phase C).

**Metrics** (computed with [TrackEval](https://github.com/JonathonLuiten/TrackEval), the MOT Challenge reference code):

| Metric | What it measures | Better |
| --- | --- | --- |
| IDF1 | Share of boxes given the right identity over the whole clip | Higher (0 to 1) |
| HOTA | Detection and association quality combined | Higher (0 to 1) |
| ID switches (IDSW) | Times a true bird changes its tracker ID | Lower |
| MOTA | Misses, false boxes and switches combined | Higher |
| Median track lifetime | How long an ID lives (needs no labels) | Longer |
| Success rate (SOT) | Share of frames where the tracked box overlaps the true bird (IoU > 0.5) | Higher |

IDF1 and IDSW need hand-labelled identities (Step 0). Track lifetime needs no labels but can mislead: a tracker that never deletes IDs looks good on it while swapping birds.

---

## 🏷️ 3. Step 0: environment, clips and ground truth

Step 0 produces three 60 s test clips and hand-labelled identities for a small region of each; without them, no tracking result can be scored.

1. **Environment.** Run on a cloud GPU: the setup cell of [test_colab.ipynb](../notebooks/test_colab.ipynb) (Colab) or the same code on Kaggle. Runs over 30 minutes go on Kaggle, or on Colab with the PC kept awake, because a dropped connection kills a Colab-in-VS-Code session.
2. **Get the whole video.** The 3-minute excerpt used so far is too short. Download all of `0002.mp4` (1.06 GB), then strip the header and remux it into a normal MP4:

   ```bash
   wget -O 0002.mp4 "https://zenodo.org/api/records/16686320/files/0002.mp4/content"
   tail -c +41 0002.mp4 > 0002.ps
   ffmpeg -i 0002.ps -c copy 0002_full.mp4   # same frames, standard container
   ```

3. **Cut three 60 s clips** that cover the hard cases already seen in the video test. Re-encode to H.264 at 10 fps so labelling tools open them:

   ```bash
   ffmpeg -ss 20  -t 60 -i 0002_full.mp4 -vf fps=10 -c:v libx264 -crf 20 clip_rest.mp4    # flock resting
   ffmpeg -ss 90  -t 60 -i 0002_full.mp4 -vf fps=10 -c:v libx264 -crf 20 clip_light.mp4   # light changes at ~104 s and ~111 s
   ffmpeg -ss 120 -t 60 -i 0002_full.mp4 -vf fps=10 -c:v libx264 -crf 20 clip_active.mp4  # flock active after the light change
   ```

4. **Choose a labelling region.** Labelling all 245 birds for 600 frames is far too much work. In each clip, label only the birds inside one fixed square of about 480 × 480 px, roughly 30 to 40 birds. Pick a square with a feeder or drinker edge, where birds crowd and swap places. Write the square down (`x0, y0, x1, y1`): every experiment is scored inside it.
5. **Label identities in [CVAT](https://www.cvat.ai/).** Create a task per clip and draw each bird as a *track* (not separate boxes). Set keyframes every 5 to 10 frames and let CVAT interpolate between them. Speed-up: import our tracker's output as pre-annotations, then only fix the ID swaps.
6. **Label one target bird for Phase A.** In the full first 180 s, track a single bird near a crowded zone, with keyframes at about 1 per second.
7. **Export and arrange for TrackEval.** Export each task as *MOT 1.1*. Each sequence needs a `gt/gt.txt` and a `seqinfo.ini` (frame rate, size, length):

   ```text
   data/gt/mot_challenge/PIO-train/clip_rest/gt/gt.txt
   data/gt/mot_challenge/PIO-train/clip_rest/seqinfo.ini
   data/gt/mot_challenge/seqmaps/PIO-train.txt        # lists: name, clip_rest, clip_light, clip_active
   ```

The labelling effort is the main unknown. Time the first clip before committing to all three.

---

## 🎯 4. Phase A: follow one chicken

Phase A asks one question: can we keep a box on one chosen bird for 180 s, through crowding and the light flashes? Proposed gate: success rate ≥ 0.9 against the Step 0 labels, with at most 2 hand-overs.

### 🐔 A1. Pick the bird

Colab has no mouse-click window, so draw numbered boxes on the first frame and pick a number:

```python
import cv2
from ultralytics import YOLO

m = YOLO(WEIGHTS)                                   # set by the setup cell
cap = cv2.VideoCapture("0002_full.mp4"); ok, f0 = cap.read()
r = m.predict(f0, imgsz=640, conf=0.25, max_det=1500, verbose=False)[0]
boxes = r.boxes.xyxy.cpu().numpy().astype(int)
vis = f0.copy()
for i, (x1, y1, x2, y2) in enumerate(boxes):
    cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 255, 0), 1)
    cv2.putText(vis, str(i), (x1, y1 - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
cv2.imwrite("pick.jpg", vis)                        # open it, choose a number
TARGET = boxes[17]                                  # the chosen bird (x1, y1, x2, y2)
```

### ⚖️ A2. Three methods to compare

| Method | Idea | Expected strength | Expected weakness |
| --- | --- | --- | --- |
| A-1 CSRT (appearance only) | Classic OpenCV single-object tracker, initialised on `TARGET` | No detector needed, fast | Birds look alike: likely drifts to a neighbour |
| A-2 Detect and follow | Detect all birds each frame, keep the detection nearest the target's predicted position | Uses our good detector; simple | Two birds touching can swap |
| A-3 Follow one MOT ID | Run ByteTrack on all birds, follow the ID covering the target; when it dies, hand over to the new ID nearest the last position | Same code as Phase B | Inherits every MOT ID switch |

A-1, CSRT (needs `opencv-contrib-python`, usually already on Colab):

```python
x1, y1, x2, y2 = TARGET
trk = cv2.TrackerCSRT_create()
trk.init(f0, (int(x1), int(y1), int(x2 - x1), int(y2 - y1)))
traj = []
while True:
    ok, f = cap.read()
    if not ok: break
    found, (x, y, w, h) = trk.update(f)
    traj.append((found, x, y, w, h))
```

A-2, detect and follow, with a gate so the box never jumps to a far bird:

```python
import numpy as np
c = np.array([(TARGET[0] + TARGET[2]) / 2, (TARGET[1] + TARGET[3]) / 2])
v = np.zeros(2); size = np.hypot(TARGET[2] - TARGET[0], TARGET[3] - TARGET[1])
lost, traj = 0, []
for r in m.predict("0002_full.mp4", stream=True, imgsz=640, conf=0.1, max_det=1500, vid_stride=3, verbose=False):
    pred = c + v                                            # constant-velocity guess
    b = r.boxes.xyxy.cpu().numpy()
    centres = np.c_[(b[:, 0] + b[:, 2]) / 2, (b[:, 1] + b[:, 3]) / 2]
    d = np.linalg.norm(centres - pred, axis=1) if len(b) else np.array([np.inf])
    j = int(d.argmin())
    if d[j] < 0.5 * size:                                   # gate: half a bird
        v = 0.7 * v + 0.3 * (centres[j] - c); c = centres[j]; lost = 0
        traj.append((*b[j], True))
    else:
        lost += 1; traj.append((*pred, *pred, False))       # coast on the prediction
```

`vid_stride=3` reads every third frame (10 fps from 30 fps). Run each method at 5, 10 and 30 fps.

A-3 is the Phase B tracking run (section 5) plus a hand-over rule. Count how many hand-overs the bird needs in 180 s.

Optional A-4: [SAM 2](https://github.com/facebookresearch/sam2) video propagation. Give it the target box on frame 0 and it follows the bird's mask through the clip. It is likely the most accurate and the slowest. It is also a fast way to produce the Phase A ground truth: check its output by eye and correct it.

### 📏 A3. Measure and record

For each method and frame rate, against the Step 0 target labels:

- success rate (IoU > 0.5 at the labelled frames);
- number of losses, and the longest continuous follow;
- ms per frame on the T4.

The trajectory of the winning method gives the first per-bird features the anomaly work needs: distance walked, time at the feeder and drinker zones, and immobile periods. Plot them for the chosen bird.

---

## 🐥🐥🐥 5. Phase B: track every chicken with a unique ID

Phase B changes one thing at a time on top of the best result so far, and scores each run on the Step 0 labels. Proposed gate: average IDF1 ≥ 0.7 over the three clips and median track lifetime ≥ 60 s, at ≥ 5 fps on a T4.

### 🧾 B1. Tracker configuration files

Save next to the notebook. Check the defaults of your installed version in `ultralytics/cfg/trackers/`: they change between releases.

`bytetrack_pio.yaml`:

```yaml
tracker_type: bytetrack
track_high_thresh: 0.25   # first matching pass
track_low_thresh: 0.1     # second pass recovers low-confidence birds
new_track_thresh: 0.25    # minimum confidence to start a new ID
track_buffer: 150         # frames a lost ID is kept (150 = 15 s at 10 fps)
match_thresh: 0.8         # IoU cost threshold for a match
fuse_score: True
```

`botsort_pio.yaml`:

```yaml
tracker_type: botsort
track_high_thresh: 0.25
track_low_thresh: 0.1
new_track_thresh: 0.25
track_buffer: 150
match_thresh: 0.8
fuse_score: True
gmc_method: none          # fixed camera: no camera-motion compensation needed
proximity_thresh: 0.5
appearance_thresh: 0.8
with_reid: False          # B8: True (needs a recent Ultralytics release)
model: auto
```

### 💾 B2. One run = one MOT file

```python
from ultralytics import YOLO

REGION = (x0, y0, x1, y1)   # the Step 0 labelling square

def run(weights, video, tracker, out_txt, imgsz=640, conf=0.1, stride=1):
    """Track every bird; write MOT-format rows for boxes centred inside REGION."""
    m = YOLO(weights)
    with open(out_txt, "w") as f:
        for i, r in enumerate(m.track(video, stream=True, persist=True, tracker=tracker, imgsz=imgsz,
                                      conf=conf, max_det=1500, vid_stride=stride, device=0, verbose=False), 1):
            if r.boxes.id is None:
                continue
            for (a, b, c, d), tid, s in zip(r.boxes.xyxy.tolist(), r.boxes.id.int().tolist(), r.boxes.conf.tolist()):
                cx, cy = (a + c) / 2, (b + d) / 2
                if REGION[0] <= cx <= REGION[2] and REGION[1] <= cy <= REGION[3]:
                    frame = (i - 1) * stride + 1                     # frame number in the clip, as in gt.txt
                    f.write(f"{frame},{tid},{a:.1f},{b:.1f},{c - a:.1f},{d - b:.1f},{s:.3f},-1,-1,-1\n")

run(WEIGHTS, "clip_rest.mp4", "bytetrack_pio.yaml",
    "data/trackers/mot_challenge/PIO-train/B2_conf01/data/clip_rest.txt")
```

The tracker sees the whole frame; only scoring is limited to the square. Birds crossing the square's edge start and end tracks there, which affects all runs equally.

### 🧮 B3. Score with TrackEval

```bash
git clone https://github.com/JonathonLuiten/TrackEval
python TrackEval/scripts/run_mot_challenge.py \
  --GT_FOLDER data/gt/mot_challenge --TRACKERS_FOLDER data/trackers/mot_challenge \
  --BENCHMARK PIO --SPLIT_TO_EVAL train --TRACKERS_TO_EVAL B1_baseline B2_conf01 \
  --METRICS HOTA CLEAR Identity --DO_PREPROC False --USE_PARALLEL False
```

Older TrackEval code uses `np.float` and `np.int`, removed in NumPy 1.24. If it crashes on them, replace them with `float` and `int`.

### 🧪 B4. Experiment grid

| Run | Change vs. the best run so far | Why it should help |
| --- | --- | --- |
| B1 baseline | YOLO11n 2 epochs, 5 fps, conf 0.25, ByteTrack defaults | Reproduces the video test; the reference |
| B2 | conf 0.25 → 0.1 | Feeds ByteTrack the low-confidence boxes its second pass needs |
| B3 | track_buffer 30 → 150 (scale with fps) | Keeps lost IDs through occlusions and flashes |
| B4 | 5 fps (`stride=2`) → 10 fps (`stride=1`) | Smaller moves between frames make IoU matching easier |
| B5 | Detector: YOLO11n 30 epochs, then YOLO11s 30 epochs ([experiments_colab.ipynb](../notebooks/experiments_colab.ipynb)) | Fewer missed birds = fewer broken tracks |
| B6 | imgsz 640 → 960 → 1280 | Small chicks in week 1 are easier to detect |
| B7 | ByteTrack → BoT-SORT without Re-ID | Different association; check it is not worse |
| B8 | BoT-SORT with Re-ID | Tests whether appearance helps at all on look-alike birds |
| B9 | Light gate: skip the tracker update on frames whose mean brightness jumps | Stops a flash from ageing out every track at once |

For runs with `stride` > 1, score against a copy of `gt.txt` that keeps only the frames the tracker saw (frame numbers 1, 1 + stride, …). Otherwise every skipped frame counts as missed birds. To test 15 or 30 fps, cut the clips at 30 fps in Step 0 instead of 10; with CVAT interpolation the labelling cost is similar.

A light gate for B9 can be as small as this, inside the frame loop:

```python
g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).mean()
if prev_g is not None and abs(g - prev_g) > 15:   # threshold to tune on clip_light
    prev_g = g; continue                           # don't update tracks on this frame
prev_g = g
```

---

## ⏳ 6. Phase C: identity over tens of minutes

Phase C tests whether a bird's ID can survive for 10 minutes or more, which per-bird anomaly rules need ("immobile while its zone is active, for 10 to 30 min"). Proposed gate: after stitching, ≥ 50 % of birds keep one ID for ≥ 10 min on the full video.

1. **C1. Offline tracklet stitching.** After a run, link a track that ends to a track that starts soon after, close by. Score IDF1 before and after on the Step 0 labels.

   ```python
   import numpy as np
   from scipy.optimize import linear_sum_assignment
   # ends[i] = (t_end, x, y, size), starts[j] = (t_start, x, y, size), one per track
   cost = np.full((len(ends), len(starts)), 1e6)
   for i, (te, xe, ye, se) in enumerate(ends):
       for j, (ts, xs, ys, ss) in enumerate(starts):
           gap, dist = ts - te, np.hypot(xs - xe, ys - ye)
           if 0 < gap <= 10 and dist <= 1.5 * se:     # within 10 s and 1.5 bird lengths
               cost[i, j] = dist + 5 * gap
   rows, cols = linear_sum_assignment(cost)
   links = [(i, j) for i, j in zip(rows, cols) if cost[i, j] < 1e6]   # merge these ID pairs
   ```

2. **C2. Long run.** Track the whole of 0002.mp4 with the best Phase B setting plus stitching. Report the distribution of track lifetimes and the share of birds holding one ID for 10 min or more.
3. **C3. Can appearance tell birds apart?** From the Step 0 labels, crop pairs of the same bird and pairs of different birds. Compare their embeddings (Re-ID features or a standard ImageNet backbone) and compute ROC-AUC. An AUC near 0.5 means appearance cannot separate broilers, and Re-ID will not fix long-term identity.
4. **C4. Physical marks (Zaghouan, needs the farmer's consent).** Mark about 10 birds on the back with non-toxic livestock marker in different colours. This gives hours of ground truth and a direct test of long-term identity.

---

## 📊 7. Evaluation protocol, results and decisions

Every experiment is scored the same way, so results stay comparable:

- the same three clips, the same labelling square and the same labels;
- one change at a time, on top of the best run so far;
- metrics per clip and averaged; speed measured on the same GPU type (T4);
- outputs saved under `runs/tracking/<run>/` with the tracker YAML used.

### 📈 Results (to fill in)

| Run | Detector | fps | Tracker | Key setting | IDF1 | HOTA | IDSW | MOTA | Median track life (s) | ms / frame | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1 | YOLO11n 2 ep | 5 | ByteTrack | conf 0.25, buffer 30 | | | | | | | |
| B2 | | | | | | | | | | | |
| B3 | | | | | | | | | | | |
| B4 | | | | | | | | | | | |
| B5 | | | | | | | | | | | |
| B6 | | | | | | | | | | | |
| B7 | | | | | | | | | | | |
| B8 | | | | | | | | | | | |
| B9 | | | | | | | | | | | |

### ⚖️ Decisions

| Gate | Pass (proposed) | If it fails |
| --- | --- | --- |
| Step 0 | 3 clips labelled; labelling time recorded | Label one clip and a smaller square |
| Phase A | Success rate ≥ 0.9 over 180 s, ≤ 2 hand-overs | Use A-2 at higher fps; per-bird features stay experimental |
| Phase B | IDF1 ≥ 0.7, median track life ≥ 60 s, ≥ 5 fps on T4 | Keep IDs short-term; use them only for zone counts and flows |
| Phase C | ≥ 50 % of birds keep one ID ≥ 10 min | Anomaly rules stay zone-level (current design) |

### ⚠️ Risks

| Risk | Effect | Mitigation |
| --- | --- | --- |
| Labelling takes far longer than expected | Step 0 delays everything | Pre-annotate with the tracker; shrink the square; time clip 1 first |
| Crowding at feeders and drinkers | Most ID switches happen there | Put the labelling square there on purpose, so results are honest |
| Light changes and auto-exposure | Mass track loss | B9 light gate; log lighting events separately |
| Colab sessions drop or hit limits | Lost runs | Long runs on Kaggle; save every run to Drive as it finishes |
| PIO is not Zaghouan (camera height, breed, dust) | Results may not transfer | Re-label about 200 local frames and re-run B1 and the best run |
