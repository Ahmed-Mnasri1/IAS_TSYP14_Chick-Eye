// Renders one video frame per call of window.renderAt(t): the 3D pen driven by the recorded run,
// the real app's frame for that farm time, the real MQTT messages, the cards and the subtitles.
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { ARCH, CALLOUTS, CARDS, DURATION, OUTRO, PARTS, SHOTS, SMS_ALERT_UNTIL, SUBTITLES, TIMELINE, TITLE } from "./story.js";

const TZ = 3600;                                   // Africa/Tunis = UTC+1 (no DST)
const data = await (await fetch("/data.json")).json();
const DAY = Math.floor((data.start + TZ) / 86400) * 86400 - TZ;   // local midnight of the run's day (epoch)
const hms = (s) => { const [h, m, x = 0] = s.split(":").map(Number); return DAY + h * 3600 + m * 60 + x; };
const TL = TIMELINE.map(([v, f]) => [v, hms(f)]);

export function videoToSim(t) {
  if (t <= TL[0][0]) return TL[0][1];
  for (let i = 1; i < TL.length; i++) {
    if (t <= TL[i][0]) { const [a, sa] = TL[i - 1], [b, sb] = TL[i]; return sa + (sb - sa) * (t - a) / (b - a); }
  }
  return TL[TL.length - 1][1];
}
function speedAt(t) {
  for (let i = 1; i < TL.length; i++) if (t < TL[i][0]) { const [a, sa] = TL[i - 1], [b, sb] = TL[i]; return (sb - sa) / (b - a); }
  return 0;
}
function simToVideo(s) {         // first video instant that shows farm time s
  for (let i = 1; i < TL.length; i++) {
    const [a, sa] = TL[i - 1], [b, sb] = TL[i];
    if (s <= sb && sb > sa) return a + (b - a) * Math.max(0, s - sa) / (sb - sa);
  }
  return DURATION;
}

// ------------------------------------------------------------------ data lookups
const S = data.states;
function idx(arr, x) {           // last index with arr[i] <= x
  let lo = 0, hi = arr.length - 1;
  if (x < arr[0]) return 0;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (arr[m] <= x) lo = m; else hi = m - 1; }
  return lo;
}
function state(sim) {
  const i = idx(S.sim, sim), j = Math.min(i + 1, S.sim.length - 1);
  const f = j > i ? Math.min(1, Math.max(0, (sim - S.sim[i]) / (S.sim[j] - S.sim[i]))) : 0;
  const L = (k) => S[k][i] == null ? S[k][j] : S[k][j] == null ? S[k][i] : S[k][i] + (S[k][j] - S[k][i]) * f;
  return {
    t: L("t_house"), rh: L("rh_house"), fanSpeed: L("fan_speed"), failed: S.fan_failed[i], heater: S.heater_on[i],
    batt: L("battery_v"), tAir: S.t_air[i], rhPct: S.rh_pct[i], fanPct: S.fan_pct[i], rpm: S.fan_rpm[i],
    lo: S.band_lo[i], hi: S.band_hi[i], alarms: S.alarms[i] || [],
  };
}
const visSim = data.vision.map((v) => v.sim);
// [from, to] farm times while the app shows the Camera tab: from a tap on it to the next tab tap
const CAMERA_TAB = data.taps.flatMap((x, i) => {
  if (x.what !== "tab Camera") return [];
  const next = data.taps.slice(i + 1).find((y) => y.what.startsWith("tab "));
  return [[x.sim + 0.5, next ? next.sim : Infinity]];
});
const frameSim = data.frames.map((f) => f.sim);

// ------------------------------------------------------------------ renderer
const view = document.getElementById("view");
const VW = 1440, VH = 972;
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(VW, VH);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.95;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
view.appendChild(renderer.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x111714);
scene.fog = new THREE.Fog(0x111714, 3.2, 7.5);
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
const camera = new THREE.PerspectiveCamera(36, VW / VH, 0.02, 30);

// lights
scene.add(new THREE.HemisphereLight(0xdfe9ff, 0x2a2118, 0.35));
const sun = new THREE.DirectionalLight(0xfff1dc, 2.6);
sun.position.set(2.2, 3.4, 1.6);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -1.6, right: 1.6, top: 1.6, bottom: -1.6, near: 0.5, far: 8 });
sun.shadow.bias = -0.0004;
sun.shadow.radius = 4;
scene.add(sun);
const fill = new THREE.DirectionalLight(0xbfd6ff, 0.5);
fill.position.set(-2.5, 1.5, -1.5);
scene.add(fill);

// ------------------------------------------------------------------ procedural textures
function canvasTex(w, h, draw, repeat = [1, 1], srgb = true) {
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  draw(c.getContext("2d"), w, h);
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}
let seed = 7;
const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
const plywood = canvasTex(512, 512, (g, w, h) => {
  g.fillStyle = "#c89b67"; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 140; i++) {
    const y = rnd() * h, a = 0.05 + rnd() * 0.12;
    g.strokeStyle = `rgba(${110 + rnd() * 40},${70 + rnd() * 25},${35},${a})`; g.lineWidth = 1 + rnd() * 3;
    g.beginPath(); g.moveTo(0, y);
    for (let x = 0; x <= w; x += 32) g.lineTo(x, y + Math.sin(x / 60 + i) * 6 * rnd());
    g.stroke();
  }
});
const floorTex = canvasTex(512, 512, (g, w, h) => {
  g.fillStyle = "#3d3f3b"; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 9000; i++) { const v = 50 + rnd() * 40; g.fillStyle = `rgba(${v},${v},${v - 4},0.35)`; g.fillRect(rnd() * w, rnd() * h, 2, 2); }
}, [6, 6]);
const litterTex = canvasTex(1024, 1024, (g, w, h) => {
  g.fillStyle = "#d9b98a"; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 4200; i++) {
    const x = rnd() * w, y = rnd() * h, l = 6 + rnd() * 18, a = rnd() * Math.PI;
    const v = rnd();
    g.strokeStyle = v < 0.5 ? `rgba(240,214,168,0.9)` : v < 0.8 ? `rgba(196,152,96,0.8)` : `rgba(150,108,62,0.6)`;
    g.lineWidth = 2 + rnd() * 4; g.lineCap = "round";
    g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke();
  }
});
function pcbTex(color, draw) {
  return canvasTex(256, 256, (g, w, h) => {
    g.fillStyle = color; g.fillRect(0, 0, w, h);
    g.strokeStyle = "rgba(255,255,255,0.12)"; g.lineWidth = 2;
    for (let i = 0; i < 18; i++) { g.beginPath(); const y = 10 + rnd() * (h - 20); g.moveTo(0, y); g.lineTo(w * rnd(), y); g.lineTo(w * rnd(), y + 20); g.stroke(); }
    draw && draw(g, w, h);
  }, [1, 1]);
}
function labelTex(text, bg = "#111", fg = "#eee", w = 256, h = 64, font = "bold 30px Manrope") {
  return canvasTex(w, h, (g) => { g.fillStyle = bg; g.fillRect(0, 0, w, h); g.fillStyle = fg; g.font = font; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(text, w / 2, h / 2); });
}

// ------------------------------------------------------------------ materials and helpers
const M = (o) => new THREE.MeshStandardMaterial(o);
const mat = {
  ply: M({ map: plywood, roughness: 0.75 }),
  post: M({ color: 0xa8784a, map: plywood, roughness: 0.7 }),
  floor: M({ map: floorTex, roughness: 0.95 }),
  litter: M({ map: litterTex, roughness: 1 }),
  metal: M({ color: 0xb8bcc0, metalness: 0.85, roughness: 0.35 }),
  dark: M({ color: 0x1b1d1f, roughness: 0.5, metalness: 0.2 }),
  black: M({ color: 0x0c0c0d, roughness: 0.45 }),
  red: M({ color: 0xc62828, roughness: 0.45 }),
  white: M({ color: 0xf1f1ee, roughness: 0.5 }),
  blueP: M({ color: 0x2563eb, roughness: 0.4 }),
  chick: M({ color: 0xf8d84a, roughness: 0.9 }),
  chickDark: M({ color: 0xe9bf2a, roughness: 0.9 }),
  beak: M({ color: 0xf08a1c, roughness: 0.6 }),
  eye: M({ color: 0x111111, roughness: 0.2 }),
  copper: M({ color: 0xb87333, metalness: 0.9, roughness: 0.35 }),
  cable: M({ color: 0x222222, roughness: 0.6 }),
  cableRed: M({ color: 0xb71c1c, roughness: 0.55 }),
  usb: M({ color: 0xeaeaea, roughness: 0.55 }),
  glass: new THREE.MeshPhysicalMaterial({ color: 0xffffff, transmission: 0.92, roughness: 0.05, thickness: 0.004, transparent: true, opacity: 0.35 }),
};
function box(w, h, d, m, x = 0, y = 0, z = 0, parent = scene) {
  const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); o.position.set(x, y, z);
  o.castShadow = true; o.receiveShadow = true; parent.add(o); return o;
}
function cyl(rt, rb, h, m, x = 0, y = 0, z = 0, parent = scene, seg = 28) {
  const o = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), m); o.position.set(x, y, z);
  o.castShadow = true; o.receiveShadow = true; parent.add(o); return o;
}
const anchors = {};
function anchor(id, obj, offset = [0, 0, 0]) { const a = new THREE.Object3D(); a.position.set(...offset); obj.add(a); anchors[id] = a; }

// ------------------------------------------------------------------ the room
const floor = new THREE.Mesh(new THREE.PlaneGeometry(14, 14), mat.floor);
floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);

// ------------------------------------------------------------------ the pen: 80 x 60 cm, plywood + mesh
const PX = 0.4, PZ = 0.3, H = 0.5, PLY = 0.18, T = 0.012;
const pen = new THREE.Group(); scene.add(pen);
box(0.82, 0.012, 0.62, mat.ply, 0, 0.006, 0, pen);                                 // floor board
const litter = new THREE.Mesh(new THREE.BoxGeometry(0.79, 0.02, 0.59), mat.litter);
litter.position.set(0, 0.022, 0); litter.receiveShadow = true; pen.add(litter);
// litter flakes
{
  const g = new THREE.BoxGeometry(0.012, 0.002, 0.004);
  const inst = new THREE.InstancedMesh(g, M({ color: 0xe6c99a, roughness: 1 }), 900);
  const d = new THREE.Object3D();
  for (let i = 0; i < 900; i++) {
    d.position.set((rnd() - 0.5) * 0.76, 0.033 + rnd() * 0.004, (rnd() - 0.5) * 0.56);
    d.rotation.set(rnd() * 0.6, rnd() * Math.PI, rnd() * 0.6); d.scale.setScalar(0.6 + rnd() * 1.2);
    d.updateMatrix(); inst.setMatrixAt(i, d.matrix);
  }
  inst.receiveShadow = true; pen.add(inst);
}
// low plywood walls (the front one is lower, so the camera sees in)
box(0.82, PLY, T, mat.ply, 0, PLY / 2, -PZ - T / 2, pen);
box(0.82, 0.08, T, mat.ply, 0, 0.04, PZ + T / 2, pen);
box(T, PLY, 0.62, mat.ply, -PX - T / 2, PLY / 2, 0, pen);
box(T, PLY, 0.62, mat.ply, PX + T / 2, PLY / 2, 0, pen);
// corner posts + top rails
for (const [x, z] of [[-PX, -PZ], [PX, -PZ], [-PX, PZ], [PX, PZ]]) box(0.024, H, 0.024, mat.post, x + Math.sign(x) * 0.006, H / 2, z + Math.sign(z) * 0.006, pen);
box(0.84, 0.02, 0.02, mat.post, 0, H, -PZ - 0.006, pen); box(0.84, 0.02, 0.02, mat.post, 0, H, PZ + 0.006, pen);
box(0.02, 0.02, 0.64, mat.post, -PX - 0.006, H, 0, pen); box(0.02, 0.02, 0.64, mat.post, PX + 0.006, H, 0, pen);
// wire mesh (alpha texture)
const meshTex = canvasTex(256, 256, (g, w, h) => {
  g.clearRect(0, 0, w, h); g.strokeStyle = "rgba(255,255,255,1)"; g.lineWidth = 6;
  for (let i = 0; i <= w; i += 32) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, h); g.stroke(); g.beginPath(); g.moveTo(0, i); g.lineTo(w, i); g.stroke(); }
}, [10, 4], false);
const meshMat = M({ color: 0xd5d9de, metalness: 0.7, roughness: 0.4, alphaMap: meshTex, alphaTest: 0.35, side: THREE.DoubleSide });
function meshPanel(w, h, x, y, z, ry) {
  const t = meshTex.clone(); t.needsUpdate = true; t.repeat.set(w / 0.03, h / 0.03);
  const m = meshMat.clone(); m.alphaMap = t;
  const p = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m); p.position.set(x, y, z); p.rotation.y = ry; pen.add(p); return p;
}
meshPanel(0.8, H - PLY, 0, PLY + (H - PLY) / 2, -PZ - T / 2, 0);
meshPanel(0.8, H - 0.08, 0, 0.08 + (H - 0.08) / 2, PZ + T / 2, 0);
meshPanel(0.6, H - PLY, -PX - T / 2, PLY + (H - PLY) / 2, 0, Math.PI / 2);
meshPanel(0.6, H - PLY, PX + T / 2, PLY + (H - PLY) / 2, 0, Math.PI / 2);
anchor("pen", pen, [-0.4, 0.5, 0.3]);

// feeder (tube feeder on a round pan) and drinker (bell drinker)
const feeder = new THREE.Group(); feeder.position.set(0.2, 0.032, -0.15); pen.add(feeder);
cyl(0.075, 0.08, 0.025, M({ color: 0xd32f2f, roughness: 0.5 }), 0, 0.012, 0, feeder);
cyl(0.03, 0.03, 0.12, M({ color: 0xe8e8e8, roughness: 0.35, transparent: true, opacity: 0.85 }), 0, 0.085, 0, feeder);
cyl(0.034, 0.034, 0.012, M({ color: 0xd32f2f, roughness: 0.5 }), 0, 0.15, 0, feeder);
cyl(0.03, 0.03, 0.05, M({ color: 0xc9a25e, roughness: 1 }), 0, 0.05, 0, feeder);         // feed inside
anchor("feeder", feeder, [0, 0.16, 0]);
const drinker = new THREE.Group(); drinker.position.set(0.22, 0.032, 0.15); pen.add(drinker);
cyl(0.07, 0.075, 0.02, M({ color: 0xf0f0f0, roughness: 0.4 }), 0, 0.01, 0, drinker);
const water = cyl(0.062, 0.062, 0.004, M({ color: 0x5aa7d6, roughness: 0.05, metalness: 0.1, transparent: true, opacity: 0.85 }), 0, 0.019, 0, drinker);
cyl(0.025, 0.055, 0.1, M({ color: 0x1e88e5, roughness: 0.3, transparent: true, opacity: 0.8 }), 0, 0.07, 0, drinker);
cyl(0.012, 0.012, 0.02, M({ color: 0xd32f2f, roughness: 0.4 }), 0, 0.13, 0, drinker);

// heat lamp on its own thermostat, hung from a bar over the left half
const lamp = new THREE.Group(); lamp.position.set(-0.2, 0.38, 0); pen.add(lamp);
box(0.86, 0.012, 0.012, mat.metal, 0.2, 0.15, 0, lamp).position.set(0.2, 0.15, 0);
cyl(0.0015, 0.0015, 0.14, mat.metal, 0, 0.075, 0, lamp, 6);
const refl = new THREE.Mesh(new THREE.ConeGeometry(0.085, 0.09, 40, 1, true), M({ color: 0xc9ccd0, metalness: 0.95, roughness: 0.25, side: THREE.DoubleSide }));
refl.position.y = -0.01; refl.castShadow = true; lamp.add(refl);
const bulbMat = new THREE.MeshStandardMaterial({ color: 0x7a1a12, emissive: 0xff2a10, emissiveIntensity: 0.2, roughness: 0.3 });
const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.035, 24, 16), bulbMat); bulb.position.y = -0.045; lamp.add(bulb);
const lampLight = new THREE.PointLight(0xff3a1a, 0, 0.9, 1.6); lampLight.position.y = -0.07; lamp.add(lampLight);
const glow = new THREE.Mesh(new THREE.CircleGeometry(0.2, 48), new THREE.MeshBasicMaterial({ color: 0xff3010, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending }));
glow.rotation.x = -Math.PI / 2; glow.position.set(-0.2, 0.034, 0); pen.add(glow);
// the lamp's own thermostat: a plug-in box with a display, on the left wall outside
const thermo = new THREE.Group(); thermo.position.set(-PX - 0.03, 0.12, -0.12); pen.add(thermo);
box(0.03, 0.07, 0.045, mat.white, 0, 0, 0, thermo);
const thermoLcd = new THREE.Mesh(new THREE.PlaneGeometry(0.03, 0.015), new THREE.MeshBasicMaterial({ map: labelTex("25.0", "#10261c", "#5ef08f", 128, 64, "bold 40px Consolas") }));
thermoLcd.position.set(-0.0155, 0.015, 0); thermoLcd.rotation.y = -Math.PI / 2; thermo.add(thermoLcd);
anchor("lamp", lamp, [0, 0.0, 0]);

// SHT31 and DHT22 on the back wall at chick height (~6 cm)
const sht = new THREE.Group(); sht.position.set(-0.05, 0.07, -PZ + 0.004); pen.add(sht);
box(0.018, 0.016, 0.0016, M({ map: pcbTex("#5b2c8f"), roughness: 0.5 }), 0, 0, 0.002, sht);
box(0.0025, 0.0025, 0.001, mat.black, 0, 0.002, 0.0035, sht);
anchor("sht31", sht, [0, 0, 0.004]);
const dht = new THREE.Group(); dht.position.set(0.1, 0.07, -PZ + 0.006); pen.add(dht);
box(0.026, 0.03, 0.003, M({ map: pcbTex("#1565c0"), roughness: 0.5 }), 0, 0, 0.0015, dht);
const dhtBody = box(0.015, 0.025, 0.008, M({ color: 0xf5f5f5, roughness: 0.7 }), 0, 0.002, 0.007, dht);
for (let i = 0; i < 5; i++) box(0.011, 0.0018, 0.001, mat.dark, 0, -0.006 + i * 0.004, 0.0115, dht);
anchor("dht22", dht, [0, 0, 0.012]);

// the 12 V 4-pin PWM fan (80 mm) on the right wall, exhausting out
const fan = new THREE.Group(); fan.position.set(PX + 0.016, 0.3, 0.0); fan.rotation.y = Math.PI / 2; pen.add(fan);
{
  const frame = new THREE.Shape(); frame.moveTo(-0.04, -0.04); frame.lineTo(0.04, -0.04); frame.lineTo(0.04, 0.04); frame.lineTo(-0.04, 0.04);
  const hole = new THREE.Path(); hole.absarc(0, 0, 0.037, 0, Math.PI * 2, true); frame.holes.push(hole);
  const fr = new THREE.Mesh(new THREE.ExtrudeGeometry(frame, { depth: 0.025, bevelEnabled: false, curveSegments: 40 }), mat.black);
  fr.position.z = -0.0125; fr.castShadow = true; fan.add(fr);
  for (const [x, y] of [[-0.034, -0.034], [0.034, -0.034], [-0.034, 0.034], [0.034, 0.034]]) cyl(0.002, 0.002, 0.027, mat.metal, x, y, 0, fan, 8).rotation.x = Math.PI / 2;
}
const rotor = new THREE.Group(); fan.add(rotor);
cyl(0.016, 0.016, 0.02, mat.black, 0, 0, 0, rotor).rotation.x = Math.PI / 2;
const hubLabel = new THREE.Mesh(new THREE.CircleGeometry(0.012, 32), new THREE.MeshBasicMaterial({ map: labelTex("12V PWM", "#151515", "#ddd", 128, 128, "bold 20px Manrope") }));
hubLabel.position.z = -0.0105; hubLabel.rotation.y = Math.PI; rotor.add(hubLabel);
for (let i = 0; i < 7; i++) {
  const bl = new THREE.Shape(); bl.moveTo(0.015, -0.006); bl.quadraticCurveTo(0.03, -0.012, 0.0355, 0.004); bl.quadraticCurveTo(0.028, 0.01, 0.015, 0.006);
  const b = new THREE.Mesh(new THREE.ExtrudeGeometry(bl, { depth: 0.002, bevelEnabled: false }), M({ color: 0x1c1c1c, roughness: 0.55, side: THREE.DoubleSide }));
  b.rotation.z = (i / 7) * Math.PI * 2; b.rotation.y = 0.35; b.castShadow = true; rotor.add(b);
}
const fanRing = new THREE.Mesh(new THREE.TorusGeometry(0.052, 0.003, 12, 60), new THREE.MeshBasicMaterial({ color: 0xff2020, transparent: true, opacity: 0 }));
fanRing.position.z = -0.016; fan.add(fanRing);
anchor("fan", fan, [0, 0.0, 0]);

// ------------------------------------------------------------------ chicks (day 10)
function makeChick() {
  const g = new THREE.Group();
  const body = new THREE.Mesh(new THREE.SphereGeometry(0.027, 24, 18), mat.chick); body.scale.set(1.0, 0.85, 1.25); body.position.y = 0.026; body.castShadow = true; g.add(body);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.017, 20, 16), mat.chick); head.position.set(0, 0.054, 0.026); head.castShadow = true; g.add(head);
  const beak = new THREE.Mesh(new THREE.ConeGeometry(0.005, 0.011, 10), mat.beak); beak.rotation.x = Math.PI / 2; beak.position.set(0, 0.052, 0.046); g.add(beak);
  for (const s of [-1, 1]) {
    const e = new THREE.Mesh(new THREE.SphereGeometry(0.0028, 8, 8), mat.eye); e.position.set(s * 0.0095, 0.058, 0.038); g.add(e);
    const w = new THREE.Mesh(new THREE.SphereGeometry(0.014, 14, 10), mat.chickDark); w.scale.set(0.35, 0.7, 1.2); w.position.set(s * 0.025, 0.028, -0.002); g.add(w);
    const leg = cyl(0.0018, 0.0018, 0.012, mat.beak, s * 0.009, 0.004, 0.002, g, 6);
  }
  const tail = new THREE.Mesh(new THREE.ConeGeometry(0.008, 0.014, 10), mat.chickDark); tail.rotation.x = -Math.PI / 2.4; tail.position.set(0, 0.034, -0.034); g.add(tail);
  g.userData = { head, beak };
  return g;
}
const chicks = [];
for (let i = 0; i < 5; i++) {
  const c = makeChick(); c.position.set(-0.1 + i * 0.05, 0.032, 0); pen.add(c);
  chicks.push({ obj: c, x: -0.1 + i * 0.05, z: 0, tx: 0, tz: 0, heading: rnd() * 6.28, phase: rnd() * 10 });
}

// ------------------------------------------------------------------ camera ~1 m above the pen
const camRig = new THREE.Group(); scene.add(camRig);
cyl(0.012, 0.012, 1.12, mat.metal, -0.52, 0.56, -0.38, camRig);
cyl(0.06, 0.07, 0.015, mat.dark, -0.52, 0.0075, -0.38, camRig);
const arm = box(0.012, 0.012, 0.62, mat.metal, -0.52, 1.1, -0.07, camRig);
const arm2 = box(0.52, 0.012, 0.012, mat.metal, -0.26, 1.1, 0.0, camRig);
const camBody = new THREE.Group(); camBody.position.set(0, 1.07, 0); camRig.add(camBody);
box(0.07, 0.035, 0.05, mat.black, 0, 0, 0, camBody);
const lens = cyl(0.015, 0.015, 0.02, M({ color: 0x0a0a0a, metalness: 0.5, roughness: 0.2 }), 0, -0.025, 0, camBody);
const lensGlass = new THREE.Mesh(new THREE.CircleGeometry(0.011, 24), M({ color: 0x223355, metalness: 1, roughness: 0.05 }));
lensGlass.rotation.x = Math.PI / 2; lensGlass.position.y = -0.0355; camBody.add(lensGlass);
anchor("camera", camBody, [0, 0, 0]);

// ------------------------------------------------------------------ control box (ABS, clear lid): ESP32, buck, fuse, 3S pack + BMS
const cb = new THREE.Group(); cb.position.set(0.72, 0, -0.08); scene.add(cb);
const ABS = M({ color: 0x9aa0a6, roughness: 0.6 });
box(0.2, 0.004, 0.12, ABS, 0, 0.002, 0, cb);                     // base (lying flat: 200 x 120 mm)
box(0.2, 0.075, 0.004, ABS, 0, 0.0375, -0.058, cb);
box(0.004, 0.075, 0.12, ABS, -0.098, 0.0375, 0, cb);
box(0.004, 0.075, 0.12, ABS, 0.098, 0.0375, 0, cb);
const frontWall = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.075, 0.003), mat.glass); frontWall.position.set(0, 0.0375, 0.058); cb.add(frontWall);
const lid = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.003, 0.12), mat.glass); lid.position.set(0, 0.0765, 0); cb.add(lid);
for (const x of [-0.06, 0.03]) cyl(0.007, 0.007, 0.01, mat.dark, x, 0.04, -0.064, cb, 12).rotation.x = Math.PI / 2;    // cable glands
// 3S pack: three 18650 cells in blue wrap + BMS
const pack = new THREE.Group(); pack.position.set(-0.05, 0.004, 0.005); cb.add(pack);
for (let i = 0; i < 3; i++) { const c = cyl(0.009, 0.009, 0.065, M({ color: 0x1d4ed8, roughness: 0.35 }), -0.02 + i * 0.0185, 0.009, 0, pack, 24); c.rotation.z = Math.PI / 2; }
box(0.07, 0.019, 0.004, M({ color: 0x0f3a9e, roughness: 0.4, transparent: true, opacity: 0.6 }), 0, 0.009, 0.0, pack).scale.set(1, 1, 1);
const bms = box(0.045, 0.002, 0.028, M({ map: pcbTex("#127a3a"), roughness: 0.5 }), 0, 0.021, 0, pack);
box(0.006, 0.003, 0.004, mat.black, -0.01, 0.023, 0.004, pack); box(0.006, 0.003, 0.004, mat.black, 0.008, 0.023, -0.004, pack);
anchor("battery", pack, [0, 0.022, 0]);
// blade fuse holder (3 A violet fuse)
const fuse = new THREE.Group(); fuse.position.set(-0.075, 0.004, -0.04); cb.add(fuse);
box(0.03, 0.012, 0.014, mat.black, 0, 0.006, 0, fuse);
box(0.012, 0.009, 0.004, M({ color: 0x7c3aed, roughness: 0.3, transparent: true, opacity: 0.9 }), 0, 0.016, 0, fuse);
anchor("fuse", fuse, [0, 0.018, 0]);
// buck converter (blue board, inductor, two caps, trimmer)
const buck = new THREE.Group(); buck.position.set(0.025, 0.004, -0.035); cb.add(buck);
box(0.043, 0.0016, 0.021, M({ map: pcbTex("#1e40af"), roughness: 0.5 }), 0, 0.001, 0, buck);
cyl(0.007, 0.007, 0.007, M({ color: 0x333333, roughness: 0.4 }), -0.008, 0.005, 0, buck, 16);
for (const x of [0.008, 0.016]) cyl(0.0035, 0.0035, 0.01, M({ color: 0x111111, roughness: 0.3 }), x, 0.006, 0.004, buck, 14);
box(0.005, 0.006, 0.005, M({ color: 0x1d4ed8 }), 0.014, 0.004, -0.006, buck);
anchor("buck", buck, [0, 0.008, 0]);
// ESP32-DevKitC: black board, metal-can module, two micro-USB/LED
const esp = new THREE.Group(); esp.position.set(0.055, 0.004, 0.025); cb.add(esp);
box(0.055, 0.0016, 0.028, M({ map: pcbTex("#111318", (g, w, h) => { g.fillStyle = "#ddd"; g.font = "bold 22px Manrope"; g.fillText("ESP32-DevKitC", 20, 230); }), roughness: 0.45 }), 0, 0.001, 0, esp);
box(0.018, 0.0032, 0.025, M({ color: 0xc0c4c8, metalness: 0.9, roughness: 0.25 }), 0.012, 0.0035, 0, esp);
box(0.007, 0.003, 0.008, mat.metal, -0.026, 0.003, 0, esp);
for (let i = 0; i < 19; i++) { box(0.0015, 0.004, 0.0015, M({ color: 0xd4af37, metalness: 1, roughness: 0.3 }), -0.024 + i * 0.0027, 0.0035, 0.0125, esp); box(0.0015, 0.004, 0.0015, M({ color: 0xd4af37, metalness: 1, roughness: 0.3 }), -0.024 + i * 0.0027, 0.0035, -0.0125, esp); }
const espLed = new THREE.Mesh(new THREE.SphereGeometry(0.0015, 8, 8), new THREE.MeshBasicMaterial({ color: 0x22ff66 })); espLed.position.set(-0.018, 0.003, 0.008); esp.add(espLed);
anchor("esp32", esp, [0, 0.004, 0]);
// Wago common ground block
box(0.018, 0.008, 0.02, M({ color: 0xf5f5f5, roughness: 0.5 }), -0.075, 0.008, 0.035, cb);

// ------------------------------------------------------------------ Raspberry Pi 4 on its power bank
const piG = new THREE.Group(); piG.position.set(0.74, 0, 0.2); scene.add(piG);
const bank = box(0.15, 0.024, 0.07, M({ color: 0x2b2e33, roughness: 0.55, metalness: 0.2 }), 0, 0.012, 0, piG);
const bankLeds = []; for (let i = 0; i < 4; i++) { const l = new THREE.Mesh(new THREE.BoxGeometry(0.003, 0.002, 0.002), new THREE.MeshBasicMaterial({ color: 0x4ade80 })); l.position.set(-0.06 + i * 0.006, 0.016, 0.0355); piG.add(l); bankLeds.push(l); }
anchor("powerbank", piG, [-0.06, 0.012, 0.035]);
const pi = new THREE.Group(); pi.position.set(0, 0.028, 0); piG.add(pi);
box(0.085, 0.0016, 0.056, M({ map: pcbTex("#1f7a3b", (g) => { g.fillStyle = "#e5e5e5"; g.font = "bold 18px Manrope"; g.fillText("Raspberry Pi 4", 40, 120); }), roughness: 0.5 }), 0, 0.004, 0, pi);
box(0.014, 0.0025, 0.014, M({ color: 0xbfc3c7, metalness: 0.9, roughness: 0.3 }), -0.012, 0.006, 0.004, pi);           // SoC lid
box(0.021, 0.016, 0.013, mat.metal, 0.034, 0.013, 0.016, pi); box(0.021, 0.016, 0.013, mat.metal, 0.034, 0.013, -0.002, pi);   // USB
box(0.021, 0.014, 0.016, mat.metal, 0.034, 0.012, -0.019, pi);                                                                   // Ethernet
box(0.05, 0.0025, 0.005, M({ color: 0x111111 }), -0.01, 0.006, -0.025, pi);                                                     // GPIO header
const piLed = new THREE.Mesh(new THREE.SphereGeometry(0.0012, 8, 8), new THREE.MeshBasicMaterial({ color: 0xff3333 })); piLed.position.set(-0.04, 0.006, 0.02); pi.add(piLed);
const piAct = new THREE.Mesh(new THREE.SphereGeometry(0.0012, 8, 8), new THREE.MeshBasicMaterial({ color: 0x33ff55 })); piAct.position.set(-0.04, 0.006, 0.016); pi.add(piAct);
anchor("pi", pi, [0, 0.008, 0]);

// ------------------------------------------------------------------ phone used as SMS gateway, on a stand
const phoneG = new THREE.Group(); phoneG.position.set(1.0, 0, 0.12); phoneG.rotation.y = -0.6; scene.add(phoneG);
box(0.07, 0.006, 0.06, mat.dark, 0, 0.003, 0, phoneG);
const stand = box(0.06, 0.07, 0.004, mat.dark, 0, 0.04, -0.012, phoneG); stand.rotation.x = -0.35;
const handset = new THREE.Group(); handset.position.set(0, 0.075, 0.0); handset.rotation.x = -0.35; phoneG.add(handset);
box(0.072, 0.152, 0.008, M({ color: 0x1c1f24, metalness: 0.4, roughness: 0.35 }), 0, 0, 0, handset);
const smsCanvas = document.createElement("canvas"); smsCanvas.width = 288; smsCanvas.height = 600;
const smsTex = new THREE.CanvasTexture(smsCanvas); smsTex.colorSpace = THREE.SRGBColorSpace;
const smsScreen = new THREE.Mesh(new THREE.PlaneGeometry(0.066, 0.142), new THREE.MeshBasicMaterial({ map: smsTex, toneMapped: false }));
smsScreen.position.z = 0.0042; handset.add(smsScreen);
anchor("phone", handset, [0, 0.03, 0.005]);
let smsDrawn = "";
function drawSms(text, flash) {
  const key = text + "|" + flash.toFixed(1);
  if (key === smsDrawn) return; smsDrawn = key;
  const g = smsCanvas.getContext("2d"), w = 288, h = 600;
  g.fillStyle = "#0f172a"; g.fillRect(0, 0, w, h);
  g.fillStyle = "#e2e8f0"; g.font = "bold 26px Manrope"; g.fillText("SMSGate", 20, 50);
  g.fillStyle = "#4ade80"; g.font = "600 17px Manrope"; g.fillText("local server · hotspot", 20, 78);
  g.fillStyle = "#94a3b8"; g.font = "15px Manrope"; g.fillText("ESP32 connected", 20, 102);
  if (text) {
    g.fillStyle = flash > 0 ? `rgba(250, 204, 21, ${0.25 + 0.6 * flash})` : "#1e293b"; g.fillRect(14, 130, w - 28, 300);
    g.fillStyle = "#fde68a"; g.font = "bold 19px Manrope"; g.fillText("SMS sent (simulated)", 26, 162);
    g.fillStyle = "#f8fafc"; g.font = "16px Consolas";
    const words = text.split(" "); let line = "", y = 196;
    for (const wd of words) { if ((line + wd).length > 24) { g.fillText(line, 26, y); y += 22; line = ""; } line += wd + " "; }
    g.fillText(line, 26, y);
  }
  smsTex.needsUpdate = true;
}

// ------------------------------------------------------------------ cables (and the paths the message pulses follow)
const W0 = (o, p = [0, 0, 0]) => { o.updateWorldMatrix(true, false); return new THREE.Vector3(...p).applyMatrix4(o.matrixWorld); };
scene.updateMatrixWorld(true);
function cable(points, m = mat.cable, r = 0.0025) {
  const c = new THREE.CatmullRomCurve3(points, false, "catmullrom", 0.3);
  const t = new THREE.Mesh(new THREE.TubeGeometry(c, 80, r, 8, false), m); t.castShadow = true; scene.add(t); return c;
}
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const espP = W0(esp, [0, 0.003, 0]);
const glandA = W0(cb, [-0.06, 0.04, -0.07]), glandB = W0(cb, [0.03, 0.04, -0.07]);
const paths = {};
paths.fan = cable([W0(fan, [0, -0.04, 0.0]), V(0.43, 0.2, 0.0), V(0.47, 0.05, -0.05), V(0.6, 0.012, -0.2), glandB, espP]);
paths.sht = cable([W0(sht, [0, -0.008, 0.002]), V(-0.05, 0.03, -0.302), V(0.2, 0.19, -0.31), V(0.45, 0.17, -0.3), V(0.6, 0.02, -0.22), glandA, espP], mat.cable, 0.0018);
paths.dht = cable([W0(dht, [0, -0.015, 0.002]), V(0.1, 0.03, -0.304), V(0.3, 0.188, -0.315), V(0.48, 0.15, -0.31), V(0.62, 0.02, -0.23), glandA, espP], mat.cable, 0.0018);
paths.usb = cable([W0(esp, [-0.028, 0.003, 0]), W0(cb, [0.05, 0.03, 0.075]), V(0.78, 0.01, 0.1), V(0.79, 0.03, 0.16), W0(pi, [0.04, 0.012, 0.016])], mat.usb, 0.0022);
paths.cam = cable([W0(camBody, [0.03, 0.0, 0]), V(-0.3, 1.1, 0.012), V(-0.52, 1.1, -0.02), V(-0.535, 0.6, -0.38), V(-0.535, 0.01, -0.38), V(0.0, 0.006, 0.45), V(0.6, 0.006, 0.35), W0(pi, [0.04, 0.012, 0.0])], mat.cable, 0.002);
paths.batt = cable([W0(pack, [0.03, 0.01, 0]), W0(fuse, [0.015, 0.006, 0])], mat.cableRed, 0.0016);
paths.buck = cable([W0(fuse, [-0.015, 0.006, 0]), W0(buck, [-0.02, 0.002, 0]), W0(buck, [0.02, 0.002, 0]), W0(esp, [-0.02, 0.003, -0.01])], mat.cableRed, 0.0014);
paths.bank = cable([W0(piG, [0.07, 0.012, 0.0]), V(0.82, 0.03, 0.2), W0(pi, [-0.04, 0.008, -0.025])], mat.cable, 0.0018);
// wireless hops: ESP32 -> phone (hotspot), Pi -> cloud (up and away)
paths.sms = new THREE.QuadraticBezierCurve3(espP, V(0.9, 0.35, 0.05), W0(handset, [0, 0.03, 0]));
const cloudP = V(0.55, 1.6, -0.9);
paths.cloud = new THREE.QuadraticBezierCurve3(W0(pi, [0, 0.01, 0]), V(0.9, 1.0, -0.2), cloudP);
anchor("usb", scene, [0.785, 0.02, 0.13]);

// pulses: small glowing spheres
const pulsePool = [];
const pulseGeo = new THREE.SphereGeometry(0.006, 12, 12);
for (let i = 0; i < 90; i++) {
  const m = new THREE.Mesh(pulseGeo, new THREE.MeshBasicMaterial({ color: 0x7dffb0, transparent: true, opacity: 0.95, toneMapped: false, blending: THREE.AdditiveBlending, depthWrite: false }));
  const halo = new THREE.Mesh(new THREE.SphereGeometry(0.014, 12, 12), new THREE.MeshBasicMaterial({ color: 0x7dffb0, transparent: true, opacity: 0.25, toneMapped: false, blending: THREE.AdditiveBlending, depthWrite: false }));
  m.add(halo); m.visible = false; scene.add(m); pulsePool.push(m);
}
const ROUTES = {           // message kind -> [path, reversed, colour]
  telemetry: [["sht", false], ["dht", false], ["usb", false]], alarm: [["usb", false, 0xff6b6b]], cmd_agent: [["usb", true], ["fan", true]],
  vision: [["cam", false, 0x93c5fd]], events: [["cloud", false, 0xfcd34d]], notify: [["cloud", false, 0xff9f43]],
  feedback: [["cloud", true, 0x86efac], ["usb", true, 0x86efac]], alarm_ack: [["usb", true, 0x86efac]], cmd_manual: [["cloud", true], ["usb", true]],
  sms: [["sms", false, 0xfacc15]], decision: [],
};
// Pre-thin the messages per path so the fast parts do not turn into a solid stream of light.
const pulses = [];
{
  const lastOn = {};
  for (const m of data.mqtt.concat(data.sms.map((s) => ({ sim: s.sim, kind: "sms" })))) {
    const vt = simToVideo(m.sim);
    for (const [p, rev, col] of ROUTES[m.kind] || []) {
      if (lastOn[p] != null && vt - lastOn[p] < (m.kind === "telemetry" || m.kind === "vision" ? 0.45 : 0.12)) continue;
      lastOn[p] = vt;
      pulses.push({ vt, p, rev, col: col ?? 0x7dffb0, dur: p === "cloud" || p === "sms" ? 1.1 : p === "cam" ? 1.2 : 0.8 });
    }
  }
}

// air volume tinted by temperature
const airMat = new THREE.MeshBasicMaterial({ color: 0x60a5fa, transparent: true, opacity: 0.0, depthWrite: false, side: THREE.DoubleSide });
const air = new THREE.Mesh(new THREE.BoxGeometry(0.78, 0.44, 0.58), airMat); air.position.set(0, 0.26, 0); air.renderOrder = 5; pen.add(air);

// ------------------------------------------------------------------ overlay helpers
const $ = (id) => document.getElementById(id);
const strip = $("strip");
for (const c of CARDS) strip.insertAdjacentHTML("beforeend", `<div class="sc" id="sc${c.n}"><div class="n">${c.n}</div><div class="h">${c.title}</div><div class="p">${c.text}</div></div>`);
const fmt = (s, sec = false) => { const d = new Date((s + TZ) * 1000); const p = (n) => String(n).padStart(2, "0"); return `${p(d.getUTCHours())}:${p(d.getUTCMinutes())}${sec ? ":" + p(d.getUTCSeconds()) : ""}`; };
const dateTxt = (() => { const d = new Date((data.start + TZ) * 1000); return d.toLocaleDateString("en-GB", { timeZone: "UTC", day: "numeric", month: "long", year: "numeric" }); })();
const ALARM_PILL = { fan_stopped: ["fan_stopped", "crit"], battery_low: ["battery_low", "high"], battery_critical: ["battery_critical", "crit"],
  heat_stress: ["heat_stress", "high"], heat_emergency: ["heat_emergency", "crit"], power_loss: ["power_loss", "crit"], edge_silent: ["edge_silent", "crit"] };

// architecture diagram
{
  const boxes = [
    [10, "Sensors", "SHT31 · DHT22\ntachometer · battery"],
    [290, "ESP32", "safety: fan,\nalarms, SMS"],
    [570, "Raspberry Pi", "L1 agent · MQTT\nSQLite · weather"],
    [850, "Firebase", "Firestore · FCM\n(emulator here)"],
    [1110, "App", "Flutter, EN/AR\nthe farmer acknowledges"],
  ];
  let s = `<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#34d399"/></marker>
    <marker id="ar2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#fbbf24"/></marker></defs>`;
  boxes.forEach(([x, h, p], i) => {
    s += `<rect x="${x}" y="40" width="${i === 4 ? 240 : 220}" height="150" rx="18" fill="#13231c" stroke="#34d399" stroke-width="2.5"/>
      <text x="${x + (i === 4 ? 120 : 110)}" y="95" fill="#f1f5f2" font-size="30" font-weight="800" text-anchor="middle" font-family="Manrope">${h}</text>`;
    p.split("\n").forEach((l, k) => { s += `<text x="${x + (i === 4 ? 120 : 110)}" y="${133 + k * 26}" fill="#a7c4b5" font-size="20" font-weight="600" text-anchor="middle" font-family="Manrope">${l}</text>`; });
    if (i < 4) s += `<line class="al" x1="${x + 224}" y1="115" x2="${boxes[i + 1][0] - 6}" y2="115" stroke="#34d399" stroke-width="4" marker-end="url(#ar)"/>`;
  });
  s += `<rect x="250" y="270" width="700" height="80" rx="16" fill="#2a2310" stroke="#fbbf24" stroke-width="2.5"/>
    <text x="600" y="305" fill="#fde68a" font-size="26" font-weight="800" text-anchor="middle" font-family="Manrope">Backup SMS</text>
    <text x="600" y="333" fill="#e7d9a8" font-size="19" font-weight="600" text-anchor="middle" font-family="Manrope">ESP32 → gateway phone (SMSGate), even without the Pi or the internet</text>
    <path d="M400 194 L400 266" stroke="#fbbf24" stroke-width="4" marker-end="url(#ar2)"/>
    <text x="540" y="226" fill="#9fb2a8" font-size="18" font-family="Manrope" text-anchor="middle">USB serial</text>
    <text x="820" y="226" fill="#9fb2a8" font-size="18" font-family="Manrope" text-anchor="middle">Firebase bridge</text>
    <text x="1095" y="226" fill="#9fb2a8" font-size="18" font-family="Manrope" text-anchor="middle">push</text>
    <circle id="archdot" r="9" fill="#a7f3d0" cy="115" cx="0"/>`;
  $("archsvg").innerHTML = s;
}

// ------------------------------------------------------------------ per-frame update
const ease = (x) => x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2;
function orbit(shot, t) {          // a shot at time t: a slow turn around its target
  const [a, b, p, q] = shot;
  const ang = 0.16 * ((Math.min(b, Math.max(a, t)) - a) / Math.max(1, b - a) - 0.5);
  const dx = p[0] - q[0], dz = p[2] - q[2];
  return [[q[0] + dx * Math.cos(ang) - dz * Math.sin(ang), p[1], q[2] + dx * Math.sin(ang) + dz * Math.cos(ang)], q];
}
function shotAt(t) {
  let i = SHOTS.findIndex(([a, b]) => t >= a && t < b); if (i < 0) i = SHOTS.length - 1;
  const [p, q] = orbit(SHOTS[i], t);
  const MOVE = 1.6;
  if (i === 0 || t - SHOTS[i][0] >= MOVE) return [p, q];
  const [p0, q0] = orbit(SHOTS[i - 1], SHOTS[i][0]);
  const f = ease((t - SHOTS[i][0]) / MOVE);
  const L = (u, v) => u.map((x, k) => x + (v[k] - x) * f);
  const pos = L(p0, p); pos[1] += Math.sin(Math.PI * f) * 0.35;   // lifted mid-move: never through the pen
  return [pos, L(q0, q)];
}
let lastT = null, fanAngle = 0, lampGlow = 0, tAirSm = null;
const tmp = new THREE.Vector3();

function pickVision(sim) {
  if (!visSim.length) return null;
  return data.vision[idx(visSim, sim)];
}

window.renderAt = async function renderAt(t) {
  const dt = lastT == null ? 1 / 30 : Math.max(0, Math.min(0.5, t - lastT)); lastT = t;
  const sim = videoToSim(t);
  const st = state(sim);
  const sp = speedAt(t);

  // camera
  const [cp, ct] = shotAt(t);
  camera.position.set(cp[0], cp[1], cp[2]);
  camera.lookAt(ct[0], ct[1], ct[2]);

  // fan: real speed from the house model; the blades are shown slowed down (stroboscopic look avoided)
  fanAngle += dt * st.fanSpeed * 14;
  rotor.rotation.z = -fanAngle;
  const fanAlarm = st.alarms.includes("fan_stopped");
  fanRing.material.opacity = fanAlarm ? 0.55 + 0.45 * Math.sin(t * 8) : 0;

  // heat lamp: the farm's own thermostat
  lampGlow += ((st.heater ? 1 : 0) - lampGlow) * Math.min(1, dt * 3);
  bulbMat.emissiveIntensity = 0.25 + 3.2 * lampGlow;
  lampLight.intensity = 0.05 + 1.6 * lampGlow;
  glow.material.opacity = 0.05 + 0.22 * lampGlow;

  // air colour from the temperature against the age band
  if (st.t != null && st.lo != null) {
    const e = st.t < st.lo ? st.t - st.lo : st.t > st.hi ? st.t - st.hi : 0;
    const mid = (st.lo + st.hi) / 2, rel = (st.t - mid) / ((st.hi - st.lo) / 2);
    const hot = new THREE.Color(0xff7a1a), cold = new THREE.Color(0x3b82f6), ok = new THREE.Color(0x9ae6b4);
    airMat.color.copy(rel > 0 ? ok.clone().lerp(hot, Math.min(1, rel * 0.8 + Math.max(0, e))) : ok.clone().lerp(cold, Math.min(1, -rel * 0.8 - Math.min(0, e))));
    airMat.opacity = 0.015 + 0.07 * Math.min(1, Math.abs(rel) * 0.7 + Math.abs(e));
  }

  // chicks follow the simulator's flock layout (spread when hot, huddle when cold)
  const v = pickVision(sim);
  if (v && v.pts.length) {
    chicks.forEach((c, i) => { const p = v.pts[Math.min(i, v.pts.length - 1)]; c.tx = p[0]; c.tz = p[1]; });
  }
  chicks.forEach((c, i) => {
    const wob = 0.012;
    const gx = c.tx + Math.sin(t * 0.6 + c.phase) * wob, gz = c.tz + Math.cos(t * 0.5 + c.phase * 1.3) * wob;
    const k = Math.min(1, dt * 1.6);
    const ox = c.x, oz = c.z;
    c.x += (gx - c.x) * k; c.z += (gz - c.z) * k;
    c.x = Math.max(-0.36, Math.min(0.36, c.x)); c.z = Math.max(-0.26, Math.min(0.26, c.z));
    const vx = c.x - ox, vz = c.z - oz;
    if (Math.hypot(vx, vz) > 0.0004) { const h = Math.atan2(vx, vz); let d = h - c.heading; d = Math.atan2(Math.sin(d), Math.cos(d)); c.heading += d * Math.min(1, dt * 5); }
    else c.heading += Math.sin(t * 0.3 + c.phase) * dt * 0.4;
    c.obj.position.set(c.x, 0.032, c.z);
    c.obj.rotation.y = c.heading;
    const peck = Math.max(0, Math.sin(t * 2.2 + c.phase * 3)) ** 8;
    c.obj.userData.head.position.y = 0.054 - peck * 0.02; c.obj.userData.head.position.z = 0.026 + peck * 0.008;
    c.obj.userData.beak.position.y = 0.052 - peck * 0.02; c.obj.userData.beak.position.z = 0.046 + peck * 0.008;
  });

  // message pulses along the cables
  let n = 0;
  for (const pz of pulses) {
    if (pz.vt > t) break;
    const f = (t - pz.vt) / pz.dur;
    if (f < 0 || f > 1 || n >= pulsePool.length) continue;
    const m = pulsePool[n++];
    paths[pz.p].getPointAt(pz.rev ? 1 - f : f, tmp);
    m.position.copy(tmp); m.visible = true;
    m.material.color.setHex(pz.col); m.children[0].material.color.setHex(pz.col);
    const fade = Math.sin(Math.PI * f);
    m.material.opacity = 0.4 + 0.6 * fade; m.children[0].material.opacity = 0.3 * fade;
    m.scale.setScalar(pz.p === "cloud" || pz.p === "sms" ? 1.6 : 1);
  }
  for (; n < pulsePool.length; n++) pulsePool[n].visible = false;
  piAct.visible = Math.sin(t * 11) > 0.2;
  espLed.material.color.setHex(fanAlarm ? (Math.sin(t * 9) > 0 ? 0xff2222 : 0x330000) : 0x22ff66);

  // the phone gateway's screen
  let lastSms = null; for (const s of data.sms) if (s.sim <= sim) lastSms = s;
  drawSms(lastSms ? lastSms.text : "", lastSms ? Math.max(0, 1 - (t - simToVideo(lastSms.sim)) / 2.5) : 0);

  renderer.render(scene, camera);

  // ---------------------------------------------------------------- overlay
  $("clock").textContent = fmt(sim, true);
  $("date").textContent = dateTxt;
  $("speed").textContent = sp < 0.5 ? "pause" : `×${sp < 20 ? sp.toFixed(0) : Math.round(sp / 10) * 10}`;
  $("tickclock").textContent = fmt(sim, true);

  if (st.tAir != null) {
    tAirSm = st.tAir;
    $("tval").innerHTML = `${st.tAir.toFixed(1)} <small>°C</small>`;
    $("tbandv").textContent = `${st.lo.toFixed(1)} – ${st.hi.toFixed(1)} °C`;
    $("rh").textContent = `${st.rhPct.toFixed(0)} %`;
    const lo = 18, hi = 34, y = (x) => Math.max(0, Math.min(1, (x - lo) / (hi - lo)));
    $("tfill").style.height = `${y(st.tAir) * 144}px`;
    const inBand = st.tAir >= st.lo && st.tAir <= st.hi;
    $("tfill").style.background = st.tAir > st.hi ? "#f97316" : st.tAir < st.lo ? "#3b82f6" : "#34d399";
    $("tband").style.bottom = `${y(st.lo) * 146}px`; $("tband").style.height = `${(y(st.hi) - y(st.lo)) * 146}px`;
    $("tval").style.color = inBand ? "#f1f5f2" : st.tAir > st.hi ? "#fdba74" : "#93c5fd";
  }
  if (st.fanPct != null) {
    $("fan").innerHTML = `${st.fanPct.toFixed(0)} <small>%</small>`;
    $("rpm").innerHTML = fanAlarm ? `<span style="color:#f87171;font-weight:800">${st.rpm ?? 0} rpm · not turning</span>` : `${st.rpm ?? "--"} rpm (tachometer)`;
  }
  if (st.batt != null) {
    const low = st.alarms.includes("battery_low");
    $("bat").innerHTML = `<span style="color:${low ? "#fbbf24" : "#f1f5f2"}">${st.batt.toFixed(2)} <small>V</small></span> <small>${low ? "· threshold 11.1 V" : ""}</small>`;
  }
  $("alarms").innerHTML = st.alarms.length ? st.alarms.map((a) => { const [l, c] = ALARM_PILL[a] || [a, "high"]; return `<span class="pill ${c}">${l}</span>`; }).join("")
    : `<span class="pill ok">none</span>`;

  // cards
  for (const c of CARDS) {
    const el = $("sc" + c.n);
    el.className = "sc" + (t >= c.to ? " past" : t >= c.from ? " now" + (c.n === 3 || c.n === 4 ? " bad" : "") : "");
    if (t < c.from && t >= c.from - 0.0) el.style.opacity = "";
    if (t >= c.from && t < c.from + 0.4) { const k = (t - c.from) / 0.4; el.style.opacity = k; el.style.transform = `translateY(${8 * (1 - k)}px)`; } else { el.style.opacity = ""; el.style.transform = ""; }
  }
  $("strip").style.opacity = t >= CARDS[0].from - 0.5 && t < OUTRO.from ? 1 : 0;

  // subtitles
  const sub = SUBTITLES.find(([a, b]) => t >= a && t < b);
  $("subtxt").textContent = sub ? sub[2] : "";
  $("subtxt").style.display = sub ? "inline-block" : "none";

  // callouts
  const lines = []; const calls = [];
  for (const [a, b, ids] of CALLOUTS) {
    if (t < a || t >= b) continue;
    const op = Math.min(1, (t - a) / 0.5, (b - t) / 0.4);
    const pts = [];
    for (const id of ids) {
      const an = anchors[id]; if (!an) continue;
      an.getWorldPosition(tmp); tmp.project(camera);
      if (tmp.z > 1) continue;
      pts.push({ id, x: (tmp.x + 1) / 2 * VW, y: (1 - tmp.y) / 2 * VH });
    }
    if (!pts.length) continue;
    const mx = pts.reduce((s, p) => s + p.x, 0) / pts.length;
    const side = mx > VW * 0.5 ? "L" : "R";     // labels in a column on the side away from the parts
    const colX = side === "R" ? Math.min(VW - 370, Math.max(...pts.map((p) => p.x)) + 140) : Math.max(300, Math.min(...pts.map((p) => p.x)) - 480);
    pts.sort((p, q) => p.y - q.y);
    const H = 80, total = pts.length * H;
    const my = pts.reduce((s, p) => s + p.y, 0) / pts.length;
    const y0 = Math.max(24, Math.min(VH - 300 - total, my - total / 2));
    pts.forEach((p, k) => {
      const ly = y0 + k * H;
      const alert = (p.id === "fan" && fanAlarm) || (p.id === "battery" && st.alarms.includes("battery_low")) || (p.id === "phone" && lastSms && t < SMS_ALERT_UNTIL);
      calls.push(`<div class="call${alert ? " alert" : ""}" style="left:${colX}px;top:${ly}px;width:340px;opacity:${op}"><b>${PARTS[p.id][0]}</b><span>${PARTS[p.id][1]}</span></div>`);
      const ex = side === "R" ? colX : colX + 340;
      lines.push(`<circle cx="${p.x}" cy="${p.y}" r="5.5" fill="${alert ? "#dc2626" : "#16a34a"}" stroke="white" stroke-width="2.2" opacity="${op}"/>
        <polyline points="${p.x},${p.y} ${ex + (side === "R" ? -24 : 24)},${ly + 30} ${ex},${ly + 30}" fill="none" stroke="white" stroke-width="2" opacity="${op * 0.9}"/>`);
    });
  }
  $("calls").innerHTML = calls.join("");
  $("lines").innerHTML = lines.join("");

  // full-screen parts
  $("title").style.display = t < TITLE.to ? "flex" : "none";
  $("title").style.opacity = t < TITLE.to - 0.6 ? 1 : (TITLE.to - t) / 0.6;
  const archOn = t >= ARCH.from && t < ARCH.to;
  $("arch").style.display = archOn ? "flex" : "none";
  if (archOn) {
    $("arch").style.opacity = Math.min(1, (t - ARCH.from) / 0.6, (ARCH.to - t) / 0.6);
    const f = ((t - ARCH.from) % 3) / 3;
    $("archdot").setAttribute("cx", 230 + f * 880);
  }
  $("outro").style.display = t >= OUTRO.from ? "flex" : "none";
  $("outro").style.opacity = Math.min(1, (t - OUTRO.from) / 0.8);

  // the real app: the frame recorded at this farm time
  let fi = idx(frameSim, sim);
  if (frameSim[fi] > sim) fi = 0;
  const file = data.frames[fi] && data.frames[fi].file;
  const img = $("app");
  if (file && img.dataset.f !== file) {
    img.src = `/frames/${file}`; img.dataset.f = file;
    await img.decode().catch(() => {});
  }
  // the weather push: the run's own notify message (title, body), drawn as the phone shows a notification.
  // FCM is not reachable from the emulator run, so the banner is drawn here, from that message.
  const push = (data.pushes || []).find((x) => sim >= x.sim && t - simToVideo(x.sim) < 6.5);
  if (push) {
    const age = t - simToVideo(push.sim), k = Math.min(1, age / 0.35, (6.5 - age) / 0.35);
    $("push").style.display = "block";
    $("push").style.opacity = k;
    $("push").style.transform = `translateY(${-30 * (1 - k)}px)`;
    $("pushtitle").textContent = push.title;
    $("pushbody").textContent = push.body;
    $("pushtime").textContent = fmt(push.sim);
  } else $("push").style.display = "none";

  // Camera tab: its "Flock behaviour" panel comes from the SIMULATED pen, not from Ahmed's recording above it
  $("simlabel").style.display = CAMERA_TAB.some(([a, b]) => sim >= a && sim < b) ? "block" : "none";

  const tp = data.taps.filter((x) => sim >= x.sim && simToVideo(x.sim) > t - 0.7);
  $("taps").innerHTML = tp.map((x) => { const age = t - simToVideo(x.sim); const s = 0.6 + age; return `<div class="tap" style="left:${x.x / 392 * 380}px;top:${x.y / 850 * 824}px;opacity:${Math.max(0, 1 - age / 0.7)};transform:scale(${s})"></div>`; }).join("");

  // ticker: the latest real MQTT messages, newest first
  let mi = 0; { let lo = 0, hi = data.mqtt.length; while (lo < hi) { const m = (lo + hi) >> 1; if (data.mqtt[m].sim <= sim) lo = m + 1; else hi = m; } mi = lo; }
  const recent = [];
  for (let j = mi - 1; j >= 0 && recent.length < 6; j--) { const m = data.mqtt[j]; if (m.text) recent.push(m); }
  const smsNow = data.sms.filter((s) => s.sim <= sim && sim - s.sim < 240).map((s) => `<span class="s">[${fmt(s.sim, true)}] ESP32 → gateway phone: SMS (simulated) "${s.text.slice(0, 60)}…"</span>`);
  $("run").innerHTML = smsNow.concat(recent.map((m) => `<i>[${fmt(m.sim, true)}]</i> <em>${m.topic}</em> <span class="${m.hot ? "r" : ""}">${m.text}</span>`)).join("&nbsp;&nbsp;&nbsp;·&nbsp;&nbsp;&nbsp;");

  await new Promise((r) => requestAnimationFrame(() => r()));
  return true;
};
window.ready = true;
