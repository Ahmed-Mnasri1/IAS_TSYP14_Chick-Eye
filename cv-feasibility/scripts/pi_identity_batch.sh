#!/bin/sh
# Test 1: tracking identity on the cooled Pi, two labelled Big Broiler clips at 480 and 320 px.
# Starts when pi_rerun_cooled.sh has finished, so the two never compete for the CPU.
while pgrep -f pi_rerun_cooled.sh > /dev/null; do sleep 20; done
for v in "overhead heldout/091_3_32_1920_008_0_10.mp4" "angled heldout/055_angled_10min.mp4"; do
  set -- $v
  for s in 480 320; do
    echo "== $(date +%H:%M:%S) identity $1 $s px ($(vcgencmd measure_temp))"
    venv/bin/python scripts/pi_identity_track.py model/yolo11n_multisource_${s}_ncnn_model $2 results/pi_identity_cooled/$1_$s --imgsz $s 2>&1 | tail -1
  done
done
echo "== $(date +%H:%M:%S) identity done"
