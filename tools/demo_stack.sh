#!/bin/bash
# Jury demo, on the Pi: start / stop the whole prototype stack in the background, one log per process.
#   broker (Mosquitto, ~/spg/edge/mosquitto) -> serial link to the ESP32 -> edge (--demo) -> bridge
#   (Firebase, the app) -> camera watch (printed figures, live view on :8090, vision messages to the edge)
#   -> edge API on :8080 (the app's Camera tab, and the 10 s clip of each bird alert sent to the app)
#
#   bash ~/spg/tools/demo_stack.sh up        # start what is not running yet
#   bash ~/spg/tools/demo_stack.sh down      # stop everything
#   bash ~/spg/tools/demo_stack.sh status    # what runs, last line of each log
#   bash ~/spg/tools/demo_stack.sh brain-down   # failover demo: stop the Pi's "brain" (broker, edge, bridge,
#                                                # API); the camera and the ESP32 link keep running and switch
#                                                # to the backup server (tools/backup_server.py on the PC)
#   bash ~/spg/tools/demo_stack.sh brain-up     # the brain comes back; camera and link return to it
#
# Backup server: BACKUP_HOST (default 192.168.137.1, the PC at the end of the Pi's cable). Empty = no failover.
#
# Passwords come from ~/spg/secrets.env (SPG_EDGE_PW, SPG_ESP_PW, SPG_BRIDGE_PW, SPG_VISION_PW,
# SPG_API_TOKEN, SPG_CAMERA_TOKEN).
# The camera's pen outline and figure count: DEMO_ROI / DEMO_EXPECTED (see docs/DEMO_RUNBOOK.md).
# Extra camera options (e.g. pose-photo collection): DEMO_CAMERA_ARGS="--save-crops /home/interstellar/chickeye/poses"
SPG=$HOME/spg
CAM=$HOME/chickeye
LOGS=$SPG/logs
ROI=${DEMO_ROI:-0.12,0.52,0.82,1.0}   # the mat around the figures (2026-12-10 camera position)
LENS_AFTER=${DEMO_LENS_AFTER:-3}   # seconds of covered/dusty/frozen view before "camera blocked" (camera default 8; 3 for the demo, 2026-12-12)
EXPECTED=${DEMO_EXPECTED:-14}
BACKUP_HOST=${BACKUP_HOST-192.168.137.1}
BACKUP_PORT=${BACKUP_PORT:-1884}     # the PC's own Mosquitto service keeps 1883
FAILOVER=""
[ -n "$BACKUP_HOST" ] && FAILOVER="--failover-silent-s 10"
LINK_BACKUP=""; CAM_BACKUP=""
[ -n "$BACKUP_HOST" ] && LINK_BACKUP="--backup-host $BACKUP_HOST --backup-port $BACKUP_PORT $FAILOVER" && CAM_BACKUP="--mqtt-backup-host $BACKUP_HOST --mqtt-backup-port $BACKUP_PORT $FAILOVER"
BRAIN="broker edge bridge api"
# The app's live Camera tab: the edge API as the phone reaches it (the Pi's Wi-Fi address, e.g. on the
# gateway phone's hotspot). The bridge writes it to Firestore at start; the backup server writes its own.
if [ -z "$SPG_CAMERA_LAN_URL" ]; then
  WLAN_IP=$(ip -4 -o addr show wlan0 2>/dev/null | awk '{print $4}' | cut -d/ -f1 | head -n 1)
  [ -n "$WLAN_IP" ] && export SPG_CAMERA_LAN_URL="http://$WLAN_IP:8080"
fi
mkdir -p "$LOGS"
set -a; . "$SPG/secrets.env"; set +a

# name | working dir | pattern that finds the running process | command
procs() {
  cat <<EOF
broker|$SPG/edge/mosquitto|mosquitto -c mosquitto.conf|/usr/sbin/mosquitto -c mosquitto.conf
serial|$SPG|spg.runtime.serial_link|$SPG/venv/bin/python -m spg.runtime.serial_link --port /dev/serial0 --mqtt-port 1883 --password $SPG_ESP_PW $LINK_BACKUP
edge|$SPG|spg.runtime.edge_main|$SPG/venv/bin/python -m spg.runtime.edge_main --demo --port 1883 --password $SPG_EDGE_PW
bridge|$SPG|bridge.main|env PYTHONPATH=$SPG/backend $SPG/venv/bin/python -m bridge.main --demo --host 127.0.0.1 --port 1883 --key $SPG/secrets/firebase-key.json --password $SPG_BRIDGE_PW
camera|$CAM|scripts/pi_live_watch.py|$CAM/venv/bin/python scripts/pi_live_watch.py figures --demo --expected $EXPECTED --roi $ROI --mqtt-host 127.0.0.1 --mqtt-password $SPG_VISION_PW --bind 0.0.0.0 --flip-hold 0.5 --pose-period 0.25 --pose-smooth 0.3 --lens-after $LENS_AFTER $CAM_BACKUP $DEMO_CAMERA_ARGS
api|$SPG|edge_api.main|env PYTHONPATH=$SPG/backend $SPG/venv/bin/python -m edge_api.main --db $SPG/data/spg.sqlite --edge-password $SPG_EDGE_PW --bridge-password $SPG_BRIDGE_PW --http-host 0.0.0.0 --camera url:http://127.0.0.1:8090/raw.mjpg --camera-fps 8
EOF
}

running() { pgrep -f -- "$1" | grep -v "^$$\$" | head -n 1; }
# stop a service; anything still there after 3 s is killed (the camera API waits for the app's open
# live-video connection and never exits by itself, so brain-up then saw it "already running", 2026-12-12)
stop() { pkill -f -- "$1" || return 1; for _ in 1 2 3 4 5 6; do [ -z "$(running "$1")" ] && return 0; sleep 0.5; done; pkill -9 -f -- "$1"; return 0; }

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
      [ -n "$pid" ] && stop "$pat" && echo "$name: stopped" || echo "$name: not running"
    done ;;
  brain-down)
    procs | tac | while IFS='|' read -r name dir pat cmd; do
      case " $BRAIN " in *" $name "*) ;; *) continue ;; esac
      pid=$(running "$pat")
      [ -n "$pid" ] && stop "$pat" && echo "$name: stopped" || echo "$name: not running"
    done
    echo "camera + ESP32 link still running: they switch to the backup server ($BACKUP_HOST) in a few seconds" ;;
  brain-up)
    procs | while IFS='|' read -r name dir pat cmd; do
      case " $BRAIN " in *" $name "*) ;; *) continue ;; esac
      if [ -n "$(running "$pat")" ]; then echo "$name: already running"; continue; fi
      (cd "$dir" && setsid -f $cmd >> "$LOGS/$name.log" 2>&1 < /dev/null)
      sleep 2
      if [ -n "$(running "$pat")" ]; then echo "$name: started"; else echo "$name: FAILED, see $LOGS/$name.log"; fi
    done
    echo "camera + ESP32 link return to the Pi about 5 s after its edge's first heartbeat" ;;
  status)
    procs | while IFS='|' read -r name dir pat cmd; do
      pid=$(running "$pat")
      printf '%-7s %-12s %s\n' "$name" "${pid:+pid $pid}" "$(tail -n 1 "$LOGS/$name.log" 2>/dev/null | cut -c1-110)"
    done ;;
  check)
    # pre-flight before the jury: every piece up, fresh and talking (about 10 s)
    EXPECTED=$EXPECTED BACKUP_HOST=$BACKUP_HOST BACKUP_PORT=$BACKUP_PORT       $SPG/venv/bin/python $SPG/tools/preflight.py --secrets $SPG/secrets.env ;;
  reset)
    # between rehearsals: a fresh start (no flagged bird, no huddle memory, fan back to normal), then check
    bash "$0" down; sleep 2; bash "$0" up; echo "waiting 30 s for the camera to settle..."; sleep 30; bash "$0" check ;;
  *) echo "usage: $0 up|down|status|brain-down|brain-up|check|reset"; exit 2 ;;
esac
