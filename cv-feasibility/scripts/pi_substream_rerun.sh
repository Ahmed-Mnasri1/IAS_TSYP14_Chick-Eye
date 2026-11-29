#!/bin/sh
# Same tests as pi_rerun_cooled.sh / pi_identity_batch.sh / pi_virtual_camera_test.sh, but fed with a camera
# "substream": 640x360 instead of 1080p (and 12.5 fps for the network camera). Question: does 480 px fit at
# 1 sample/s once the Pi no longer decodes 1080p at 25 fps?
#
#   cd ~/chickeye && nohup sh scripts/pi_substream_rerun.sh > substream.log 2>&1 &
# needs heldout/substream/*_360p.mp4 (ffmpeg -vf scale=640:360) and, on the laptop (192.168.137.1):
#   virtual_camera.py <MVBroTrack sample 1, camera 10> --port 8091 --width 1280 --fps 12.5
#   virtual_camera.py <same>                           --port 8092 --width 640  --fps 12.5
set -u
PY=venv/bin/python
S055=heldout/substream/055_angled_10min_360p.mp4
S091=heldout/substream/091_3_32_1920_008_0_10_360p.mp4
M480=model/yolo11n_multisource_480_ncnn_model
M320=model/yolo11n_multisource_320_ncnn_model
R=results/pi_substream
mkdir -p $R
say() { echo "== $(date +%H:%M:%S) $* ($(vcgencmd measure_temp), $(vcgencmd get_throttled))"; }

say "A live replay 480 px, 360p source"
$PY scripts/pi_live_latest_replay.py $M480 $S055 $R/live_480 --sample-fps 1 --imgsz 480 --seconds 600 > /dev/null 2>&1 || echo "A failed"

say "B subsystem harness 480 px + tracking, 360p source"
OUT=$R/subsystem_480
mkdir -p "$OUT"
sed "s#results/pi_subsystem_cooled_1fps#$OUT#g" results/pi_subsystem_cooled_1fps/harness.py > "$OUT/harness.py"
sed "s#results/pi_subsystem_cooled_1fps#$OUT#g" results/pi_subsystem_cooled_1fps/summarize.py > "$OUT/summarize.py"
( while [ ! -f "$OUT/.done" ]; do cat /sys/class/thermal/thermal_zone0/temp; vcgencmd get_throttled; sleep 1; done ) > "$OUT/thermal_1s.log" &
$PY "$OUT/harness.py" $M480 $S055 "$OUT" --sample-fps 1 --imgsz 480 --seconds 600 --track > "$OUT/run.log" 2>&1 || echo "B failed"
touch "$OUT/.done"; sleep 2
$PY "$OUT/summarize.py" > "$OUT/summarize.log" 2>&1 || echo "B summary failed"

for spec in "overhead_480 $S091 $M480 480" "angled_480 $S055 $M480 480" "overhead_320 $S091 $M320 320"; do
    set -- $spec
    say "C identity $1, 360p source"
    $PY scripts/pi_identity_track.py $3 $2 $R/identity_$1 --imgsz $4 2>/dev/null | tail -1 || echo "identity $1 failed"
done

for spec in "720p 8091" "360p 8092"; do
    set -- $spec
    say "D network camera $1 at 12.5 fps, pilot_twin 480 px"
    OUT=$R/virtual_camera_$1
    mkdir -p $OUT
    ( while [ ! -f "$OUT/.done" ]; do echo "$(date +%s),$(cat /sys/class/thermal/thermal_zone0/temp),$(vcgencmd get_throttled | cut -d= -f2)"; sleep 5; done ) > "$OUT/thermal.csv" &
    $PY scripts/pilot_twin.py --source http://192.168.137.1:$2/stream.mjpg --model $M480 --imgsz 480 \
        --birds red,yellow,green,blue,purple --sample-fps 1 --panting-model model/panting_student_mnv3s_96.onnx --save-windows --max-seconds 600 --out $OUT \
        > $OUT/run.log 2>&1 || echo "D $1 failed"
    touch "$OUT/.done"
done
say "substream done"
