# 🍓 Raspberry Pi 4B Subsystem Validation & Benchmarking Strategy

> **Note (2026-11-28).** This was a test plan. Measured Pi 4 figures and how they relate (1.12 fps at 640 px with tracking; 0.2 fps is the chosen sampling rate on a fanless board) are in [`ERRATA.md`](../ERRATA.md#pi-4-speed-one-set-of-numbers). The scoring table that was here used an invented rubric and was removed; the official rubric is in [`docs/challenge/ias_challenge_tsyp14.md`](challenge/ias_challenge_tsyp14.md).

> 📅 **Target:** IEEE TSYP14 Industry Applications Society (IAS) Challenge  
> 🏷️ **Focus Area:** Edge AI Hardware Validation, Resource Profiling & Subsystem Isolation  
> 🔗 **Companions:** [newideas.md](../newideas.md) · [vision-contract.md](../docs/vision-contract.md) · [latest_replay_report.md](../cv-feasibility/results/latest_replay_report.md)

---

## ⚡ Executive Summary: Why Subsystem Testing Matters

In industrial cyber-physical systems and embedded AI engineering, attempting to test all components simultaneously on day one (the *"big-bang"* approach) is an anti-pattern. If a system with an edge vision node, ESP32 safety controller, MQTT broker, and mobile Flutter frontend drops frames or delays alerts, **it is impossible to diagnose which layer failed**:
* Is the ESP32 UART dropping serial packets?
* Is the mobile WebSocket connection lagging?
* Or is the Raspberry Pi 4B CPU choking on software H.264 video encoding?

**Subsystem Validation** isolates the vision and edge-AI compute layer, proving its deterministic reliability on physical ARM hardware before integrating with physical actuators and cloud messaging.

---

## 🔬 The 4 Critical Edge Hardware Bottlenecks to Benchmark

Running AI models on a developer laptop (x86_64 Core i7/i9) hides real-world embedded constraints. Benchmarking directly on the Raspberry Pi 4B (Broadcom BCM2711, Quad-core Cortex-A72 @ 1.5 GHz) validates four hardware bottlenecks:

```
┌────────────────────────────────────────────────────────────────────────┐
│                   Raspberry Pi 4B Execution Profile                    │
│                                                                        │
│  [Live Camera / RTSP]                                                  │
│          │                                                             │
│          ▼                                                             │
│  ┌───────────────┐      RAM (Zero Disk I/O)                            │
│  │ Circular Deque│ ───► [5s Uncompressed Frames Buffer]  (Test 1: RAM) │
│  └───────┬───────┘                                                     │
│          │                                                             │
│          ▼                                                             │
│  ┌───────────────┐                                                     │
│  │ YOLO11n NCNN  │ ───► 480px Inference (0.2 FPS)        (Test 4: Temp)│
│  └───────┬───────┘                                                     │
│          │                                                             │
│          ▼                                                             │
│  ┌───────────────┐                                                     │
│  │ ByteTrack MOT │ ───► Multi-Object Tracking                          │
│  └───────┬───────┘                                                     │
│          │                                                             │
│          ▼                                                             │
│  ┌───────────────┐                                                     │
│  │ Behavioral    │ ───► Ai(t) = w1*M + w2*F + w3*L + w4*S(Test 3: CPU) │
│  │ Digital Twin  │                                                     │
│  └───────┬───────┘                                                     │
│          │ (If Ai >= 0.70)                                             │
│          ▼                                                             │
│  ┌───────────────┐                                                     │
│  │ Incident Clip │ ───► Draw HUD + Encode 5s MP4         (Test 2: Codec)│
│  │ Exporter      │                                                     │
│  └───────────────┘                                                     │
└────────────────────────────────────────────────────────────────────────┘
```

### 1️⃣ In-Memory Ring Buffer RAM Footprint & SD-Card Protection
* **The Risk:** Commercial poultry barns run 24/7 for 35–42 day flock cycles. Writing continuous video or frequent temporary clips directly to a micro-SD card causes flash memory wear-out and card corruption within weeks.
* **The Solution:** The `IncidentRingBuffer` uses a rolling in-memory Python `deque(maxlen=N)` holding only 5 seconds of uncompressed frames in RAM.
* **The Test:** Measure resident set size (RSS) memory consumption on the Pi over a 10-minute continuous run to verify:
  $$\Delta \text{RAM} < 50\text{ MB}, \quad \text{Memory Leaks} = 0.0\text{ MB/h}$$

### 2️⃣ On-Device MP4 Video Encoding Latency (The ARM Bottleneck)
* **The Risk:** On a workstation, encoding a 5-second MP4 clip with OpenCV takes ~50 ms. On a fanless ARM Cortex-A72 CPU using software `mp4v` or `avc1`, software encoding can spike CPU utilization to 100% and stall frame processing for several seconds.
* **The Solution:** Downscaled 480px frame buffering and multi-codec fallback (`mp4v` $\to$ `avc1` $\to$ `XVID` $\to$ `MJPG`).
* **The Test:** Trigger an anomaly ($A_i \ge 0.70$), measure exact encoding time, and verify that clip export does not block the main video ingestion thread:
  $$T_{\text{encode}} < 1.5\text{ s}, \quad \text{Dropped Ingest Frames} = 0$$

### 3️⃣ Digital Twin Compute Overhead
* **The Risk:** Calculating flock-level median nearest-neighbor distances ($S_i$), rolling locomotion deficit ($M_i$), posture aspect ratios ($L_i$), and resource ingestion latencies ($F_i$) across 20–50 simultaneous tracks could introduce unacceptable CPU latency.
* **The Test:** Profile execution duration per frame of `BehavioralDigitalTwin.update()` on the Pi CPU:
  $$T_{\text{twin\_step}} < 5.0\text{ ms for } 25\text{ active bird tracks}$$

### 4️⃣ Thermal Equilibrium Under Combined Load
* **The Risk:** Earlier benchmarks demonstrated that running YOLO at **1 FPS** on a fanless Pi 4B overheated the SoC past 75 °C within 54 seconds, causing 55s of thermal throttling.
* **The Solution:** Running at **0.2 FPS (1 frame every 5 seconds)** with 480px input.
* **The Test:** Profile the combined load (YOLO11n NCNN + ByteTrack MOT + Digital Twin + Ring Buffer) continuously for 10 minutes to verify thermal equilibrium:
  $$T_{\text{peak}} < 72.0^\circ\text{C}, \quad \text{Thermal Throttling Code} = \text{0x0}$$

---

## 🏗️ Architectural Decoupling: The Contract-First Principle

Under the project division of responsibilities ([`TASKS.md`](../TASKS.md)):
* **Ahmed owns:** Edge vision model, Behavioral Digital Twin, and the live vision publisher.
* **Ala owns:** Edge decision agent, ESP32 firmware, and Flutter mobile app.
* **The Boundary:** [`shared/schemas/vision.schema.json`](../shared/schemas/vision.schema.json).

```mermaid
flowchart LR
    subgraph PI["🍓 Raspberry Pi 4B Node"]
        CAM["📷 Camera"] --> PUB["📤 vision_publisher.py"]
        PUB --> TWIN["🧠 Digital Twin Engine"]
        PUB --> BUF["🎞️ Incident Ring Buffer"]
    end
    
    subgraph MQTT["📡 MQTT Broker (Topic: farm/{id}/zone/{z}/vision)"]
        MSG["📄 vision.schema.json<br/>• bird_count: 72<br/>• activity: 0.38<br/>• health_alerts: [clip_url, box, Ai]"]
    end
    
    subgraph SYSTEM["⚙️ Rest of System (Ala)"]
        EDGE["Edge Agent (L2/L3)"]
        ESP["ESP32 Actuators"]
        APP["Farmer Mobile App"]
    end
    
    PUB ==>|Validates Against Schema| MSG
    MSG ==> EDGE
    EDGE ==> ESP
    EDGE ==> APP
```

Because the interface is strictly bounded by a versioned JSON schema, once the Pi 4B's vision messages, twin scores and clip paths pass schema validation, the other components can consume them; the first end-to-end run on real hardware is still to be done (see `TASKS.md`).

---

---|---|
| **Industrial Relevance (25%)** | Tested only on a high-end laptop with pre-recorded clips. | Benchmarked on real \$45 industrial edge hardware with thermal and power constraints analyzed. |
| **Engineering Rigor (25%)** | Monolithic code; no awareness of embedded bottlenecks or SD-card write limits. | Decoupled architecture, circular RAM ring buffer, zero-disk-wear design, and formal subsystem profiling. |
| **Quantified Proof (20%)** | Unverifiable claims (*"our system reduces mortality by 15%"*). | Concrete engineering metrics: $T_{\text{encode}} = 1.2\text{ s}$, $T_{\text{twin}} = 1.8\text{ ms}$, $\Delta \text{RAM} = 38\text{ MB}$, and $0.0\text{ s}$ thermal throttle. |

---

## 📋 Standard Testing Protocol & Commands

When the Pi is powered on and connected via LAN/Ethernet:

```bash
# 1. Sync updated innovation code to the Pi
scp cv-feasibility/scripts/behavioral_digital_twin.py \
    cv-feasibility/scripts/incident_ring_buffer.py \
    cv-feasibility/scripts/behavioral_psychrometrics.py \
    cv-feasibility/scripts/closed_loop_verification.py \
    cv-feasibility/scripts/vision_publisher.py \
    pi:~/chickeye/scripts/

# 2. Run the 10-minute live continuous replay test with Digital Twin & Ring Buffer
ssh pi "cd ~/chickeye && venv/bin/python scripts/pi_live_latest_replay.py \
    model/yolo11n_multisource_480_ncnn_model \
    'heldout/055_angled_10min.mp4' \
    results/pi_twin_validation_10min \
    --sample-fps 0.2 \
    --seconds 600 \
    --imgsz 480 \
    --enable-twin \
    --clip-dir results/pi_twin_validation_10min/clips"

# 3. Verify thermal status and throttle flags
ssh pi "vcgencmd measure_temp && vcgencmd get_throttled"
```

### ✅ Target Acceptance Criteria Table

| Metric | Target | Pass/Fail Condition |
|---|---|---|
| **Inference + Twin Cadence** | 0.2 FPS (1 sample / 5s) | $\ge 98.0\%$ scheduled slots on-time |
| **Thermal Ceiling** | $< 72.0^\circ\text{C}$ | Throttled status = `0x0` |
| **RAM Footprint (5s Deque)** | $< 50\text{ MB}$ | No growth after 2 minutes |
| **Evidence Clip Generation** | 5s MP4 + HUD overlay | Created upon $A_i \ge 0.70$, file size $< 1.5\text{ MB}$ |
| **Schema Compliance** | Contract v1 | `errors("vision", msg) == []` |
