#!/bin/bash
# Jury demo, on the Pi: cut and restore the Pi's internet without losing the local network.
# The default route goes away, so Firebase is unreachable, while SSH, the ESP32 link (UART) and the
# phone's local camera view keep working. The bridge notices within ~10 s (two failed checks), the
# ESP32 raises internet_lost 10 s later (demo firmware) and texts the farmer through the gateway phone.
#
#   bash tools/demo_internet.sh off     # cut
#   bash tools/demo_internet.sh on      # restore
#   bash tools/demo_internet.sh status
set -e
SAVE=/tmp/spg_default_route
case "$1" in
  off)
    route=$(ip route show default | head -n 1)
    [ -n "$route" ] || { echo "no default route: internet already off"; exit 0; }
    echo "$route" > "$SAVE"
    sudo ip route del $route
    echo "internet OFF (saved: $route)" ;;
  on)
    [ -s "$SAVE" ] || { echo "nothing saved: reconnect Wi-Fi (sudo nmcli device reapply wlan0)"; exit 1; }
    sudo ip route add $(cat "$SAVE") 2>/dev/null || true
    echo "internet ON: $(ip route show default | head -n 1)" ;;
  status)
    ip route show default
    if timeout 4 bash -c 'exec 3<>/dev/tcp/firestore.googleapis.com/443' 2>/dev/null; then echo "Firestore reachable"; else echo "Firestore NOT reachable"; fi ;;
  *) echo "usage: $0 off|on|status"; exit 2 ;;
esac
