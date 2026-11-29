#!/bin/sh
# Soak test on the Pi: the full per-bird pipeline (pilot_twin.py: detection at 320 px, colour identity,
# twin, panting model) back to back on recorded farm video for DURATION seconds, while the CPU
# temperature, clock, throttle flags and load are logged every 10 s.
#
#   cd ~/chickeye && nohup sh scripts/pi_soak.sh 3600 > soak.log 2>&1 &
#
# Video files are processed as fast as the Pi can (faster than a live camera at 1 sample/s), so this
# is a harder load than the pilot. Output: results/pi_soak_<date>/thermal.csv, runs.jsonl, done.txt
DUR=${1:-3600}
VIDEO=${2:-heldout/mvbrotrack_sample1/3_12_2023-04-22_15_05_00_15_05_30.mp4}
OUT=results/pi_soak_$(date +%Y%m%d_%H%M)
mkdir -p "$OUT"
echo "t,temp_c,arm_hz,throttled,load1" > "$OUT/thermal.csv"
(
  while [ ! -f "$OUT/done.txt" ]; do
    T=$(vcgencmd measure_temp | cut -d= -f2 | tr -d "'C")
    F=$(vcgencmd measure_clock arm | cut -d= -f2)
    H=$(vcgencmd get_throttled | cut -d= -f2)
    L=$(cut -d' ' -f1 /proc/loadavg)
    echo "$(date +%s),$T,$F,$H,$L" >> "$OUT/thermal.csv"
    sleep 10
  done
) &
END=$(( $(date +%s) + DUR ))
N=0
while [ "$(date +%s)" -lt "$END" ]; do
  venv/bin/python scripts/pilot_twin.py --source "$VIDEO" --out "$OUT/run" \
    --model model/yolo11n_multisource_320_ncnn_model --imgsz 320 --birds red,yellow,green,blue,purple \
    --sample-fps 1 --panting-model model/panting_student_mnv3s_96.onnx > "$OUT/last_run.log" 2>&1
  venv/bin/python -c "import json,sys; s=json.load(open('$OUT/run/summary.json')); s.pop('per_bird',None); s['t_end']=__import__('time').time(); print(json.dumps(s))" >> "$OUT/runs.jsonl"
  N=$((N + 1))
done
echo "runs=$N" > "$OUT/done.txt"
sleep 11
echo "soak finished: $N runs in $DUR s -> $OUT"
