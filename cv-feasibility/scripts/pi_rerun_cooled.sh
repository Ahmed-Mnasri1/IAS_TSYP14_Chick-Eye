#!/bin/sh
# Rerun, on the Pi 4 with heatsinks + fan, the tests that were held back by heat before cooling.
# Same scripts, videos, models and settings as the fanless runs; only the sample rate goes up
# (1 per second instead of 1 per 5 s). New results go to *_cooled folders, old ones are kept.
#
#   cd ~/chickeye && nohup sh scripts/pi_rerun_cooled.sh > rerun_cooled.log 2>&1 &
#
#  2. live replay, one camera  (was results/pi_angled_10min_1fps: 33 of 600 samples, 670 s paused for heat)
#  3. two cameras together      (was results/mvbrotrack_sample1_dual_640_soak: 1 pair every 5 s)
#  4. subsystem harness: replay + tracking + twin + clip buffer + contract messages
#                               (was results/pi_subsystem_20261123: 0.2 samples/s, peak 73.5 C)
set -u
V055=heldout/055_angled_10min.mp4
C9=heldout/mvbrotrack_sample1/3_9_2023-04-22_15_05_00_15_05_30_960.mp4
C12=heldout/mvbrotrack_sample1/3_12_2023-04-22_15_05_00_15_05_30_960.mp4
PY=venv/bin/python
say() { echo "== $(date +%H:%M:%S) $* (temp $(vcgencmd measure_temp | cut -d= -f2), $(vcgencmd get_throttled))"; }

say "2a live replay 480 px, 1 sample/s"
$PY scripts/pi_live_latest_replay.py model/yolo11n_multisource_480_ncnn_model $V055 results/pi_angled_10min_1fps_cooled \
    --sample-fps 1 --imgsz 480 --seconds 600 > /dev/null 2>&1 || echo "2a failed"
say "2b live replay 320 px, 1 sample/s"
$PY scripts/pi_live_latest_replay.py model/yolo11n_multisource_320_ncnn_model $V055 results/pi_angled_10min_1fps_320_cooled \
    --sample-fps 1 --imgsz 320 --seconds 600 > /dev/null 2>&1 || echo "2b failed"

say "3a two cameras 640 px, 1 pair/s"
$PY scripts/pi_dual_camera_replay.py model/yolo11n_multisource_640_ncnn_model $C12 $C9 \
    --output results/mvbrotrack_sample1_dual_640_1fps_cooled --seconds 600 --loop --sample-fps 1 --imgsz 640 \
    > results/dual_640_1fps.log 2>&1 || echo "3a failed"
say "3b two cameras 320 px, 1 pair/s"
$PY scripts/pi_dual_camera_replay.py model/yolo11n_multisource_320_ncnn_model $C12 $C9 \
    --output results/mvbrotrack_sample1_dual_320_1fps_cooled --seconds 600 --loop --sample-fps 1 --imgsz 320 \
    > results/dual_320_1fps.log 2>&1 || echo "3b failed"

say "4 subsystem harness 480 px, 1 sample/s, tracking"
OUT=results/pi_subsystem_cooled_1fps
mkdir -p "$OUT"
# the original harness and summary, pointed at the new folder; the summary scores 1-s slots instead of 5-s ones
sed "s#results/pi_subsystem_20261123#$OUT#g" results/pi_subsystem_20261123/harness.py > "$OUT/harness.py"
sed -e "s#results/pi_subsystem_20261123#$OUT#g" -e "s/range(0,600,5)/range(0,600,1)/" \
    -e "s/float(row\['slot_due_s'\])+5/float(row['slot_due_s'])+1/" results/pi_subsystem_20261123/summarize.py > "$OUT/summarize.py"
( while [ ! -f "$OUT/.done" ]; do cat /sys/class/thermal/thermal_zone0/temp; vcgencmd get_throttled; sleep 1; done ) > "$OUT/thermal_1s.log" &
$PY "$OUT/harness.py" model/yolo11n_multisource_480_ncnn_model $V055 "$OUT" --sample-fps 1 --imgsz 480 --seconds 600 --track \
    > "$OUT/run.log" 2>&1 || echo "4 failed"
touch "$OUT/.done"
sleep 2
$PY "$OUT/summarize.py" > "$OUT/summarize.log" 2>&1 || echo "4 summary failed"
say "all done"
