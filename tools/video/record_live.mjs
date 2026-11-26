// Live run for the video: starts Mosquitto, the Firebase emulators (Firestore + Auth), the edge runtime,
// the edge API (SQLite + camera on Ahmed's recording), the paced simulated world + real bridge
// (live_run.py), serves the app's web build, and records the REAL app in Chromium at phone size with
// Playwright (CDP screencast, one JPEG per change, each tagged with the farm's simulated time).
//
//   node tools/video/record_live.mjs          (from the repo root; needs `npm install` in tools/video)
//
// Output: tools/video/work/live/{mqtt,states,app_commands}.jsonl, sms.json, app/frames/*.jpg, app/frames.json,
// app/taps.json. Nothing here touches the real Firebase project: the emulator project is demo-spg.
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..", "..");
const work = path.join(here, "work");
const out = path.join(work, "live");
const web = path.join(work, "web");
const py = path.join(root, "edge", ".venv", "Scripts", "python.exe");
const MQTT_PORT = 1886, WEB_PORT = 8097, API_PORT = 8090, RIG_PORT = 8098;
const PW = "video-run-" + Math.random().toString(36).slice(2, 10);   // throw-away, this run only
const MOSQ_DIR = process.env.MOSQUITTO_DIR || "C:\\Program Files\\mosquitto";
const PHONE = { width: 392, height: 850, scale: 2 };

if (!fs.existsSync(path.join(web, "index.html"))) {
  console.error("Build the app first: see tools/video/README.md (flutter build web ... -o tools/video/work/web)");
  process.exit(2);
}
fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(path.join(out, "app", "frames"), { recursive: true });

const procs = [];
function start(name, cmd, args, opts = {}) {
  const p = spawn(cmd, args, { stdio: ["ignore", "pipe", "pipe"], ...opts });
  const log = fs.createWriteStream(path.join(out, `${name}.log`));
  p.stdout.pipe(log); p.stderr.pipe(log);
  procs.push(p);
  return p;
}
function waitFor(p, text, ms = 120000) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(`timeout waiting for "${text}"`)), ms);
    const on = (d) => { if (d.toString().includes(text)) { clearTimeout(timer); resolve(); } };
    p.stdout.on("data", on); p.stderr.on("data", on);
    p.on("exit", (c) => { clearTimeout(timer); reject(new Error(`exited with ${c} before "${text}"`)); });
  });
}
function stopAll() {
  for (const p of procs.reverse()) {
    try { spawnSync("taskkill", ["/pid", String(p.pid), "/T", "/F"]); } catch { /* gone */ }
  }
}
process.on("SIGINT", () => { stopAll(); process.exit(130); });
process.on("uncaughtException", (e) => { console.error(e); stopAll(); process.exit(1); });
process.on("unhandledRejection", (e) => { console.error(e); stopAll(); process.exit(1); });

// 1. Mosquitto with the repo's ACL and throw-away users
const mq = path.join(out, "mosquitto");
fs.mkdirSync(mq, { recursive: true });
fs.copyFileSync(path.join(root, "edge", "mosquitto", "acl"), path.join(mq, "acl"));
const pwFile = path.join(mq, "passwd");
for (const [i, u] of ["edge", "esp32-z1", "vision", "bridge", "sim"].entries()) {
  const r = spawnSync(path.join(MOSQ_DIR, "mosquitto_passwd.exe"), [...(i === 0 ? ["-c"] : []), "-b", pwFile, u, PW]);
  if (r.status !== 0) throw new Error(`mosquitto_passwd: ${r.stderr}`);
}
fs.writeFileSync(path.join(mq, "mosquitto.conf"),
  `listener ${MQTT_PORT} 127.0.0.1\nallow_anonymous false\npassword_file passwd\nacl_file acl\npersistence false\n`);
const broker = start("mosquitto", path.join(MOSQ_DIR, "mosquitto.exe"), ["-c", "mosquitto.conf", "-v"], { cwd: mq });
await waitFor(broker, "running");

// 2. Firebase emulators
const emu = start("emulators", "npx", ["firebase", "emulators:start", "--only", "firestore,auth", "--project", "demo-spg"],
  { cwd: path.join(root, "firebase"), shell: true });
await waitFor(emu, "All emulators ready", 180000);
const env = { ...process.env, FIRESTORE_EMULATOR_HOST: "127.0.0.1:8085", FIREBASE_AUTH_EMULATOR_HOST: "127.0.0.1:9099",
  PYTHONUNBUFFERED: "1" };

// 3. Edge runtime (agent L1, monitor, events) on the simulated clock
start("edge", py, ["-m", "spg.runtime.edge_main", "--sim-clock", "--port", String(MQTT_PORT), "--password", PW],
  { cwd: path.join(root, "edge"), env });

// 4. Edge API: SQLite log + camera hub on Ahmed's recording (his detections are drawn in its frames).
//    edge_api_farm_clock.py = edge_api.main with the vision age judged on the farm's clock (see that file).
const camToken = "cam-" + PW + "-xxxxxxxx";
const apiEnv = { ...env, SPG_API_TOKEN: "api-" + PW + "-xxxxxxxx", SPG_CAMERA_TOKEN: camToken };
const api = start("edge_api", py, [path.join(here, "edge_api_farm_clock.py"), "--db", path.join(out, "edge.sqlite"), "--mqtt-port", String(MQTT_PORT),
  "--edge-password", PW, "--bridge-password", PW, "--http-port", String(API_PORT),
  "--camera", "video:" + path.join(root, "cv-feasibility", "results", "video_test", "demo_tracking.mp4"),
  "--cors", `http://127.0.0.1:${WEB_PORT}`, "--farm-clock-url", `http://127.0.0.1:${RIG_PORT}/status`],
  { cwd: path.join(root, "backend"), env: apiEnv });
await waitFor(api, "Uvicorn running", 60000);

// 5. The app's web build
const types = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
  ".wasm": "application/wasm", ".png": "image/png", ".ttf": "font/ttf", ".otf": "font/otf", ".css": "text/css",
  ".frag": "text/plain", ".bin": "application/octet-stream", ".ico": "image/x-icon" };
const server = http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, "http://x").pathname);
  if (p.endsWith("/")) p += "index.html";
  const f = path.join(web, p);
  if (!f.startsWith(web) || !fs.existsSync(f)) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { "Content-Type": types[path.extname(f)] || "application/octet-stream" });
  fs.createReadStream(f).pipe(res);
}).listen(WEB_PORT, "127.0.0.1");

// 6. The farm: paced world + bridge + recorder
const rig = start("live_run", py, [path.join(here, "live_run.py"), path.join(here, "scenario_video.yaml"),
  "--out", out, "--mqtt-port", String(MQTT_PORT), "--password", PW, "--http-port", String(RIG_PORT),
  "--camera-lan-url", `http://127.0.0.1:${API_PORT}`, "--start-delay", "35"], { cwd: root, env: { ...apiEnv } });
await waitFor(rig, "LIVE READY", 60000);
console.log("farm ready; starting the browser");

// ------------------------------------------------------------------ the app
let sim = null;                // latest {sim, wall} from the rig
let done = false;
async function poll() {
  try {
    const r = await fetch(`http://127.0.0.1:${RIG_PORT}/status`);
    const s = await r.json();
    sim = { sim: s.sim, wall: Date.now() / 1000 };
    done = s.done;
  } catch { /* rig gone */ done = true; }
}
await poll();

const browser = await chromium.launch({ headless: true, args: ["--force-color-profile=srgb", "--hide-scrollbars"] });
const ctx = await browser.newContext({ viewport: { width: PHONE.width, height: PHONE.height }, deviceScaleFactor: PHONE.scale,
  isMobile: true, hasTouch: true, locale: "en-US", timezoneId: "Africa/Tunis", colorScheme: "light" });
const page = await ctx.newPage();
await page.clock.setFixedTime(sim.sim * 1000);
const clockTimer = setInterval(async () => {
  await poll();
  if (sim) await page.clock.setFixedTime(sim.sim * 1000).catch(() => {});
}, 200);

const frames = [];
const taps = [];
const cdp = await ctx.newCDPSession(page);
let n = 0;
cdp.on("Page.screencastFrame", async (f) => {
  const file = `f${String(n++).padStart(6, "0")}.jpg`;
  fs.writeFileSync(path.join(out, "app", "frames", file), Buffer.from(f.data, "base64"));
  frames.push({ file, wall: Date.now() / 1000, sim: sim ? sim.sim : null });
  await cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }).catch(() => {});
});

// The Firebase SDK's "emulator mode" notice would cover the navigation bar (the panel's caption says emulator).
await page.addInitScript(() => {
  const css = ".firebase-emulator-warning{display:none!important}";
  const add = () => { const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st); };
  if (document.head) add(); else document.addEventListener("DOMContentLoaded", add);
});
page.on("console", (m) => fs.appendFileSync(path.join(out, "browser_console.log"), `${m.type()} ${m.text()}\n`));
await page.goto(`http://127.0.0.1:${WEB_PORT}/`);
await cdp.send("Page.startScreencast", { format: "jpeg", quality: 88, maxWidth: PHONE.width * PHONE.scale,
  maxHeight: PHONE.height * PHONE.scale, everyNthFrame: 1 });

// Flutter draws on a canvas: its accessibility tree gives Playwright the buttons by their labels.
await page.waitForSelector("flt-semantics-placeholder", { state: "attached", timeout: 60000 });
await page.evaluate(() => document.querySelector("flt-semantics-placeholder").click());
await page.waitForTimeout(800);

const simNow = () => sim.sim;
const at = (hhmm) => {                  // local time (Africa/Tunis = UTC+1) on the run's day -> epoch s
  const d = new Date(sim0 * 1000);
  const [h, m, s = 0] = hhmm.split(":").map(Number);
  return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), h - 1, m, s) / 1000;
};
const sim0 = sim.sim;
async function until(t) { while (!done && simNow() < t) await page.waitForTimeout(100); }
async function tap(locator, what) {
  const box = await locator.boundingBox();
  if (!box) throw new Error(`no box for ${what}`);
  const x = box.x + box.width / 2, y = box.y + box.height / 2;
  await tapAt(x, y, what);
}
async function tapAt(x, y, what) {
  taps.push({ wall: Date.now() / 1000, sim: simNow(), x, y, what });
  await page.touchscreen.tap(x, y);          // a touch, as on the phone (a mouse click shows tooltips)
  await page.waitForTimeout(400);
}
const byName = (name, role = "button") => page.getByRole(role, { name, exact: false }).first();
async function tab(name) { await tap(page.getByRole("tab", { name }).first().or(byName(name)).first(), `tab ${name}`); }
async function type(label, text) {
  const f = page.getByRole("textbox", { name: label }).first();
  await tap(f, label);
  await page.keyboard.type(text, { delay: 35 });
}
async function scroll(dy) {
  await page.mouse.move(PHONE.width / 2, PHONE.height / 2);
  for (let i = 0; i < 8; i++) { await page.mouse.wheel(0, dy / 8); await page.waitForTimeout(40); }
  await page.waitForTimeout(300);
}
// Scrolls (in small steps, either way) until a text from the accessibility tree sits between y0 and y1.
async function scrollTo(textRe, y0 = 140, y1 = 520) {
  const loc = page.getByText(textRe).first();
  for (let i = 0; i < 30; i++) {
    const box = await loc.boundingBox().catch(() => null);
    if (box && box.y >= y0 && box.y <= y1) return;
    await scroll(!box ? 160 : box.y > y1 ? Math.min(220, box.y - (y0 + y1) / 2) : -Math.min(220, (y0 + y1) / 2 - box.y));
  }
  throw new Error(`could not bring ${textRe} into view`);
}
// The language items have no accessible name in the menu: tapped at their place (1st row Arabic, 2nd English;
// the menu opens on the right in English, on the left in Arabic).
async function menuLanguage(name, rtl) {
  await tap(byName("More").or(byName("المزيد")).first(), "menu");
  await page.waitForTimeout(700);
  const row = name === "English" ? 88 : 40;
  await tapAt(rtl ? 150 : 240, row, `language ${name}`);
  await page.waitForTimeout(900);
}

const step = async (label, fn) => {
  try { await fn(); console.log(`  ok  ${label}`); }
  catch (e) { console.log(`  !!  ${label}: ${e.message}`); fs.writeFileSync(path.join(out, `fail_${label.replace(/\W+/g, "_")}.png`), await page.screenshot()); }
};

try {
  await step("sign in", async () => {
    await type("Email", "farmer@spg.test");
    await type("Password", "farmer-pass-1");
    await tap(byName("Sign in"), "sign in");
  });
  await until(at("10:30"));
  await step("live: why the fan", async () => { await scroll(520); });
  await until(at("12:45"));
  await step("live: back up", async () => { await scroll(-900); });
  // the agent steps the fan up to 60 % at about 13:23:55: open Control, ask "Why?"
  await until(at("13:24:40"));
  await step("control tab", async () => { await tab("Control"); });
  await until(at("13:25:20"));
  await step("why", async () => {
    const why = byName("Why?");
    for (let i = 0; i < 8; i++) {            // bring the button up into the screen if it is below the fold
      const b = await why.boundingBox().catch(() => null);
      if (b && b.y > 120 && b.y < 700) break;
      await scroll(200);
    }
    await tap(why, "why");
  });
  await until(at("13:27:40"));
  // a tap on the modal barrier, above the sheet, closes it
  await step("close why", async () => { await tapAt(PHONE.width / 2, 110, "close why"); });
  await until(at("13:28:30"));
  await step("live after why", async () => { await tab("Live"); });
  // fan breaks at 14:00, alarm 14:00:20, SMS at 14:02:20 if nobody answers
  await until(at("14:00:40"));
  await step("alerts tab", async () => { await tab("Alerts"); });
  await until(at("14:03:20"));
  await step("acknowledge", async () => { await tap(byName("Acknowledge"), "acknowledge"); });
  await until(at("14:05:00"));
  await step("camera tab", async () => { await tab("Camera"); });
  await until(at("14:09:00"));
  await step("live tab", async () => { await tab("Live"); });
  await until(at("14:16:30"));
  await step("arabic", async () => { await menuLanguage("العربية", false); });
  await until(at("14:19:30"));
  // the middle tab of the bottom bar (its place is the same right to left)
  await step("alerts in arabic", async () => { await tapAt(PHONE.width / 2, 806, "tab alerts ar"); });
  await until(at("14:21:30"));
  await step("live in arabic", async () => { await tapAt(PHONE.width - 39, 806, "tab live ar"); });
  await until(at("14:23:00"));
  await step("english", async () => { await menuLanguage("English", true); });
  await until(at("17:45:10"));
  await step("alerts: battery", async () => { await tab("Alerts"); });
  await until(at("17:48:00"));
  await step("live: battery", async () => { await tab("Live"); await scroll(1400); });
  // tomorrow's weather card on Live, then the 18:00 push (cold night tomorrow, simulated forecast)
  await until(at("17:55:00"));
  await step("live: weather card", async () => { await scrollTo(/Tomorrow's weather/, 180, 420); });
  while (!done) await page.waitForTimeout(250);
} finally {
  clearInterval(clockTimer);
  await cdp.send("Page.stopScreencast").catch(() => {});
  fs.writeFileSync(path.join(out, "app", "frames.json"), JSON.stringify(frames));
  fs.writeFileSync(path.join(out, "app", "taps.json"), JSON.stringify(taps, null, 1));
  await browser.close();
  server.close();
  await fetch(`http://127.0.0.1:${RIG_PORT}/finish`).catch(() => {});
  await new Promise((r) => setTimeout(r, 4000));
  stopAll();
  console.log(`recorded ${frames.length} app frames, ${taps.length} taps -> ${out}`);
  process.exit(0);
}
