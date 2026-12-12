# Raspberry Pi Video Replay Inference Report

**Run date:** 2026-11-15  
**Device:** Raspberry Pi 4B  
**Purpose:** Exercise the vision model with recorded footage at a live-like pace without using a camera or live birds.

## Setup

- **Input video:** `0004.mp4`, extracted from the additional PIO 2023 video archive.
- **Model:** `yolo11n_multisource_640_ncnn_model` (NCNN, CPU inference).
- **Input size:** 640 px.
- **Replay segment:** First 180 seconds of the source video, which is approximately 30 fps.
- **Requested inference sampling:** 1 frame per second.
- **Tracking:** Disabled.
- **Thermal guard:** Pause at 75 C; resume below 65 C.

The clip was not among the video clips listed in the project's documented training, validation, and test splits. This makes it a video-level holdout relative to those lists, but it is still PIO footage from the same data domain; it does not demonstrate generalization to a different farm or prove that no similar frames exist elsewhere in the data.

## Results

| Metric | Result |
| --- | ---: |
| Source-video time reached | 180 s |
| Wall-clock runtime | 184.9 s |
| Scheduled 1 fps samples | 181 |
| Samples processed | 87 |
| Late samples dropped | 94 (51.93%) |
| Median inference time | 404.8 ms |
| 90th-percentile inference time | 521.3 ms |
| Maximum observed lag | 25.03 s |
| Time paused by thermal guard | 55 s |
| Pi temperature after run | 59.9 C |
| Final throttling status | `0x0` |

Across the 87 processed frames, detections ranged from 74 to 90 (median 83; mean 83.4). A checked annotated frame shows detections on broilers, though the labels and boxes overlap heavily in this dense overhead view. These are raw detection counts, not accuracy measurements; the clip has no ground-truth annotations for this run.

## Interpretation

The replay completed, and the model produced detections, but the Pi did **not** sustain the requested 1 processed frame per second throughout this run. More than half the scheduled samples were dropped, primarily as lag accumulated during thermal-guard pauses. The Pi reported no throttling at the end, but the guard still paused inference after the CPU reached its configured temperature limit.

For continuous operation, provide adequate active cooling and repeat the replay to measure performance under steady-state temperatures. Lowering the sampling rate is another option if flock-level measurements can tolerate less frequent updates. This run tested paced file replay and CPU inference; it did not test camera capture, actual farm lighting, the final enclosure, or detection accuracy.

## Output files

The run outputs remain on the Pi at:

`/home/interstellar/chickeye/results/pi_live_replay_0004/`

- `summary.json` - run configuration and aggregate timing/thermal metrics.
- `timeseries.csv` - per-processed-frame timestamps, lag, inference time, detection counts, zones, and temperature.
- `annotated_replay.mp4` - annotated frames that were processed. It is about 44 MB and 87 seconds long because late frames were dropped.

The source video remains on the Pi at:

`/home/interstellar/chickeye/heldout/Videos 2023/0004.mp4`

The standalone replay tool is [`scripts/pi_live_replay.py`](../scripts/pi_live_replay.py); usage instructions are in [`README.md`](../README.md).
