// The video's script: which simulated moment each second of video shows, the scenario cards, the
// English subtitles, the camera shots and the part callouts. Times: video seconds. Farm times: local
// (Africa/Tunis, UTC+1) on the run's day, "HH:MM[:SS]".

export const FPS = 30;
export const DURATION = 180;

// video second -> farm time (piecewise linear). Between two keys the farm clock runs at a constant speed.
export const TIMELINE = [
  [0, "07:00:00"],
  [6, "07:00:00"],          // title card: frozen
  [28, "07:05:00"],         // tour of the parts while the app signs in
  [38, "07:09:00"],         // architecture
  [46, "11:00:00"],         // 1. normal morning
  [58, "13:22:00"],         // 2. hot afternoon: the fan steps up
  [74, "13:28:40"],         //    fan to 60 % (13:23:55), Control tab, "Why?" (13:25:20 - 13:27:40)
  [78, "13:59:20"],         //    fast to the failure
  [94, "14:02:00"],         // 3. fan failure (fan_stopped 14:00:20)
  [105, "14:03:15"],        // 4. no answer: SMS 14:02:20
  [124, "14:09:30"],        // 5a. acknowledgement 14:03:20, camera tab 14:05 - 14:09
  [142, "14:24:00"],        // 5b. repair 14:15, Arabic, back to normal
  [148, "17:43:00"],        //    fast to the evening
  [160, "17:49:30"],        // 6. battery low 17:44:30
  [163, "17:59:20"],        // 7. weather card on Live (fully in view from about 17:59:30)
  [169.75, "18:00:00"],     //    the weather push at 18:00
  [175, "18:00:30"],
  [180, "18:00:30"],        // end card
];

export const CARDS = [
  { n: 1, from: 38, to: 46, title: "Normal morning", text: "Temperature in the band, fan at its minimum" },
  { n: 2, from: 46, to: 78, title: "Hot afternoon", text: "The fan steps up; \"Why?\" explains each step" },
  { n: 3, from: 78, to: 94, title: "Fan failure", text: "fan_stopped alarm, alert in the app" },
  { n: 4, from: 94, to: 105, title: "No answer", text: "SMS through the gateway phone (simulated)" },
  { n: 5, from: 105, to: 142, title: "Acknowledge and repair", text: "The farmer acknowledges; repair; back to normal" },
  { n: 6, from: 142, to: 160, title: "Battery low", text: "Alert at 11.1 V" },
  { n: 7, from: 160, to: 175, title: "Weather warning", text: "Cold night tomorrow: push at 18:00" },
];

export const SUBTITLES = [
  [6.5, 11, "Our pilot pen: 80 × 60 cm, five 10-day-old chicks, a heat lamp on its own thermostat."],
  [11.2, 15, "Two probes at chick height: SHT31 and DHT22."],
  [15.2, 19.5, "The 12 V PWM fan, our only actuator, behind a 3 A fuse."],
  [19.7, 24, "The ESP32 runs the safety loop; the Raspberry Pi runs the agent, MQTT and the database."],
  [24.2, 28, "A camera above the flock; a phone as SMS gateway."],
  [38.5, 45.5, "Morning: the temperature stays in the band for the chicks' age, the fan at its 20 % minimum."],
  [46.5, 52, "In the afternoon the air warms up."],
  [52, 57.5, "The L1 agent raises the fan step by step."],
  [58.5, 64, "13:24: the fan has just gone up to 60 %. The farmer opens the Control tab."],
  [64.5, 69, "\"Why?\" gives the reason in one sentence, from the agent's own decision."],
  [69, 73.5, "Why 60 %? The agent holds this step while the felt temperature stays in the band."],
  [78.5, 84, "14:00: the fan breaks. The tachometer reads nothing."],
  [84, 89, "20 s later, the ESP32 raises the fan_stopped alarm."],
  [89, 93.5, "The critical alert reaches the app."],
  [94.5, 99.5, "No acknowledgement after 2 minutes…"],
  [99.5, 104.5, "… so the ESP32 sends an SMS through the gateway phone. Simulated here: no real SMS."],
  [105.5, 110, "The farmer acknowledges: the SMS reminders stop."],
  [110.5, 118, "Camera tab: Ahmed's real detections (YOLO11n + ByteTrack) on a recorded broiler house."],
  [118.5, 123.5, "In the pen (simulated), the chicks spread out: it is hot."],
  [124.5, 130.5, "The alarm stays on while the fan is stopped."],
  [131, 135.5, "14:15: the fan is repaired, it restarts, the alarm clears."],
  [135.5, 141.5, "The app also runs in Arabic, for the farmers."],
  [142.5, 151.5, "In the evening, the 3S Li-ion pack runs down…"],
  [152, 157, "17:45: 11.1 V. The ESP32 raises battery_low, well before the BMS cuts off."],
  [157, 160, "The farmer is warned in time to recharge the pack."],
  [160.5, 166, "Live tab: tomorrow's forecast, a cold night. Forecast simulated for this video."],
  [166, 169.7, "On the farm the edge reads Open-Meteo every 3 h. Advice only: the fan control ignores it."],
  [169.8, 175, "18:00: the warning is pushed to the farmer the evening before, once."],
];

// Camera shots: [from, to, camera position, look-at]. A shot slowly orbits its target; the camera moves
// to the next shot in its first 1.6 s.
const W = [1.55, 1.05, 1.55], WT = [0.12, 0.12, 0];
export const SHOTS = [
  [0, 6, [1.9, 1.3, 1.9], WT],
  [6, 11, [0.9, 0.95, 1.4], [-0.05, 0.12, 0.0]],         // pen, feeder, drinker, heat lamp
  [11, 15, [0.12, 0.36, 0.72], [0.03, 0.07, -0.28]],     // SHT31, DHT22 on the back wall
  [15, 19.5, [1.2, 0.5, 0.6], [0.6, 0.16, -0.04]],       // fan, fuse, buck
  [19.5, 24, [1.42, 0.48, 0.78], [0.78, 0.05, 0.06]],    // ESP32, pack, Pi, power bank, USB
  [24, 28, [1.25, 1.35, 2.05], [0.25, 0.5, 0.0]],        // camera above, phone gateway
  [28, 38, W, WT],
  [38, 46, [1.5, 1.1, 1.5], WT],
  [46, 58, [1.1, 0.85, 1.5], [0.05, 0.12, 0.0]],
  [58, 78, [1.25, 0.6, 0.85], [0.42, 0.22, 0.0]],        // fan at 60 %, "Why?"
  [78, 94, [1.15, 0.5, 0.6], [0.42, 0.26, 0.0]],         // fan close-up
  [94, 105, [1.75, 0.6, 0.95], [0.86, 0.08, 0.06]],      // ESP32 -> phone gateway
  [105, 118, [0.9, 0.95, 1.3], [0.0, 0.1, 0.0]],
  [118, 124, [-0.35, 0.8, 0.85], [-0.05, 0.06, 0.0]],    // chicks
  [124, 135, [1.15, 0.5, 0.6], [0.42, 0.26, 0.0]],       // fan restarts
  [135, 142, [1.55, 1.05, 1.5], WT],
  [142, 160, [1.25, 0.38, 0.45], [0.72, 0.05, -0.08]],   // battery
  [160, 175, [1.6, 1.15, 1.6], WT],                      // evening, weather warning
  [175, 180, [1.9, 1.3, 1.9], WT],
];

// Part callouts (name + one-line role) and when each is shown.
export const PARTS = {
  pen: ["Pen 80 × 60 cm", "Plywood, wire mesh, wood-shaving litter; 5 chicks"],
  feeder: ["Feeder and drinker", "The chicks' feed and water"],
  lamp: ["Heat lamp + thermostat", "The farm's heating, outside our system"],
  sht31: ["SHT31", "Main T/RH probe (s1), I²C, at chick height"],
  dht22: ["DHT22", "Second probe (s2): spots a faulty probe"],
  fan: ["12 V PWM fan, 4 wires", "The only actuator; its tachometer proves it turns"],
  esp32: ["ESP32-DevKitC V4", "Safety loop: fan, alarms, SMS; runs on its own"],
  buck: ["Buck converter 12 → 5 V", "Powers the ESP32 from the pack"],
  fuse: ["3 A fuse", "Protects the fan wires"],
  battery: ["3S Li-ion pack + BMS", "12 V; the ESP32 measures it (47 k / 10 k divider)"],
  pi: ["Raspberry Pi 4", "L1 agent, MQTT broker, SQLite, Firebase bridge"],
  powerbank: ["5 V / 3 A power bank", "The Pi's own supply"],
  usb: ["USB cable", "Serial link ESP32 ↔ Raspberry Pi"],
  camera: ["Camera (≈ 1 m up)", "Watches the flock for chick detection"],
  phone: ["SMS gateway phone", "SMSGate local server; no GSM module"],
};

export const CALLOUTS = [
  [6.6, 11, ["pen", "feeder", "lamp"]],
  [12, 15, ["sht31", "dht22"]],
  [16.2, 19.5, ["fan", "fuse", "buck"]],
  [20.7, 24, ["esp32", "battery", "pi", "powerbank", "usb"]],
  [25.2, 28, ["camera", "phone"]],
  [59.5, 73.5, ["fan"]],
  [79, 93.5, ["fan"]],
  [95, 104.5, ["esp32", "phone"]],
  [131, 135.5, ["fan"]],
  [148.5, 159.5, ["battery"]],
];

export const ARCH = { from: 28, to: 38 };
export const TITLE = { from: 0, to: 6 };
export const OUTRO = { from: 175, to: 180 };
// The SMS gateway phone's callout turns red while the SMS is news (video seconds).
export const SMS_ALERT_UNTIL = 105;
