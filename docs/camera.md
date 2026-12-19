# Camera tab: what the vision sees, on the farm and away from it

The app's **Camera** tab shows the pen as the vision sees it, with the boxes and track ids of the birds,
the flock's behaviour, and the camera's health alerts. The camera hub and app path are implemented;
the Raspberry Pi CSI feed and detection of the printed chickens still need an on-device validation run.

```mermaid
flowchart LR
  CAM["Camera or recording<br/>(laptop or Pi, D4)"] --> HUB["Edge API camera hub<br/>backend/edge_api/camera.py"]
  VIS["Vision publisher (Ahmed)<br/>contract v1, every ~10 s"] -- "zone/1/vision" --> HUB
  HUB -- "MJPEG + X-SPG-Detections<br/>camera token" --> LAN["Phone on the farm Wi-Fi<br/>Live view"]
  HUB -- "zone/1/camera/snapshot (5 min)<br/>zone/1/camera/media (alert)" --> BR["Firebase bridge"]
  BR -- "Firestore bytes" --> FS["zones/1/camera/latest<br/>zones/1/media/{event}"]
  FS --> AWAY["Phone away from the farm<br/>Latest photo"]
```

## On the farm network: live

`GET /zones/1/camera/stream.mjpg` on the edge API (the Pi): a `multipart/x-mixed-replace` stream at about
4 fps, 640 px wide. Every part carries its boxes in an `X-SPG-Detections` header (contract v1 boxes,
`[x, y, w, h]` in frame pixels, with `track_id`), so the **app draws the boxes itself** and the
"boxes" button hides them at once, with no new request. `?overlay=1` burns them into the image instead,
for VLC or a browser. A browser build reads `/camera/frame.jpg` about 3 times a second instead (it cannot
read a stream). The boxes come from the camera's own tracker, or from the latest vision message when it
is fresher than 60 s (scaled to the frame); a stale message gives no boxes rather than wrong ones.

Sources (`python -m edge_api.main --camera ...`):

| `--camera` | What |
|---|---|
| `video:../cv-feasibility/results/video_test/demo_tracking.mp4` | A recorded barn video in a loop, at its own frame rate: the stand-in live stream used before the Pi Camera was fitted. Its frames already have his boxes drawn in; the app's boxes come from his publisher's messages |
| `synthetic` | A drawn pen with the pilot's 5 chicks, which huddle, spread, or keep one still. Exact boxes and track ids |
| `device:0` | A USB camera (UVC), on the Pi or the laptop |
| `url:rtsp://...` or `url:http://laptop:8090/stream.mjpg` | A camera or stream on the machine that runs the vision (D4: the laptop) |
| `url:http://127.0.0.1:8090/raw.mjpg` | The clean CSI feed from `cv-feasibility/scripts/pi_live_watch.py`; that process owns the camera and publishes its boxes over MQTT |

## Raspberry Pi 4 CSI camera and printed-chicken demo

`pi_live_watch.py` captures the CSI camera once through `rpicam-vid`, tracks detections, and can publish
contract-v1 messages. Its raw MJPEG endpoint is loopback-only by default. The edge API reads that feed
and serves it to the app with the standard camera token, so the browser/app does not open the CSI camera
or need a second camera process.

On the Pi, use the same MQTT broker as the edge API. Start the vision process with a model validated
against the printed figures:

```bash
cd ~/chickeye/cv-feasibility
export SPG_VISION_PASSWORD='<vision-user-password>'
python scripts/pi_live_watch.py <model-weights> \
  --mqtt-host 127.0.0.1 --mqtt-user vision --farm-id zaghouan-01 --zone 1 \
  --expected 3 --interval 10
```

In another terminal on the Pi, start the edge API. Its MQTT credentials and API tokens must be set as
for the normal edge deployment. Set `SPG_CAMERA_TOKEN` to a separate token of at least 16 characters.

```bash
cd ~/chickeye/backend
SPG_API_TOKEN='<api-token>' SPG_CAMERA_TOKEN='<camera-token>' \
  ../edge/.venv/bin/python -m edge_api.main --http-host 0.0.0.0 \
  --camera url:http://127.0.0.1:8090/raw.mjpg
```

Set the bridge's `SPG_CAMERA_LAN_URL` to `http://<pi-lan-ip>:8080` and its `SPG_CAMERA_TOKEN` to the
same camera token. Connect the phone to the same Wi-Fi and open the app's Camera tab. Port 8090 is
intentionally bound to loopback; only the token-protected edge API is exposed to the farm network.

The current detector was trained on real broiler-house footage, not 3D-printed models. First inspect
a CSI still with `python scripts/pi_cam_snap_detect.py <model-weights>`. If it misses or adds false
detections, collect and label images of the actual printed figures under the intended camera angle,
lighting, and background, then fine-tune and evaluate on separate held-out images before using the
count in the prototype. The posture/"FLIPPED" overlay is a separate demo heuristic, not a disease
detector.

The phone learns where the edge is from `farms/{farm}/private/edge_lan` (written by the bridge from
`SPG_CAMERA_LAN_URL` and `SPG_CAMERA_TOKEN`), probes `/camera/status` every 5 s with a 2 s timeout, and
switches to **Live** when it answers. The stream stops when the tab is hidden (data and battery).

## Away from the farm: the latest photo

Firebase Spark has **no video streaming**, and Cloud Storage is no longer free for new projects. So the
camera hub sends a **small JPEG** (480 px, quality 60, about 25 to 45 kB, without the boxes) **every 5 minutes**,
plus one at every health alert. The bridge stores it in Firestore as **bytes** (a Blob, a third smaller
than base64) in one document, overwritten: `zones/1/camera/latest`, with the boxes beside it so the app
draws them (and hides them) as on the live view.

**Write cost.** 288 writes a day at 5 min (`cloud.camera_snapshot_min_s: 240` caps it even if the hub sends
more), plus one per alert. The bridge already writes about 1,730 documents a day (Step 7), so the total is
about 2,020, **10 % of the free 20,000**. Storage: about 40 kB for the latest photo. Reads: one per open of
the Camera tab, then only changes (a listener).

**Health alerts.** At each `health_alert` event, the hub publishes the frame with the bird highlighted in red
(640 px) and the **last 10 s at 2 frames per second** (20 frames, 320 px), under 900 kB so that it fits one
Firestore document (`zones/1/media/{event}`, 1 write per alert). The app plays them as a clip with play,
pause and a scrubber, then **Confirm** or **False alarm**. On the farm network it reads them from the edge
at once (`/camera/media/{event}`). The app never names a disease.

## States the app explains

| State | When | What the farmer sees |
|---|---|---|
| Camera offline | No frame for 5 s on the farm network, the edge says `online: false`, or no photo for 15 min away from it | "Camera offline", with "the fan control does not depend on the camera" |
| Not on the farm network | The edge does not answer | The latest photo, and why live is not available |
| Vision stale | No vision message for over 60 s (`behaviour.status == stale`) | Amber banner: the behaviour figures are paused, the fan follows the temperature only |
| Bad image quality | `image_quality.ok == false` (dark, sudden light change) | Amber banner with the reason; the indices are ignored |
| No camera yet | No photo ever received | "No camera photo yet" |

The behaviour panel shows the bird count, activity, huddling, at-walls and panting (with a 6 h trend from
the 5-minute history), and whether **L3 is in shadow** (logged, never moves the fan) or **active**.

## Privacy and security

- **Firestore rules**: `zones/{z}/camera/*`, `zones/{z}/media/*` and `private/edge_lan` are readable by farm
  members only, writable by nobody from the app (`firebase/tests/rules.test.js`).
- **Edge API**: the camera routes need a token. A separate **camera token** (`SPG_CAMERA_TOKEN`, at least 16
  characters, different from the API token) opens the camera routes **only**: never manual commands or
  feedback. It is accepted as `?token=` because an image or video element cannot set a header.
- Nothing is public. On the farm network the stream is plain HTTP inside the WPA2 hotspot or farm Wi-Fi
  (Android allows it through `network_security_config.xml`); TLS on the Pi is a later step.

## Demo mode

The app's **demo farm** (login screen, "Try the demo farm", or the menu) draws the pen itself and plays a
compressed day: the fan fails at 13:00 (alarm, push, an SMS when nobody acknowledges in 2 min), the farmer
acknowledges, the fan turns again at 13:30 and the pen recovers; at 15:10 the camera flags chick #3, which
stays still, with its frame and clip. Nothing is read from or written to the real farm.
