# 🐔👁️ Chick-Eye vision code: how it works

*A guided tour of every script in `cv-feasibility/`: what it does, how it does it, and why it exists.*

---

## 🗺️ 0. The big picture in 30 seconds

We take **PIO**, a public dataset of overhead broiler-house images and CCTV video. We **fine-tune YOLO11n** so it learns what a broiler looks like from above. Then we run it on **real CCTV video** with a **tracker** and some simple maths to get flock-level signals: how many birds, how active each zone is, and which birds have barely moved.

```mermaid
flowchart LR
    subgraph DATA["📦 PIO dataset (Zenodo, CC-BY-4.0)"]
        IMG["🖼️ 1,487 labelled images<br/>327k bird boxes"]
        T25["🖼️ Test 2025<br/>unseen flock"]
        VID["🎥 0002.mp4<br/>raw CCTV, 1080p 30 fps"]
    end

    IMG --> DUP["🔍 dupcheck.py<br/>find leaked val images"]
    IMG --> TRAIN["🏋️ train_pio.py<br/>fine-tune YOLO11n"]
    TRAIN --> W["🧠 yolo11n_pio_epoch2.pt"]
    DUP -->|"val_clean.txt"| EVAL
    W --> EVAL["📏 evaluate.py<br/>mAP · counting · speed"]
    T25 --> EVAL
    W --> VT["🎬 video_test.py<br/>detect + track + flags"]
    VID --> VT
    SPD["⏱️ activity_speed.py<br/>optical-flow timing"] -.->|"proves flow is cheap"| VT

    EVAL --> R1["📄 eval_results.json"]
    VT --> R2["🎞️ demo_tracking.mp4<br/>📈 timeseries.csv/png<br/>📄 summary.json"]
```

| # | Script | Role in one line | Main output |
|---|---|---|---|
| 1 | [configs/pio.yaml](../configs/pio.yaml) | Tells YOLO where the data is and that there is one class | (used by 2 and 3) |
| 2 | [scripts/dupcheck.py](../scripts/dupcheck.py) | Checks the val set is not just copies of train images | `val_clean.txt` |
| 3 | [scripts/train_pio.py](../scripts/train_pio.py) | Teaches YOLO11n to see broilers, without overheating the laptop | `yolo11n_pio_epoch2.pt` |
| 4 | [scripts/evaluate.py](../scripts/evaluate.py) | Measures accuracy, counting error, the baseline and speed | `eval_results.json` |
| 5 | [scripts/activity_speed.py](../scripts/activity_speed.py) | Times the optical-flow "activity" index on CPU | console numbers |
| 6 | [scripts/video_test.py](../scripts/video_test.py) | The real-time pipeline on CCTV video | demo video, time series, summary |

### 🤝 Who wrote what

```mermaid
flowchart TB
    subgraph OURS["🧑‍💻 Written by our team"]
        direction LR
        o1["Training setup + 🌡️ GPU guard"]
        o2["Evaluation protocol<br/>leakage check, counting, zero-shot"]
        o3["Video pipeline<br/>sampling, zones, immobility rule, drawing"]
    end
    subgraph LIB["📚 Libraries we call"]
        direction LR
        l1["Ultralytics<br/>YOLO11n network + training loop"]
        l2["ByteTrack<br/>multi-object tracker"]
        l3["OpenCV<br/>video I/O, optical flow, drawing"]
    end
    subgraph PIO["📦 PIO dataset (Boniche et al. 2026)"]
        direction LR
        p1["Images + box labels"]
        p2["Raw CCTV video"]
    end
    OURS --> LIB
    OURS --> PIO
```

> 💡 **There is no segmentation anywhere.** Every result here comes from **detection**: one rectangle (bounding box) per bird. Segmentation would mean a pixel mask per bird, and we don't do that.

---

## 🧠 1. Background: what YOLO11n is

**YOLO** ("You Only Look Once") is a family of real-time object detectors. It looks at the whole image **once** and outputs every box at the same time. **YOLO11n** is the *nano* version from Ultralytics: **2.6 M parameters, 6.3 GFLOPs**, small enough for a laptop or a Raspberry Pi 5.

```mermaid
flowchart LR
    IN["🖼️ Frame<br/>resized to 640 px"] --> BB

    subgraph BB["🦴 Backbone: extracts features"]
        direction TB
        b1["Conv layers + C3k2 blocks"] --> b2["SPPF<br/>multi-scale pooling"] --> b3["C2PSA<br/>attention block"]
    end

    BB --> NK

    subgraph NK["🔀 Neck: mixes scales (FPN + PAN)"]
        direction TB
        n1["Large-scale features<br/>(1/8 size): small birds"]
        n2["Medium (1/16)"]
        n3["Small-scale (1/32): big objects"]
    end

    NK --> HD["🎯 Detection head<br/>anchor-free, per cell:<br/>box (x,y,w,h) + score for 'broiler'"]
    HD --> NMS["✂️ NMS<br/>remove duplicate boxes"]
    NMS --> OUT["📦 Up to 1,500 boxes<br/>+ confidence"]
```

| Concept | Plain-language meaning |
|---|---|
| **Pretrained on COCO** | The starting weights already recognise 80 everyday classes (people, cars, "bird"…). They have learnt edges, textures and shapes. |
| **Fine-tuning** | We keep that knowledge and retrain on PIO with **one class, `broiler`**. The head is rebuilt for `nc: 1`. |
| **Confidence `conf`** | How sure the model is that a box holds a bird (0–1). We keep boxes ≥ 0.25. |
| **NMS** | Non-Maximum Suppression: when several boxes overlap the same bird, keep the best one. |
| **`max_det=1500`** | The default limit is 300 boxes, and PIO frames have up to 1,151 birds, so we raise it everywhere. |

> ⚠️ **Why we had to fine-tune:** off the shelf, COCO YOLO11n's "bird" class finds **0.1 %** of the broilers. Seen from 2 m overhead, a packed flock looks nothing like the birds in COCO photos.

---

## ⚙️ 2. `configs/pio.yaml`: the dataset card

```yaml
path: D:/datasets/pio/data   # folder holding images/ and labels/
train: images/train          # 1,036 images
val:   images/val            # 452 images
nc: 1                        # number of classes
names: ['broiler']
```

**Role:** Ultralytics reads this file to find the images. For each `images/x/foo.jpg` it automatically looks for `labels/x/foo.txt`. Each line of a label file is one bird in YOLO format:

```
class  x_center  y_center  width  height     ← all normalised to 0–1
0      0.4123    0.2210    0.0310  0.0402
```

> 🔧 Change `path` to wherever you unpacked PIO's `data.rar`.

---

## 🔍 3. `dupcheck.py`: is the test fair?

### 🎯 Role
PIO's images are **frames from the same cameras**, so a val frame can be almost identical to a train frame taken seconds apart. If that happens, a high val score would only show the model *remembering* frames. This script finds those near-duplicates and writes a **clean** val list.

### 🛠️ How it works: the *difference hash* (dHash)

```mermaid
flowchart LR
    A["🖼️ 1080p image"] --> B["⚫ Grayscale"]
    B --> C["🔲 Shrink to 17 × 16 px"]
    C --> D["↔️ Compare each pixel<br/>with its right neighbour"]
    D --> E["🔢 256 bits<br/>1 = brighter than next"]
    E --> F["📐 Hamming distance<br/>= number of bits that differ"]
```

```python
def dhash(p, s=16):
    g = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
    g = cv2.resize(g, (s + 1, s), interpolation=cv2.INTER_AREA)
    return (g[:, 1:] > g[:, :-1]).flatten()          # 16 × 16 = 256 booleans
```

Then a single vectorised line compares **every val image with every train image** (452 × 1,036 pairs) and keeps the closest match for each val image:

```python
dist = (V[:, None, :] != H[None, :, :]).sum(-1).min(1)
```

| Hamming distance | Meaning |
|---|---|
| 0–10 / 256 | Practically the same picture |
| ≤ 30 | Very similar scene and layout |
| > 30 | Different enough → goes into `val_clean.txt` |

### 📊 Result

```mermaid
pie showData title PIO val images (452) by closest train image
    "Near-identical (Hamming ≤ 10)" : 68
    "Similar (11–30)" : 55
    "Clean (> 30)" : 329
```

🟢 **Takeaway:** on the 329 clean images the score is **mAP50 0.888**, as good as on the full set (0.882), so the detector really learnt. 🔴 **Lesson for our own Zaghouan data:** split train/val **by day or by flock**, never by random frames.

---

## 🏋️ 4. `train_pio.py`: teaching YOLO to see broilers

### 🎯 Role
Turn the general COCO model into a **broiler detector**, on a laptop GPU (RTX 3050, 6 GB) that was also busy with other apps.

### 🛠️ How it works

```mermaid
sequenceDiagram
    autonumber
    participant S as 🐍 train_pio.py
    participant Y as 🧠 Ultralytics YOLO
    participant G as 🌡️ nvidia-smi

    S->>Y: YOLO("yolo11n.pt") (COCO weights)
    S->>Y: add_callback("on_train_batch_end", guard)
    S->>Y: add_callback("on_fit_epoch_end", epoch_log)
    S->>Y: model.train(data=pio.yaml, epochs, imgsz=640, batch=4, amp=True…)
    loop every training batch
        Y->>S: guard(trainer)
        alt every 15th batch
            S->>G: read GPU temperature
            G-->>S: e.g. 52 °C
            opt temp ≥ 83 °C
                S->>S: ⏸️ sleep until ≤ 72 °C
            end
        end
    end
    loop end of each epoch
        Y->>S: epoch_log → print mAP50, mAP50-95, max temp
    end
    Y-->>S: best.pt / last.pt saved
```

**🔌 Callbacks** are hooks: Ultralytics calls our functions at fixed moments of its training loop. That's how we added safety **without modifying the library**.

### 🌡️ The temperature guard as a state machine

```mermaid
stateDiagram-v2
    [*] --> Training
    Training --> Check: every 15 batches
    Check --> Training: temp < 83 °C
    Check --> Paused: temp ≥ 83 °C
    Paused --> Paused: poll every 5 s, still > 72 °C
    Paused --> Training: temp ≤ 72 °C ✅
```

The gap between 83 °C and 72 °C (**hysteresis**) stops the guard from flipping between pause and resume every few seconds.

### 🎛️ Key settings and why

| Setting | Value | Why |
|---|---|---|
| `imgsz` | 640 | Standard YOLO size: fast, and still enough resolution for chicks from week 1 |
| `batch` | 4 | Fits in 6 GB of VRAM with up to 1,151 boxes per image |
| `workers` | 0 | Load data in the main process to save RAM, which was the real bottleneck |
| `amp` | True | Mixed precision (FP16): ~2× less memory, faster |
| `max_det` | 1500 | Crowded frames exceed the default 300 |
| `plots` | False | Skip plot generation to save time and memory |

### 📈 Training progress (2 epochs ≈ 3 minutes)

```mermaid
xychart-beta
    title "Validation quality per epoch"
    x-axis ["Epoch 1", "Epoch 2"]
    y-axis "Score" 0 --> 1
    bar [0.839, 0.882]
    line [0.487, 0.528]
```
<sub>Bars = mAP50 · line = mAP50-95 (stricter box-overlap requirement)</sub>

| Epoch | Box loss ↓ | Class loss ↓ | Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|---|---|---|
| 1 | 1.98 | 2.07 | 0.849 | 0.756 | 0.839 | 0.487 |
| 2 | 1.60 | 0.94 | **0.879** | **0.805** | **0.882** | **0.528** |

> 💥 A 3rd epoch crashed: Windows ran out of committed memory (`cv::OutOfMemoryError`) because other apps were using most of the 16 GB. The GPU never went above 54 °C, so the guard never had to pause.

---

## 📏 5. `evaluate.py`: how good and how fast?

### 🎯 Role
Produce the numbers behind the poster: **accuracy, counting error, the baseline and speed**, all saved in [results/eval_results.json](../results/eval_results.json).

### 🛠️ Five tests in one script

```mermaid
flowchart TB
    W["🧠 our weights"] --> T1 & T2 & T4 & T5
    COCO["🧠 plain COCO yolo11n.pt"] --> T3

    T1["1️⃣ m.val() on val<br/>(+ clean val if given)"] --> M1["mAP50 · mAP50-95<br/>precision · recall"]
    T2["2️⃣ predict on each val image<br/>vs. number of label lines"] --> M2["counting MAE<br/>per house type C / P"]
    T3["3️⃣ COCO class 14 'bird'<br/>on 60 val images"] --> M3["zero-shot %<br/>of birds found"]
    T4["4️⃣ time 40 predicts<br/>GPU 640 · GPU 1280 · CPU 640"] --> M4["median ms per frame"]
    T5["5️⃣ predict on 4 Test-2025 images<br/>save drawn boxes"] --> M5["🖼️ predictions_test2025/"]
```

### 📚 The metrics in plain language

| Metric | Question it answers | Our value |
|---|---|---|
| **Precision** | Of the boxes we drew, how many are real birds? | **0.879** |
| **Recall** | Of the real birds, how many did we find? | **0.805**: about 1 in 5 missed per frame |
| **mAP50** | Overall quality when a box counts as correct if it overlaps the true box by ≥ 50 % (IoU) | **0.882** |
| **mAP50-95** | Same, averaged over stricter overlaps from 50 % to 95 % | **0.528** |
| **Count MAE** | Average of \|predicted count − true count\| per image | **21.6 birds** out of 163 → **19 %** |

**🧮 How the counting test works:** the true count is simply the number of lines in the image's label file. The first letter of the file name gives the house type (`C` = commercial, `P` = prototype), so errors are grouped by environment:

```mermaid
xychart-beta
    title "Counting error per image (birds)"
    x-axis ["Commercial (C)", "Prototype (P)", "All"]
    y-axis "Mean absolute error" 0 --> 30
    bar [26.5, 14.5, 21.6]
```

### ⏱️ Speed (full `predict` call on one 1080p image: decode + resize + network + NMS)

```mermaid
xychart-beta
    title "End-to-end time per 1080p image (ms, lower is better)"
    x-axis ["GPU 640 px", "GPU 1280 px", "CPU 640 px"]
    y-axis "ms" 0 --> 100
    bar [87.3, 80.6, 65.1]
```

> 🤔 *The CPU is faster than the GPU?* With a nano model, the network itself takes only ~20 ms. Most of the time goes to JPEG decoding and processing up to 1,500 boxes, which run on the CPU either way, plus copying data to the GPU. The conclusion: **≈ 11–15 fps without a GPU**, while behaviour monitoring needs only 1–5 fps. 🎉

### 🆕 Generalisation
On 4 frames of the **2025 flock** (never seen in training) the model finds **292–346 birds** per frame, and visually almost every bird is boxed.

---

## ⏱️ 6. `activity_speed.py`: is "activity" cheap to measure?

### 🎯 Role
Before putting optical flow in the video pipeline, check it runs fast **on a CPU**.

### 🛠️ How it works

**Optical flow** (Farnebäck method) estimates, for **every pixel**, how far it moved between two frames. If birds walk, peck or flap, the pixels move.

```mermaid
flowchart LR
    F1["🖼️ frame t"] --> G["⚫ grayscale<br/>+ shrink to 480 px"]
    F2["🖼️ frame t+1"] --> G
    G --> OF["🌊 Farnebäck optical flow<br/>(dx, dy) per pixel"]
    OF --> MAG["📏 magnitude = √(dx² + dy²)"]
    MAG --> Z["🟦🟩🟨 split into 3 vertical zones<br/>mean per zone"]
    Z --> A["📊 activity index per zone"]
```

```text
 ┌──────────────┬──────────────┬──────────────┐
 │   Zone 1 🟦   │   Zone 2 🟩   │   Zone 3 🟨   │
 │  e.g. feeder │   middle     │  e.g. drinker│
 │  act = 0.21  │  act = 0.19  │  act = 0.24  │
 └──────────────┴──────────────┴──────────────┘
```

It also times a much simpler alternative, **frame differencing** (mean absolute pixel difference).

| Method | Time per frame pair (CPU) | Throughput |
|---|---|---|
| Optical flow at 480 px | 25 ms | ≈ 40 fps ✅ |
| Optical flow at 960 px | 102 ms | ≈ 10 fps |
| Frame difference at 480 px | 0.3 ms | ≫ 1,000 fps ⚡ |

🟢 **Takeaway:** zone activity needs **no GPU** and no detector at all, so it can run even when detection is off.

---

## 🎬 7. `video_test.py`: the real-time pipeline (it made the demo video)

### 🎯 Role
Prove that the full chain, **CCTV stream → birds → tracks → flock indices**, runs **faster than real time** on real farm footage. The same code accepts an `rtsp://` camera URL in place of a file.

```bash
python scripts/video_test.py model/yolo11n_pio_epoch2.pt 0002.ps runs/video 180 5
#                            weights                    source   out_dir   secs fps
```

### 🏗️ Architecture of one loop iteration

```mermaid
flowchart TB
    START(["🎥 cap.read() next frame"]) --> Q{"frame_idx % step == 0?<br/>(keep 1 frame in 6)"}
    Q -- no --> SKIP["skip ⏭️"] --> START
    Q -- yes --> DET["🧠 model.track(frame, persist=True,<br/>tracker='bytetrack.yaml')"]
    DET --> BOX["📦 boxes + 🆔 track IDs"]
    START2["⚫ gray 480×270 frame"] --> FLOW
    Q -- yes --> START2
    PREV["previous small frame"] --> FLOW["🌊 Farnebäck flow<br/>→ activity per zone"]

    BOX --> HIST["📜 update each ID's history<br/>(t, cx, cy, box size), last 30 s"]
    HIST --> IMM{"🛑 immobile?<br/>moved < 25 % of its size in 30 s"}
    BOX --> ZC["🔢 count birds per zone"]

    IMM --> ROW["📝 one CSV row:<br/>t, detections, tracked, immobile,<br/>count_z1..3, activity_z1..3"]
    ZC --> ROW
    FLOW --> ROW

    ROW --> CLIP{"60 s ≤ t ≤ 90 s?"}
    CLIP -- yes --> DRAW["🎨 draw boxes<br/>🔵 normal · 🔴 immobile<br/>🟡 text overlay → demo_tracking.mp4"]
    CLIP -- no --> START
    DRAW --> START
```

### 🔢 Step by step

#### ① Sampling the stream 🎞️
The camera records **30 fps**, but chicken behaviour changes over seconds, not milliseconds. So we keep 1 frame out of `step = round(30 / 5) = 6`:

```text
frames:  0 1 2 3 4 5 6 7 8 9 10 11 12 …
kept:    ✅ · · · · · ✅ · · · ·  ·  ✅   → 5 fps
```

#### ② Detection + tracking 🧠🆔
`model.track(...)` does two jobs:
1. **YOLO** detects the boxes in this frame.
2. **ByteTrack** links them to the boxes of the previous frame, so the same bird keeps the same **ID**. `persist=True` keeps the tracker's memory between calls.

```mermaid
flowchart LR
    subgraph prev["Frame t-1"]
        A1["🐔 ID 7"]
        A2["🐔 ID 12"]
    end
    subgraph pred["🔮 Kalman filter<br/>predicts where each ID moves"]
        P1["ID 7 → here?"]
        P2["ID 12 → here?"]
    end
    subgraph now["Frame t (new boxes)"]
        B1["📦 box a (conf 0.9)"]
        B2["📦 box b (conf 0.3)"]
        B3["📦 box c (conf 0.8)"]
    end
    A1 --> P1 -->|"best overlap (IoU)"| B1
    A2 --> P2 -->|"2nd pass: low-conf boxes"| B2
    B3 -->|"no match → new ID 31 ✨"| NEW["🆕"]
```

ByteTrack's trick is to match **high-confidence boxes first**, then use **low-confidence boxes** to rescue tracks it would otherwise lose (a half-hidden bird, for example). Unmatched tracks stay "lost" for a short buffer before they are deleted.

#### ③ Zone activity 🌊
The optical flow from §6, now computed between **consecutive sampled frames** (0.2 s apart) and averaged in 3 vertical zones.

#### ④ The immobility rule 🛑 (our own logic)
For each track ID we keep a rolling **30-second history** of `(time, centre x, centre y, box diagonal)` in a `deque`, and drop entries older than 30 s.

A bird is flagged **immobile** when all three conditions hold:

| # | Condition | Why |
|---|---|---|
| 1 | The ID has existed for ≥ 30 s | Don't judge a brand-new track |
| 2 | Its history covers ≥ 27 s (90 % of 30) | Enough evidence, few gaps |
| 3 | max distance from its mean position **< 25 % × its median box diagonal** | "Barely moved" relative to its own size, so it works for chicks and for big birds |

```text
        box diagonal d ≈ 80 px  →  threshold = 0.25 × 80 = 20 px
        ┌─────────────┐
        │   · ·  ·    │   ← centre positions over 30 s
        │    ·●·      │      ● = mean position
        │   ·  ·      │   all points within 20 px of ●  →  🔴 IMMOBILE
        └─────────────┘
```

> 📏 Using the **box size** instead of a fixed pixel distance keeps the rule valid whatever the bird's age or its distance from the camera.

#### ⑤ Zone counts 🔢
Each box goes into zone 1, 2 or 3 depending on where its centre falls across the frame width.

#### ⑥ Drawing the demo clip 🎨
Only for video time **60–90 s** (`CLIP_START = 60`, `CLIP_S = 30`). Each frame is copied and annotated:

| Drawn element | OpenCV colour (B, G, R) | Seen as |
|---|---|---|
| Normal tracked bird | `(255, 128, 0)` | 🔵 blue |
| Immobile bird | `(0, 0, 255)` | 🔴 red |
| Text `t=… birds=… immobile=…` | `(0, 255, 255)` | 🟡 yellow |

OpenCV stores colours as **BGR**, not RGB, so `(255, 128, 0)` is blue. Frames are shrunk to 960×540 and written at 5 fps into `demo_tracking.mp4`, so the 30-s clip plays in real time.

> 📝 The code comment says *"first CLIP_S seconds"*, but the clip actually covers seconds **60–90**. At that point every ID is old enough for the immobility rule to apply.

#### ⑦ Outputs 💾

| File | Content |
|---|---|
| `timeseries.csv` | One row per sampled frame (900 rows for 180 s) |
| `summary.json` | Speed, track statistics, immobility statistics |
| `timeseries.png` | 3 stacked plots: birds, activity per zone, immobile flags |
| `demo_tracking.mp4` | The 30-s annotated clip |

### 📈 What the 3 minutes of video showed

```mermaid
xychart-beta
    title "Immobile flags over time (birds)"
    x-axis "video time (s)" [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180]
    y-axis "immobile birds" 0 --> 170
    bar [0, 0, 0, 139, 150, 152, 152, 144, 158, 151, 137, 130, 94, 61, 64, 54, 56, 47, 48]
```

```mermaid
xychart-beta
    title "Mean optical-flow activity, 3 zones averaged"
    x-axis "video time (s)" [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180]
    y-axis "px per frame pair" 0 --> 0.7
    line [0, 0.28, 0.23, 0.18, 0.21, 0.19, 0.21, 0.20, 0.20, 0.23, 0.18, 0.26, 0.29, 0.35, 0.52, 0.58, 0.52, 0.53, 0.42]
```

🔎 **Reading the two charts together:**
- **0–30 s:** no flags yet, because no track is 30 s old.
- **30–110 s (resting 😴):** about 140–160 of ~245 birds are flagged immobile, and activity stays low (~0.2).
- **~104 s and ~111 s (💡 the lights change):** the image washes out, and flow spikes in every zone at once.
- **120–180 s (active 🏃):** activity **more than doubles** (~0.5), and flags fall to ~50.

👉 The flock-level signals **follow real behaviour**. ✅

### 📊 The speed verdict (`summary.json`)

| Measure | Value | Meaning |
|---|---|---|
| Per sampled frame (decode + detect + track + flow) | **93 ms** | max ≈ **10.8 fps** sustained |
| 180 s of video processed in | **110 s** | **0.61 × real time**, i.e. faster than live ⚡ |
| Birds per frame (median) | 245 | |
| Track IDs created | **2,236** | ≈ 9 IDs per real bird 😬 |
| Median track lifetime | **5.8 s** | IDs switch often |
| Tracks lasting > 60 s | 11.5 % | |

```mermaid
pie showData title Are 2,236 track IDs long-lived?
    "Lasted > 60 s" : 257
    "Lasted ≤ 60 s" : 1979
```

---

## 🚧 8. What this tells us, and its limits

```mermaid
mindmap
  root((🐔 Chick-Eye<br/>vision))
    ✅ Proven
      Fine-tuned detector mAP50 0.88
      Runs faster than real time on a laptop
      CPU alone is enough
      Zone activity tracks behaviour
    ⚠️ Weak points
      IDs switch every ~6 s
      1 bird in 5 missed per frame
      Count error ~19 %
      Lighting changes fool the indices
    🔧 Next
      Baseline-relative rules, not a fixed 30 s
      Suppress alarms during light changes
      Better tracking: higher fps, re-ID, tuning
      ~200 labelled frames from Zaghouan
```

1. **😴 "Immobile" ≠ "sick".** Broilers rest a lot, so a fixed 30-s rule flags half the flock. A useful alert must be **relative**: an individual still *while its zone is active*, over 10–30 min, compared with age and hour baselines.
2. **🆔 Identity is the weak link.** With ~245 look-alike birds, per-bird claims such as "isolated for 20 min" aren't reliable yet. Until tracking improves, keep the rules at **zone level**. See [tracking-experiments-report.md](tracking-experiments-report.md) for the plan.
3. **💡 Gate on data quality.** Global brightness jumps should pause behaviour alarms for a few seconds (alarm suppression in ISA-18.2 terms). Logged separately, they can also reveal faults in the lighting programme.
4. **🔬 A tracking hypothesis to test:** `video_test.py` passes `conf=0.25` to `model.track`, which probably drops boxes below 0.25 before ByteTrack's low-confidence second pass can use them. Trying a lower `conf` (e.g. 0.1) is a cheap experiment for longer track lifetimes.

---

## 📖 Glossary

| Term | Meaning |
|---|---|
| 📦 **Bounding box** | Rectangle around one detected bird |
| 🎯 **IoU** | Intersection over Union: how much two boxes overlap (0–1) |
| 📊 **mAP** | mean Average Precision: the standard detection-quality score |
| 🆔 **Track / ID** | The same bird followed across frames under one number |
| 🔮 **Kalman filter** | Predicts where a moving box will be in the next frame |
| 🌊 **Optical flow** | Per-pixel motion between two frames |
| 🔢 **dHash / Hamming** | Tiny image fingerprint / number of differing bits |
| ⚡ **AMP / FP16** | Half-precision maths: less memory, more speed |
| 🎞️ **Real-time factor** | Processing time ÷ video time; < 1 means faster than live |
| 📡 **RTSP** | The protocol IP cameras use to stream live video |

---

<sub>📦 Data: PIO, Boniche et al., *Scientific Data* 2026, [10.5281/zenodo.16686320](https://doi.org/10.5281/zenodo.16686320), CC-BY-4.0 · 🧠 Model and tracker: Ultralytics YOLO11n + ByteTrack · 🐔 Pipeline, training setup and evaluation: Chick-Eye team</sub>
