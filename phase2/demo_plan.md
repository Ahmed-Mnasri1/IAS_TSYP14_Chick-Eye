# Live demo plan: Phase 2 pitch (5 December 2026)

**Slot:** slides 7 and 8, from **3:30 to 5:35** of the 7-minute pitch (2 min 05 s: the fan failure, then the
Assistant). No demo during Q&A.
**What runs:** the real Flutter app in **demo mode** ("Try the demo farm"). It plays a simulated day of
the pilot pen at 2 min of farm time per second, computed on the phone. No real data, no account, and no network
needed once the app is installed. The app shows its own banner: *"Demo: a simulated day, 2 min per second. No real data."*
**The physical bench is not ready** (Gate 1 not done), so it is not part of the demo. It is an optional extra only if
it is wired and tested before 5 December (see the end of this file).

Roles: **one of us holds the phone and taps, the other talks.** The phone screen is mirrored to the projector.

## Timeline of the demo farm (so the taps land on time)

Demo mode starts at **12:30 farm time** and runs at **×120** (1 real second = 2 farm minutes).

| Real time after "Try the demo farm" | Farm time | What happens in the app |
|---|---|---|
| 0 s | 12:30 | Live tab: felt temperature in the band, fan running |
| ≈ 15 s | 13:00 | the fan breaks: tachometer 0 rpm; 20 s later (farm) the **fan_stopped** alarm, critical |
| ≈ 16 s | 13:02:25 | if nobody has acknowledged: "SMS sent to 3 numbers" in the alert's timeline |
| ≈ 30 s | 13:30 | fan repaired, it restarts; the pen recovers |
| ≈ 50 s | 15:10 | camera health alert: one chick that does not move (Camera tab, red box + clip) |
| always | — | Live tab: tomorrow's weather card (cold night, advice only) |

## Script (2 min 05 s)

| Clock | Phone | Voice |
|---|---|---|
| 3:30 | Sign-in screen on the projector. Tap **Try the demo farm**. | "This is our real app, in demo mode: a simulated day of our pilot pen, two minutes per second. No real data, and it says so at the top." |
| 3:40 | Stay on **Live**. Point at the felt-temperature dial. | "Felt temperature, in the band for the chicks' age. The fan is running." |
| 3:45 | Wait. At ≈ 13:00 the fan card turns red, 0 rpm. | "One o'clock: the fan breaks. The ESP32 sees it on the tachometer: zero rpm while it asks for the fan." |
| 3:55 | Tap the red **Alarm: Fan stopped** banner (or the **Alerts** tab). | "Critical alert, pushed to the farmer within seconds. Without an acknowledgement, the ESP32 texts everyone at once through a phone, even with no internet." |
| 4:10 | Open **Timeline** on the alert: show "SMS sent to 3 numbers". Back, tap **Acknowledge**. | "Here, the SMS went out at 13:02. The farmer acknowledges: the reminders stop." |
| 4:30 | **Control** tab. Tap **Why?**. Hold the sheet for 5 s. | "Every fan decision has a Why: one sentence built from the agent's own data. It never changes the control; it explains it." |
| 4:50 | Close the sheet. **Live** tab: fan back ≈ 13:30. Scroll to the **weather card**. | "Fan repaired at half past one, the pen recovers. And tomorrow's forecast: a cold night, so the farmer gets a warning at 6 pm. Advice only." |
| 5:05 | **Camera** tab when the health alert shows (≈ 15:10): red box on the chick. | "Our vision module: one chick that has not moved for twelve minutes gets a red box and a clip." |
| 5:15 | Slide 8. Menu ⋮ → **العربية** (the whole app turns Arabic). **المساعد** (Assistant) tab → **ماذا أفعل الآن؟** → tap the speaker. | "The Assistant: preset questions, answered only from the farm's data. 'What should I do now?' gives fixed steps per alarm, written in our config, and the phone reads them in Arabic. It is read only: it never moves the fan." |
| 5:30 | Hand back to the slides. | "Everything you saw is simulated, and our report says so. Next: the real pen." |

If a step comes early or late, skip it. **Never wait more than 5 s for an event on stage.** The Why?, weather and
Assistant steps work at any time, so they can fill a gap. The Assistant answers about whatever is open at that moment
(by 5:15 usually the chick health alert; "All is well" if nothing is open): read what it shows, never promise a screen.

## Before the pitch (checklist)

- [ ] Release APK installed on **two phones** (the main one and a spare), both charged above 80 %, Do Not Disturb on,
      screen timeout set to 10 min, font size normal, **English** language.
- [ ] Arabic text-to-speech voice installed on both phones (Settings → text-to-speech → Google, download Arabic);
      the Assistant's speaker button tried once in Arabic; phone volume up and its sound reaching the room.
- [ ] Demo tried end to end on each phone the morning of 5 December.
- [ ] Screen mirroring tested on the room's projector (USB-C to HDMI adapter, plus `scrcpy` on the laptop over USB as a
      second route). **No Wi-Fi is needed** for demo mode.
- [ ] The backup video on the laptop **and** on a USB stick: `simulation_reelle_share.mp4` (42.9 MB, 3:00, English
      subtitles burned in) with `simulation_reelle.en.srt`. Opened once in the player, paused at **1:18**.
- [ ] `pitch_phase2.pptx` on the laptop and the USB stick, with a PDF export as a last resort.

## Backup plans

| Problem | What we do | Time lost |
|---|---|---|
| Mirroring fails (no adapter, projector refuses) | Switch to the laptop and play the **backup video from 1:18 to 2:24**: fan failure, alarm, SMS, acknowledgement, Camera tab with our vision module's detections on recorded footage | ≈ 10 s |
| The phone crashes or the app freezes | Spare phone, same steps; if it takes longer than 10 s, use the video | ≈ 10 s |
| Wi-Fi in the room is down | Nothing changes: demo mode needs no network. (The video is a local file.) | 0 |
| No Arabic voice on the phone (the app says so) | Read the Arabic steps aloud ourselves; the Assistant slide has the screenshots | ≈ 5 s |
| Everything fails (laptop too) | Slides 7 and 8 have screenshots of the demo and the Assistant; the speaker tells the story from them, then goes on with slide 9 | 0 |

The backup video is a recorded live run of our own software: the simulator, the edge runtime on Mosquitto, the bridge
on the Firebase emulator and the real app. Its overlays label the hardware as simulated and the weather forecast as
simulated.

## Optional: the physical bench (only if Gate 1 passes before 5 December)

Only if the ESP32, fan, probes and battery are wired **and** the Gate 1 tests in `docs/bench_gate1.md` passed. Then,
after the app demo and only if time allows (≤ 30 s, within 5:35):

1. Hold the fan blades (or unplug the tachometer) → the ESP32 raises **fan_stopped** within about 20 s.
2. The alert reaches the phone; acknowledge it.

Otherwise, do not bring the bench on stage: a half-wired board is a risk with no gain.
