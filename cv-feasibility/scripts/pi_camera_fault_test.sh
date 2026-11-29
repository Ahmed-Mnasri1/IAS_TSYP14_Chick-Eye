#!/bin/sh
# Camera drop and recovery: pilot_twin.py on the laptop's network camera (virtual_camera.py, which accepts
# /control?drop=N and /control?freeze=N), with faults injected while it runs.
#   1. baseline, --no-reconnect: one 30-s drop at 60 s (old behaviour)
#   2. reconnect (default): 30-s drop at 90 s, 30-s freeze at 180 s, 120-s drop at 270 s; 8 minutes
#
#   cd ~/chickeye && nohup sh scripts/pi_camera_fault_test.sh > fault.log 2>&1 &
set -u
CAM=http://192.168.137.1:8091
PY=venv/bin/python
R=results/pi_camera_faults
mkdir -p $R
twin() {  # out, max seconds, extra args
    $PY scripts/pilot_twin.py --source $CAM/stream.mjpg --model model/yolo11n_multisource_480_ncnn_model --imgsz 480 \
        --birds red,yellow,green,blue,purple --sample-fps 1 --panting-model model/panting_student_mnv3s_96.onnx \
        --max-seconds $2 --status-every 5 --out $1 $3 > $1.log 2>&1
    echo "== $(date +%H:%M:%S) $1 exited with $?"
}
fault() { sleep $1; curl -s "$CAM/control?$2" > /dev/null; echo "== $(date +%H:%M:%S) fault $2"; }

echo "== $(date +%H:%M:%S) 1 baseline, no reconnect"
fault 60 drop=30 &
twin $R/no_reconnect 180 --no-reconnect
wait
sleep 35

echo "== $(date +%H:%M:%S) 2 reconnect"
( fault 90 drop=30; fault 90 freeze=30; fault 90 drop=120 ) &
twin $R/reconnect 480 ""
wait
echo "== $(date +%H:%M:%S) faults done"
