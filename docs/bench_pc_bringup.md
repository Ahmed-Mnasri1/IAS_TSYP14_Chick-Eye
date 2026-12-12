# Bench bring-up with the PC as the edge box

For the first bench, before the Raspberry Pi: the ESP32 on the PC's USB port, the edge runtime on the
PC, SMS through an Android phone. The commands are for PowerShell, from the repository root
(where you cloned the repository). Pins: `firmware/README.md`. Wiring: `docs/wiring/guide.md`.
Gate 1 itself: `docs/bench_gate1.md`.

## 1. The phone as SMS gateway (D10, the default SMS backend)

App: **SMS Gateway for Android** (open source, by capcom6; https://sms-gate.app, also on Google Play
and as an APK on https://github.com/capcom6/android-sms-gateway/releases). The phone needs a SIM
that can send SMS.

1. Install it and grant the SMS permission.
2. Settings → Local Server: keep port **8080**, and note or set the **username** and **password**.
3. Home screen: switch **Local Server** on, then tap **Offline** so that it shows **Online**.
4. Android battery settings for the app: no restrictions, autostart on (on Xiaomi both are needed,
   as for the farm app), so the server keeps running with the screen off.
5. Turn on the phone's **Wi-Fi hotspot** with a WPA2 password (8 to 63 characters). Leave mobile
   data on or off: SMS do not need it.
6. Check it from the PC, joined to that hotspot (the phone's address on its own hotspot is the PC's
   default gateway, `ipconfig`):
   ```powershell
   curl.exe http://<phone ip>:8080/health
   curl.exe -u <username>:<password> -H "Content-Type: application/json" `
     -d '{\"textMessage\":{\"text\":\"SPG test\"},\"phoneNumbers\":[\"+216XXXXXXXX\"]}' `
     http://<phone ip>:8080/message
   ```
   `/health` answers `"status":"pass"`, and the test SMS arrives. If the PC cannot reach the phone
   through the hotspot, the ESP32 will not either: set `host` below to the address the app shows.
7. Copy `config/secrets.local.example.yaml` to `config/secrets.local.yaml` (git-ignored) and fill in
   the real numbers and the hotspot name, its password, the app's username and password. The backend
   is `phone_gateway` by default (`config/safety.yaml` `sms.backend`). `host: auto` means "the phone
   that shares the hotspot".

The ESP32 checks the phone every 30 s. If it cannot reach it for 60 s (hotspot off, app stopped,
wrong password), the controller raises **sms_unavailable**: the app gets a push, the fan control
goes on. A SIM800L stays a later option in the code only (`backend: sim800l`, build `esp32dev_sim800l`);
it is not bought or wired for the pilot.

## 2. When the parts arrive: one bench sketch per part, in this order

Flash one sketch, watch it, close the monitor (Ctrl+C), go to the next. `COM5` stands for the ESP32's
port: `edge\.venv\Scripts\pio device list` shows it.
```powershell
edge\.venv\Scripts\pio run -d firmware\tests_bench -e <sketch> -t upload --upload-port COM5
edge\.venv\Scripts\pio device monitor -b 115200 -p COM5
```

The parts are those of `docs/hardware/` (battery pilot); wiring and the electrical warnings in `docs/wiring/guide.md`.

| # | Part | Sketch | Pass |
|---|---|---|---|
| 1 | SHT31 | `i2c_scan`, then `sht31` | 0x44 answers and reads plausibly |
| 2 | DHT22 | `dht22` | Within 2 °C of the SHT31, under 5 % failed reads |
| 3 | Battery divider | `battery` | Voltage within 0.1 V of a multimeter on P+ / P− |
| 4 | Fan (NPN stage) | `fan_pwm` | Speed follows the PWM steps. Faster at low % means no inversion: `-DSPG_HW_FAN_PWM_INVERTED=0` |
| 5 | Tachometer | `tach` | rpm at 20, 50, 100 % and 0 %. Divide rpm by PWM %: if far from 30, set `fan_monitor.rpm_per_pct` in `config/safety.yaml` |
| 6 | Phone gateway | section 1, step 6 | Test SMS received |

Optional parts only (`esp32dev_full`): `ds18b20`, `relay`, `mains`.

## 3. Flash the real firmware

```powershell
edge\.venv\Scripts\python edge\tools\export_firmware_config.py
```
It must print `wrote ...spg_secrets_local.h (N recipients, phone_gateway)`. Run it again after any
change to `config/*.yaml` or `config/secrets.local.yaml`.
```powershell
cd firmware
..\edge\.venv\Scripts\pio run -e esp32dev -t upload --upload-port COM5
..\edge\.venv\Scripts\pio device monitor -b 115200 -p COM5
```
At boot it prints `SMS: phone gateway, N recipient(s)`, then one frame (`{...}*XXXX`) per telemetry
period (10 s). With no edge yet: mode FALLBACK, fan at minimum ventilation, and after 90 s an
`edge_silent` alarm **with a real SMS to every recipient**: normal, but on the bench list only your
own number in `config/secrets.local.yaml` (export and flash again before the pilot). Close the
monitor (Ctrl+C) before step 4: only one program can hold the port.

## 4. The PC as the edge box, over the USB cable

The Mosquitto Windows service keeps port 1883. The bench broker runs on **1884** with the project's
users and ACLs (`edge/mosquitto/bench_pc.conf`).

Once: create the users (the file is git-ignored; choose the passwords):
```powershell
cd edge\mosquitto
& "C:\Program Files\Mosquitto\mosquitto_passwd.exe" -c -b passwd edge <edge pw>
& "C:\Program Files\Mosquitto\mosquitto_passwd.exe" -b passwd esp32-z1 <esp32 pw>
& "C:\Program Files\Mosquitto\mosquitto_passwd.exe" -b passwd bridge <bridge pw>
```
Then one PowerShell window each:
```powershell
# 1. broker
cd edge\mosquitto; & "C:\Program Files\Mosquitto\mosquitto.exe" -c bench_pc.conf -v
# 2. serial <-> MQTT link, speaking for the ESP32
cd edge; .venv\Scripts\python -m spg.runtime.serial_link --port COM5 --mqtt-port 1884 --password <esp32 pw>
# 3. edge runtime (agent, monitor, events, heartbeat), on the wall clock
cd edge; .venv\Scripts\python -m spg.runtime.edge_main --port 1884 --password <edge pw>
# 4. optional: the app sees the bench through the real Firebase project
cd backend; ..\edge\.venv\Scripts\python -m bridge.main --port 1884 --password <bridge pw> --key ..\secrets\firebase-key.json
```
Opening the port may reboot the ESP32 once (the USB chip's reset lines): it boots back to minimum
ventilation, which is fine. Within a minute the mode goes FALLBACK → AUTO (two good agent commands)
and `edge_silent` clears. To watch the traffic:
```powershell
& "C:\Program Files\Mosquitto\mosquitto_sub.exe" -p 1884 -u edge -P <edge pw> -t "farm/#" -v
```
Stop the link (Ctrl+C in window 2) to rehearse Gate 1 test 5: FALLBACK after 120 s, SMS after 90 s.

## 5. Gate 1

Run the tests of `docs/bench_gate1.md` in order, with the stack of section 4, and fill in its tables.
The PC stands in for the Pi: "Pi unplugged" (test 5) is "stop `serial_link`" (unplugging the USB
cable would also cut the ESP32's power if nothing else feeds it). Test 9 calibrates the minimum
ventilation in the empty pen.
