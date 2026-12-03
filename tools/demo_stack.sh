#!/bin/bash
# Jury demo, on the Pi: start / stop the whole prototype stack in the background, one log per process.
#   broker (Mosquitto, ~/spg/edge/mosquitto) -> serial link to the ESP32 -> edge (--demo) -> bridge
#   (Firebase, the app) -> camera watch (printed figures, live view on :8090, vision messages to the edge)
#   -> edge API on :8080 (the app's Camera tab, and the 10 s clip of each bird alert sent to the app)
#
#   bash ~/spg/tools/demo_stack.sh up        # start what is not running yet
#   bash ~/spg/tools/demo_stack.sh down      # stop everything
#   bash ~/spg/tools/demo_stack.sh status    # what runs, last line of each log
#
# Passwords come from ~/spg/secrets.env (SPG_EDGE_PW, SPG_ESP_PW, SPG_BRIDGE_PW, SPG_VISION_PW,
# SPG_API_TOKEN, SPG_CAMERA_TOKEN).
# The camera's pen outline and figure count: DEMO_ROI / DEMO_EXPECTED (see docs/DEMO_RUNBOOK.md).
# Extra camera options (e.g. pose-photo collection): DEMO_CAMERA_ARGS="--save-crops /home/interstellar/chickeye/poses"
SPG=$HOME/spg
CAM=$HOME/chickeye
LOGS=$SPG/logs
ROI=${DEMO_ROI:-0.03,0.1,0.97,0.97}
EXPECTED=${DEMO_EXPECTED:-14}
mkdir -p "$LOGS"
set -a; . "$SPG/secrets.env"; set +a

# name | working dir | pattern that finds the running process | command
procs() {
  cat <<EOF
broker|$SPG/edge/mosquitto|mosquitto -c mosquitto.conf|/usr/sbin/mosquitto -c mosquitto.conf
serial|$SPG|spg.runtime.serial_link|$SPG/venv/bin/python -m spg.runtime.serial_link --port /dev/serial0 --mqtt-port 1883 --password $SPG_ESP_PW
edge|$SPG|spg.runtime.edge_main|$SPG/venv/bin/python -m spg.runtime.edge_main --demo --port 1883 --password $SPG_EDGE_PW
bridge|$SPG|bridge.main|env PYTHONPATH=$SPG/backend $SPG/venv/bin/python -m bridge.main --host 127.0.0.1 --port 1883 --key $SPG/secrets/firebase-key.json --password $SPG_BRIDGE_PW
camera|$CAM|scripts/pi_live_watch.py|$CAM/venv/bin/python scripts/pi_live_watch.py figures --demo --expected $EXPECTED --roi $ROI --mqtt-host 127.0.0.1 --mqtt-password $SPG_VISION_PW --bind 0.0.0.0 $DEMO_CAMERA_ARGS
api|$SPG|edge_api.main|env PYTHONPATH=$SPG/backend $SPG/venv/bin/python -m edge_api.main --db $SPG/data/spg.sqlite --edge-password $SPG_EDGE_PW --bridge-password $SPG_BRIDGE_PW --http-host 0.0.0.0 --camera url:http://127.0.0.1:8090/raw.mjpg
EOF
}

running() { pgrep -f -- "$1" | grep -v "^$$\$" | head -n 1; }

case "$1" in
  up)
    procs | while IFS='|' read -r name dir pat cmd; do
      if [ -n "$(running "$pat")" ]; then echo "$name: already running"; continue; fi
      (cd "$dir" && setsid -f $cmd >> "$LOGS/$name.log" 2>&1 < /dev/null)
      sleep 2
      if [ -n "$(running "$pat")" ]; then echo "$name: started"; else echo "$name: FAILED, see $LOGS/$name.log"; fi
    done ;;
  down)
    procs | tac | while IFS='|' read -r name dir pat cmd; do
      pid=$(running "$pat")
      [ -n "$pid" ] && pkill -f -- "$pat" && echo "$name: stopped" || echo "$name: not running"
    done ;;
  status)
    procs | while IFS='|' read -r name dir pat cmd; do
      pid=$(running "$pat")
      printf '%-7s %-12s %s\n' "$name" "${pid:+pid $pid}" "$(tail -n 1 "$LOGS/$name.log" 2>/dev/null | cut -c1-110)"
    done ;;
  *) echo "usage: $0 up|down|status"; exit 2 ;;
esac
