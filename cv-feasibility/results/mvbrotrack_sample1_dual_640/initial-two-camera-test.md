# Initial two-camera Raspberry Pi test

The Raspberry Pi 4B replayed two synchronized views of the same broiler pen from MVBroTrack sample 1. A shared 640-pixel YOLO11n NCNN model analyzed each sampled pair. [Dataset](https://github.com/decide-ugent/Multi-View-Broiler-Tracking#mvbrotrack-dataset)

## Results

| Measurement | Result |
|---|---:|
| Playback duration | 28.6 s |
| Playback rate per camera | 25 FPS |
| Frames replayed per camera | 715 |
| Detection interval | 5 s |
| Pairs analyzed | 6 |
| Missed scheduled samples | 0 |
| Camera 9 detections per sample | 35 to 40 |
| Camera 12 detections per sample | 38 to 45 |
| Combined inference time per pair | 1,614.5 to 1,707.3 ms |
| Frame publication lag, 95th percentile | 40 ms |
| Peak sampled CPU temperature | 70.6 °C |
| Pi throttling flags before and after | `throttled=0x0` / `throttled=0x0` |

The counts are per camera and may include the same bird in both views. Detection accuracy against ground truth was not measured.

[Camera 9 annotated frame](view-2.jpg) and [camera 12 annotated frame](view-1.jpg)

## Sample log

Playback time and replay frame identify the same moment in both views. Frame age measures the time from the pair becoming available to inference starting on that camera.

| Playback (s) | Replay frame | Publish lag (ms) | Cam 9 detections | Cam 9 inference (ms) | Cam 9 frame age (ms) | Cam 12 detections | Cam 12 inference (ms) | Cam 12 frame age (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.00 | 0 | 40.0 | 36 | 866.9 | 799.7 | 38 | 798.9 | 0.8 |
| 4.96 | 124 | 6.8 | 35 | 832.2 | 828.9 | 38 | 790.3 | 38.6 |
| 9.96 | 249 | 12.0 | 40 | 840.0 | 896.4 | 43 | 867.3 | 29.0 |
| 14.96 | 374 | 4.6 | 36 | 912.1 | 821.9 | 45 | 785.1 | 36.8 |
| 19.96 | 499 | 5.0 | 38 | 900.5 | 823.3 | 44 | 787.5 | 35.8 |
| 24.96 | 624 | 4.5 | 38 | 823.9 | 826.8 | 39 | 790.6 | 36.3 |
