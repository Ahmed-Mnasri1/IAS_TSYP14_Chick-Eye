#!/bin/sh
# Per-bird pipeline on a live network camera stream of unseen footage (MVBroTrack camera 10, served
# by cv-feasibility/scripts/virtual_camera.py on the laptop). Starts after the identity batch.
URL=${1:-http://192.168.137.1:8090/stream.mjpg}
OUT=results/pi_virtual_camera_cooled
while ! grep -q "identity done" identity_cooled.log 2>/dev/null; do sleep 20; done
mkdir -p $OUT
( while [ ! -f $OUT/.done ]; do echo "$(date +%s),$(cat /sys/class/thermal/thermal_zone0/temp),$(vcgencmd get_throttled | cut -d= -f2)"; sleep 5; done ) > $OUT/thermal.csv &
echo "== $(date +%H:%M:%S) virtual camera test ($(vcgencmd measure_temp))"
venv/bin/python scripts/pilot_twin.py --source $URL --out $OUT --model model/yolo11n_multisource_320_ncnn_model --imgsz 320 \
  --birds red,yellow,green,blue,purple --sample-fps 1 --panting-model model/panting_student_mnv3s_96.onnx \
  --save-windows --max-seconds 600 > $OUT/run.log 2>&1
touch $OUT/.done
echo "== $(date +%H:%M:%S) virtual camera done"
