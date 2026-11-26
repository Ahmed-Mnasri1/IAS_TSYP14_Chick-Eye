// Assembles the video from a live run (record_live.mjs): prepares data.json from the logs, renders
// every frame of render/index.html in Chromium (Three.js scene + real app frames + real MQTT ticker),
// pipes them to ffmpeg, then muxes English subtitles (also burned in by the page) as a soft track.
//
//   node tools/video/render.mjs                    full render -> video/simulation_reelle.mp4
//   node tools/video/render.mjs --stills 20,85,92  PNG frames only -> tools/video/work/stills/
//   node tools/video/render.mjs --from 70 --to 100 a part only (preview, -> work/preview.mp4)
import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { chromium } from "playwright";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..", "..");
const live = path.join(here, "work", "live");
const args = Object.fromEntries(process.argv.slice(2).reduce((a, x, i, all) => (x.startsWith("--") ? [...a, [x.slice(2), all[i + 1] && !all[i + 1].startsWith("--") ? all[i + 1] : true]] : a), []));
const story = await import(pathToFileURL(path.join(here, "render", "story.js")).href);

// ------------------------------------------------------------------ 1. data.json from the run's logs
const readJsonl = (f) => fs.readFileSync(path.join(live, f), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const states = readJsonl("states.jsonl");
const mqttRaw = readJsonl("mqtt.jsonl");
const frames = JSON.parse(fs.readFileSync(path.join(live, "app", "frames.json"), "utf8"));
const taps = JSON.parse(fs.readFileSync(path.join(live, "app", "taps.json"), "utf8"));
const sms = JSON.parse(fs.readFileSync(path.join(live, "sms.json"), "utf8"));
const scenario = JSON.parse(fs.readFileSync(path.join(live, "scenario.json"), "utf8"));
const parseIso = (s) => Date.parse(s) / 1000;

// wall -> sim from the world's own log (one point per controller tick), for the app frames and taps
const wallArr = states.map((s) => s.wall), simArr = states.map((s) => s.sim);
function wallToSim(w) {
  if (w <= wallArr[0]) return simArr[0];
  let lo = 0, hi = wallArr.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (wallArr[m] <= w) lo = m; else hi = m - 1; }
  if (lo >= wallArr.length - 1) return simArr[simArr.length - 1];
  const f = (w - wallArr[lo]) / (wallArr[lo + 1] - wallArr[lo]);
  return simArr[lo] + (simArr[lo + 1] - simArr[lo]) * f;
}

const cols = { sim: [], t_house: [], rh_house: [], fan_speed: [], fan_failed: [], heater_on: [], battery_v: [], t_air: [], rh_pct: [],
  fan_pct: [], fan_rpm: [], band_lo: [], band_hi: [], alarms: [] };
const vision = [];
let lastVis = null;
const [FW, FH] = [1296, 972], ROI = [0.1, 0.1, 0.9, 0.9];
for (const s of states) {
  cols.sim.push(s.sim); cols.t_house.push(s.t_house); cols.rh_house.push(s.rh_house); cols.fan_speed.push(s.fan_speed);
  cols.fan_failed.push(s.fan_failed); cols.heater_on.push(s.heater_on); cols.battery_v.push(s.tel_battery_v ?? s.battery_v);
  cols.t_air.push(s.t_air_c); cols.rh_pct.push(s.rh_pct); cols.fan_pct.push(s.fan_pct); cols.fan_rpm.push(s.fan_rpm);
  cols.band_lo.push(s.band_c ? s.band_c[0] : null); cols.band_hi.push(s.band_c ? s.band_c[1] : null); cols.alarms.push(s.alarms || []);
  const v = s.vision;
  if (v && v.detections && v.ts !== lastVis) {
    lastVis = v.ts;
    const [w, h] = v.frame_wh || [FW, FH];
    const pts = v.detections.map((d) => {
      const cx = (d.box[0] + d.box[2] / 2) / w, cy = (d.box[1] + d.box[3] / 2) / h;
      const u = (cx - ROI[0]) / (ROI[2] - ROI[0]) - 0.5, q = (cy - ROI[1]) / (ROI[3] - ROI[1]) - 0.5;
      return [+(u * 0.74).toFixed(4), +(q * 0.54).toFixed(4)];
    });
    vision.push({ sim: parseIso(v.ts), pts });
  }
}

// MQTT: a short, honest text per message (topic + its key fields)
function kindOf(topic) {
  if (topic.endsWith("/telemetry")) return "telemetry";
  if (topic.endsWith("/cmd/agent")) return "cmd_agent";
  if (topic.endsWith("/cmd/manual")) return "cmd_manual";
  if (topic.endsWith("/alarm_ack")) return "alarm_ack";
  if (topic.endsWith("/alarm")) return "alarm";
  if (topic.endsWith("/agent/decision")) return "decision";
  if (topic.endsWith("/vision")) return "vision";
  if (topic.endsWith("/feedback")) return "feedback";
  if (topic.endsWith("/notify")) return "notify";
  if (topic.endsWith("/events")) return "events";
  return "other";
}
const f1 = (x) => (x == null ? "null" : Number(x).toFixed(1));
function textOf(kind, m) {
  switch (kind) {
    case "telemetry": return `t_air_c=${f1(m.t_air_c)} rh=${f1(m.rh_pct)} fan_pct=${f1(m.fan_pct)} rpm=${m.fan_rpm ?? "null"} battery_v=${m.battery_v ?? "null"} mode=${m.mode}${m.active_alarms?.length ? " alarms=" + m.active_alarms.join(",") : ""}`;
    case "cmd_agent": return `fan_pct=${f1(m.fan_pct)} stage=${m.stage ?? ""} ttl_s=${m.ttl_s ?? ""}`;
    case "decision": return `level=${m.level} stage=${m.stage} fan_pct=${f1(m.fan_pct)} reasons=${(m.reasons || []).join(",")}`;
    case "alarm": return `type=${m.type} active=${m.active} "${(m.detail || "").slice(0, 60)}"`;
    case "alarm_ack": return `type=${m.type} user=farmer`;
    case "vision": return `model=${m.model} birds=${m.bird_count} activity=${m.activity ?? "null"}`;
    case "feedback": return `action=${m.action} event=${(m.event_id || "").slice(0, 18)}`;
    case "notify": return `"${(m.title || "").slice(0, 60)}"`;
    case "events": return `${m.type} state=${m.state} priority=${m.priority}`;
    case "cmd_manual": return `mode=${m.mode} fan_pct=${m.fan_pct ?? ""}`;
    default: return "";
  }
}
const short = (topic) => topic.replace(/^farm\/[^/]+\//, "");
const mqtt = mqttRaw.filter((r) => !r.topic.endsWith("/heartbeat") && !r.topic.endsWith("/status") && !r.topic.includes("/camera/"))
  .map((r) => {
    const kind = kindOf(r.topic);
    const sim = kind === "telemetry" || kind === "alarm" || kind === "vision" ? (parseIso(r.msg.ts) || r.sim) : r.sim;
    return { sim, kind, topic: short(r.topic), text: textOf(kind, r.msg), hot: kind === "alarm" || kind === "notify" || (kind === "events" && /critical|high/.test(r.msg.priority || "")) };
  }).sort((a, b) => a.sim - b.sim);

const data = {
  start: parseIso(scenario.start), states: cols, vision, mqtt,
  sms: sms.map((s) => ({ sim: parseIso(s.ts), text: s.text })),
  frames: frames.map((f) => ({ file: f.file, sim: wallToSim(f.wall) })),
  taps: taps.map((t) => ({ sim: wallToSim(t.wall), x: t.x, y: t.y, what: t.what })),
  // weather pushes, from the run's own farm/{id}/notify messages (kind "weather")
  pushes: mqttRaw.filter((r) => r.topic.endsWith("/notify") && r.msg.kind === "weather")
    .map((r) => ({ sim: parseIso(r.msg.ts), title: r.msg.title, body: r.msg.body })),
};
fs.writeFileSync(path.join(here, "work", "data.json"), JSON.stringify(data));
console.log(`data: ${states.length} states, ${vision.length} vision, ${mqtt.length} MQTT, ${sms.length} SMS, ${frames.length} app frames, ${taps.length} taps`);

// ------------------------------------------------------------------ 2. static server
const mounts = [["/three/", path.join(here, "node_modules", "three")], ["/frames/", path.join(live, "app", "frames")],
  ["/fonts/", path.join(root, "app", "assets", "fonts")], ["/assets/", path.join(here, "assets")], ["/render/", path.join(here, "render")]];
const types = { ".js": "text/javascript", ".html": "text/html", ".json": "application/json", ".jpg": "image/jpeg", ".png": "image/png", ".svg": "image/svg+xml", ".ttf": "font/ttf" };
const server = http.createServer((req, res) => {
  const p = decodeURIComponent(new URL(req.url, "http://x").pathname);
  let f = null;
  if (p === "/" || p === "/index.html") f = path.join(here, "render", "index.html");
  else if (p === "/data.json") f = path.join(here, "work", "data.json");
  else for (const [m, dir] of mounts) if (p.startsWith(m)) f = path.join(dir, p.slice(m.length));
  if (!f || !fs.existsSync(f)) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { "Content-Type": types[path.extname(f)] || "application/octet-stream", "Cache-Control": "max-age=3600" });
  fs.createReadStream(f).pipe(res);
}).listen(8096, "127.0.0.1");

// ------------------------------------------------------------------ 3. render
const browser = await chromium.launch({ headless: true, args: ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader"] });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
page.on("console", (m) => { if (m.type() === "error") console.log("page:", m.text()); });
page.on("pageerror", (e) => console.log("page error:", e.message));
await page.goto("http://127.0.0.1:8096/");
await page.waitForFunction(() => window.ready === true, null, { timeout: 120000 });
console.log("renderer:", await page.evaluate(() => { const c = document.createElement("canvas").getContext("webgl2"); const d = c.getExtension("WEBGL_debug_renderer_info"); return d ? c.getParameter(d.UNMASKED_RENDERER_WEBGL) : "?"; }));

const FPS = story.FPS;
if (args.stills) {
  const dir = path.join(here, "work", "stills");
  fs.mkdirSync(dir, { recursive: true });
  const wanted = String(args.stills).split(",").map(Number).sort((a, b) => a - b);
  for (const t of wanted) {
    for (let k = 45; k >= 0; k--) await page.evaluate((x) => window.renderAt(x), t - k / FPS);   // warm-up: smoothed things settle
    const f = path.join(dir, `still_${String(t).replace(".", "_")}s.png`);
    await page.screenshot({ path: f });
    console.log("still", f);
  }
} else {
  const from = Number(args.from ?? 0), to = Number(args.to ?? story.DURATION);
  const out = args.from || args.to ? path.join(here, "work", "preview.mp4") : path.join(root, "video", "simulation_reelle.mp4");
  const silent = path.join(here, "work", "video_noaudio.mp4");
  const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(FPS), "-c:v", "mjpeg", "-i", "-",
    "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", silent], { stdio: ["pipe", "inherit", "inherit"] });
  const n = Math.round((to - from) * FPS);
  const t0 = Date.now();
  for (let k = -30; k < n; k++) {
    const t = from + k / FPS;
    await page.evaluate((x) => window.renderAt(x), Math.max(0, t));
    if (k < 0) continue;
    const buf = await page.screenshot({ type: "jpeg", quality: 93 });
    if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once("drain", r));
    if (k % 150 === 0) console.log(`  ${(k / FPS).toFixed(0)} s / ${(n / FPS).toFixed(0)} s  (${((Date.now() - t0) / 1000).toFixed(0)} s)`);
  }
  ff.stdin.end();
  await new Promise((r) => ff.on("close", r));

  // subtitles: the same lines as the page, as a soft English track too
  fs.mkdirSync(path.join(root, "video"), { recursive: true });
  const srt = path.join(root, "video", "simulation_reelle.en.srt");
  const ts = (s) => { const ms = Math.round(s * 1000); const p = (x, n = 2) => String(x).padStart(n, "0"); return `${p(Math.floor(ms / 3600000))}:${p(Math.floor(ms / 60000) % 60)}:${p(Math.floor(ms / 1000) % 60)},${p(ms % 1000, 3)}`; };
  const subs = story.SUBTITLES.filter(([a, b]) => b > from && a < to);
  fs.writeFileSync(srt, subs.map(([a, b, x], i) => `${i + 1}\n${ts(Math.max(0, a - from))} --> ${ts(Math.min(to, b) - from)}\n${x}\n`).join("\n"));
  await new Promise((resolve, reject) => {
    const p = spawn("ffmpeg", ["-y", "-loglevel", "error", "-i", silent, "-i", srt, "-c:v", "copy", "-c:s", "mov_text",
      "-metadata:s:s:0", "language=eng", "-metadata", "title=Smart Poultry Guardian - prototype run (real software, simulated hardware)", "-movflags", "+faststart", out], { stdio: "inherit" });
    p.on("close", (c) => (c === 0 ? resolve() : reject(new Error(`ffmpeg mux ${c}`))));
  });
  console.log(`video: ${out} (${(fs.statSync(out).size / 1e6).toFixed(1)} MB) in ${((Date.now() - t0) / 1000).toFixed(0)} s`);
}
await browser.close();
server.close();
