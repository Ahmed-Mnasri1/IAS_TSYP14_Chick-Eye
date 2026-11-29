#!/bin/sh
# Started by systemd (chickeye-twin.service) at boot: the per-bird pipeline on the pen camera, with
# reconnection and a status line every 60 s. Each start gets its own folder under results/service/.
# Settings are read from ~/chickeye/service.env when present (CAMERA_URL, IMGSZ, MAX_SECONDS).
cd "$(dirname "$0")/.." || exit 1
[ -f service.env ] && . ./service.env
CAMERA_URL=${CAMERA_URL:-http://192.168.137.1:8091/stream.mjpg}
IMGSZ=${IMGSZ:-480}
# the Pi has no battery clock: after a cold boot its time is the last saved one until NTP syncs.
# Wait up to 2 minutes for the sync so folder names and timestamps are right; go on without it offline.
j=0
until [ "$(timedatectl show -p NTPSynchronized --value 2>/dev/null)" = yes ] || [ $j -ge 40 ]; do sleep 3; j=$((j + 1)); done
SYNC=$(timedatectl show -p NTPSynchronized --value 2>/dev/null)
OUT=results/service/$(date +%Y%m%d_%H%M%S)
mkdir -p "$OUT"
echo "$(date -Is) start, uptime $(cut -d' ' -f1 /proc/uptime) s, clock synchronised: $SYNC after $((j * 3)) s" > "$OUT/start.txt"
# the camera may not be up yet at boot: wait for it, up to 5 minutes
i=0
until [ "$(curl -s -m 3 -o /dev/null -w "%{http_code}" "$CAMERA_URL")" = 200 ] || [ $i -ge 100 ]; do sleep 3; i=$((i + 1)); done
echo "$(date -Is) camera reachable after $((i * 3)) s" >> "$OUT/start.txt"
( while [ ! -f "$OUT/.done" ]; do echo "$(date +%s),$(cat /sys/class/thermal/thermal_zone0/temp),$(vcgencmd get_throttled | cut -d= -f2),$(vcgencmd measure_clock arm | cut -d= -f2)"; sleep 60; done ) > "$OUT/thermal.csv" &
exec_rc=0
venv/bin/python scripts/pilot_twin.py --source "$CAMERA_URL" --model model/yolo11n_multisource_${IMGSZ}_ncnn_model \
    --imgsz "$IMGSZ" --birds red,yellow,green,blue,purple --sample-fps 1 \
    --panting-model model/panting_student_mnv3s_96.onnx --status-every 60 \
    ${MAX_SECONDS:+--max-seconds $MAX_SECONDS} --out "$OUT" > "$OUT/run.log" 2>&1 || exec_rc=$?
touch "$OUT/.done"
exit $exec_rc
