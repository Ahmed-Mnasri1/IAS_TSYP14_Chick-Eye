#!/usr/bin/env bash
# Copy the demo code from this PC to the Pi and restart the demo stack (run from the repo root, Git Bash):
#
#     bash tools/deploy_to_pi.sh                    # Pi on the cable (192.168.137.192)
#     bash tools/deploy_to_pi.sh 192.168.2.134      # or its Wi-Fi address
#
# It copies the files the live demo runs (camera, controller, cloud bridge, camera service, config),
# never secrets, then restarts everything with tools/demo_stack.sh. Takes about a minute.
set -euo pipefail
PI="interstellar@${1:-192.168.137.192}"
cd "$(dirname "$0")/.."

ssh -o ConnectTimeout=8 "$PI" true || { echo "Pi not reachable at $PI"; exit 1; }

echo "camera (~/chickeye/scripts)"
scp -q cv-feasibility/scripts/{pi_live_watch,figure_detector,posture_watch,pose_classifier,huddle_watch,vision_publisher,lens_watch}.py \
    edge/spg/runtime/failover.py "$PI":chickeye/scripts/
echo "controller (~/spg/edge)"
scp -q edge/spg/{events,weather}.py "$PI":spg/edge/spg/
scp -q edge/spg/runtime/{edge_main,serial_link,failover,topics}.py "$PI":spg/edge/spg/runtime/
scp -q edge/spg/agent/{huddle_alert,l3,outlook,vision_ingest}.py "$PI":spg/edge/spg/agent/
echo "cloud bridge + camera service (~/spg/backend)"
scp -q backend/bridge/{outbox,firebase_bridge,push_text,check_key,add_member}.py "$PI":spg/backend/bridge/
scp -q backend/edge_api/{camera,api}.py backend/edge_api/jury.html "$PI":spg/backend/edge_api/
echo "config + stack script"
scp -q config/{agent,alarms,demo,farm,safety}.yaml "$PI":spg/config/
scp -q shared/schemas/{common,decision,edge_heartbeat}.schema.json "$PI":spg/shared/schemas/
scp -q edge/mosquitto/acl "$PI":spg/edge/mosquitto/        # the LCD display topic
scp -q tools/{demo_stack.sh,preflight.py} "$PI":spg/tools/
ssh "$PI" "sed -i 's/\r$//' ~/spg/tools/demo_stack.sh"     # Windows line endings break bash

echo "restart"
ssh "$PI" 'bash ~/spg/tools/demo_stack.sh down >/dev/null 2>&1; sleep 3; bash ~/spg/tools/demo_stack.sh up >/dev/null 2>&1; sleep 30; bash ~/spg/tools/demo_stack.sh status | cut -c1-110'
