// "Camera network" slide: the system drawn as a neural network in 3D.
// Input layer = 4 cameras (Blender model), then per-camera detectors, the Pi fusion hub, the agent,
// the ESP32 safety controller and the fan; a second branch goes to the cloud and the farmer's phone.
// Packets travel along every link with the real message names (contract v1, docs/vision-contract.md).
// stage(n) switches traffic on layer by layer; it is driven by the slide's fragments.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import camUrl from "./assets/models/security_cam.glb?url";
import hubUrl from "./assets/models/edge_hub.glb?url";
import espUrl from "./assets/models/esp32_node.glb?url";

const GREEN = 0x3ee08f, BLUE = 0x5aa8ff, AMBER = 0xffb547, RED = 0xff5b4a, INK = 0xcfe9dc;

// World layout (x = data flows left to right, like layers of a network).
const N = {
  cam9:  { p: [-7.2, 2.7, 0.6],  label: "Cam 09", kind: "cam" },
  cam10: { p: [-7.6, 0.9, -0.4], label: "Cam 10", kind: "cam" },
  cam11: { p: [-7.6, -0.9, 0.4], label: "Cam 11", kind: "cam" },
  cam12: { p: [-7.2, -2.7, -0.6], label: "Cam 12", kind: "cam" },
  det9:  { p: [-4.2, 2.1, 0.3],  label: "YOLO11n", kind: "neuron", c: BLUE },
  det10: { p: [-4.4, 0.7, -0.2], label: "", kind: "neuron", c: BLUE },
  det11: { p: [-4.4, -0.7, 0.2], label: "", kind: "neuron", c: BLUE },
  det12: { p: [-4.2, -2.1, -0.3], label: "ByteTrack", kind: "neuron", c: BLUE },
  hub:   { p: [-0.8, 0, 0],      label: "Fusion · Raspberry Pi", kind: "hub" },
  sht1:  { p: [0.6, 3.3, -0.6],  label: "SHT31 · T / RH", kind: "neuron", c: AMBER, r: 0.16 },
  sht2:  { p: [2.2, 3.5, 0.4],   label: "", kind: "neuron", c: AMBER, r: 0.16 },
  agent: { p: [2.8, 1.5, 0],     label: "Agent · L1–L3", kind: "neuron", c: GREEN, r: 0.36 },
  esp:   { p: [5.6, 1.6, 0.2],   label: "ESP32 · hard limits", kind: "esp" },
  fan:   { p: [8.0, 1.6, 0],     label: "Fan", kind: "fan" },
  cloud: { p: [2.8, -1.9, 0.2],  label: "Firebase", kind: "neuron", c: 0x7fcfb4, r: 0.3 },
  phone: { p: [5.8, -2.1, 0],    label: "Farmer app", kind: "phone" },
  sms:   { p: [8.0, -2.6, -0.4], label: "SMS gateway", kind: "neuron", c: RED, r: 0.2 },
};

// The combined deck (body data-deck="29") draws a calmer version: icons inside the nodes, a cloud for Firebase,
// short node names, softer packets and no labels on the links (the slide shows one caption per click instead).
const V2 = typeof document !== "undefined" && document.body.dataset.deck === "29";
if (V2) {
  Object.assign(N.det9, { label: "YOLO11n", r: 0.34 });
  for (const k of ["det10", "det11", "det12"]) Object.assign(N[k], { label: "", r: 0.34 });
  Object.assign(N.sht1, { label: "Sensors · T / RH", r: 0.28 });
  Object.assign(N.sht2, { r: 0.28 });
  N.hub.label = "Fusion";
  N.agent.label = "Agent · L1–L3";
  N.cloud.p = [4.5, -2.0, 0.2]; // outside the Pi box
  N.phone.p = [6.4, -2.2, 0];
  N.esp.label = "ESP32";
  Object.assign(N.cloud, { label: "Firebase · push", kind: "cloud" });
  N.sms.label = "SMS";
}
const ICONS = V2 ? { det9: "eye", det10: "eye", det11: "eye", det12: "eye", trk9: "fingerprint", trk10: "fingerprint", trk11: "fingerprint",
  trk12: "fingerprint", sht1: "thermometer-simple", sht2: "drop" } : {};

// Links: [from, to, colour, label, stage, packets per second, bend]
const L = [
  // stage 1: cameras talk to each other (cross-view association of the same bird)
  ["cam9", "cam10", BLUE, "same bird? #42 ↔ #17", 1, 0.9, 0.9],
  ["cam10", "cam11", BLUE, "", 1, 0.9, 0.9],
  ["cam11", "cam12", BLUE, "overlap handoff", 1, 0.9, 0.9],
  ["cam9", "cam12", BLUE, "", 1, 0.4, 2.2],
  // stage 2: every camera feeds its detector, detectors publish to the hub
  ["cam9", "det9", BLUE, "frames 5 Hz", 2, 2.2, 0.2],
  ["cam10", "det10", BLUE, "", 2, 2.2, 0.2],
  ["cam11", "det11", BLUE, "", 2, 2.2, 0.2],
  ["cam12", "det12", BLUE, "", 2, 2.2, 0.2],
  ["det9", "hub", BLUE, "vision/cam/9 · boxes + IDs", 2, 1.3, 0.4],
  ["det10", "hub", BLUE, "", 2, 1.3, 0.3],
  ["det11", "hub", BLUE, "", 2, 1.3, 0.3],
  ["det12", "hub", BLUE, "", 2, 1.3, 0.4],
  // stage 3: control path
  ["hub", "agent", GREEN, "fused map · huddling, at walls", 3, 1.2, 0.5],
  ["sht1", "agent", AMBER, "T / RH every 10 s", 3, 0.8, 0.3],
  ["sht2", "agent", AMBER, "", 3, 0.8, 0.3],
  ["agent", "esp", GREEN, "fan target + why", 3, 1.0, 0.4],
  ["esp", "fan", GREEN, "PWM · tachometer", 3, 1.8, 0.2],
  // stage 4: the farmer
  ["hub", "cloud", RED, "health event + 10 s clip", 4, 0.8, -0.5],
  ["cloud", "phone", RED, "push · red box", 4, 0.9, -0.4],
  ["esp", "sms", RED, "", 4, 0.0, 0.3],
  ["phone", "sms", RED, "no ack → SMS ×3", 4, 0.5, -0.3],
];

// Combined deck: the wiring as built (docs/system-overview.md, docs/multi-camera.md).
// Each camera's pipeline is YOLO11n (finds the birds) then ByteTrack (keeps one ID per bird); the probes are
// wired to the ESP32, which forwards T / RH to the agent; the ESP32, not the app, sends the SMS. Cameras only
// report to the Pi, where fusion links overlapping views (docs/multi-camera.md).
if (V2) {
  const trk = { trk9: [-2.5, 1.6, 0.2], trk10: [-2.6, 0.55, -0.1], trk11: [-2.6, -0.55, 0.1], trk12: [-2.5, -1.6, -0.2] };
  for (const [k, p] of Object.entries(trk)) N[k] = { p, label: k === "trk9" ? "ByteTrack" : "", kind: "neuron", c: BLUE, r: 0.28 };
  Object.assign(N.det9, { label: "YOLO11n" });
  N.sht1.p = [4.7, 3.7, -0.4];
  N.sht2.p = [6.4, 3.8, 0.3];
  const drop = (a, b) => { const i = L.findIndex((l) => l[0] === a && l[1] === b); if (i >= 0) L.splice(i, 1); };
  for (const c of ["9", "10", "11", "12"]) {
    drop("det" + c, "hub");
    L.push(["det" + c, "trk" + c, BLUE, "", 2, 1.6, 0.15], ["trk" + c, "hub", BLUE, "", 2, 1.3, 0.3]);
  }
  drop("sht1", "agent"); drop("sht2", "agent"); drop("phone", "sms");
  // Cameras do not talk to each other: drop the camera-to-camera links; click 1 is now camera -> detector.
  drop("cam9", "cam10"); drop("cam10", "cam11"); drop("cam11", "cam12"); drop("cam9", "cam12");
  for (const l of L) if (l[0].startsWith("cam") && l[1].startsWith("det")) l[4] = 1;
  L.push(["sht1", "esp", AMBER, "", 3, 0.8, 0.2], ["sht2", "esp", AMBER, "", 3, 0.8, 0.2], ["esp", "agent", AMBER, "", 3, 0.8, -0.6]);
  L.find((l) => l[0] === "esp" && l[1] === "sms")[5] = 0.6;
}

export function initNet(el) {
  const W = () => el.clientWidth || 1640, H = () => el.clientHeight || 720;
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.setClearColor(0x000000, 0);
  el.appendChild(renderer.domElement);
  Object.assign(renderer.domElement.style, { position: "absolute", inset: "0", width: "100%", height: "100%" });
  const labels = document.createElement("div");
  labels.className = "net-labels";
  el.appendChild(labels);

  const scene = new THREE.Scene();
  const cam = new THREE.PerspectiveCamera(34, 1, 0.1, 100);
  scene.add(new THREE.HemisphereLight(0xbfffe0, 0x020403, 0.7));
  const key = new THREE.DirectionalLight(0xffffff, 1.6); key.position.set(-4, 8, 8); scene.add(key);
  const rim = new THREE.PointLight(GREEN, 40, 30, 1.6); rim.position.set(3, 3, -4); scene.add(rim);

  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, cam));
  const bloom = new UnrealBloomPass(new THREE.Vector2(1024, 576), V2 ? 0.38 : 0.6, 0.45, 0.32);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());

  const V = (k) => new THREE.Vector3(...N[k].p);
  const nodes = {};
  const glowMat = (c) => new THREE.MeshBasicMaterial({ color: c });

  // Neurons: a bright core plus a faint shell.
  for (const [k, n] of Object.entries(N)) {
    const g = new THREE.Group();
    g.position.copy(V(k));
    if (n.kind === "neuron") {
      const r = n.r || 0.24;
      g.add(new THREE.Mesh(new THREE.SphereGeometry(r, 32, 16), glowMat(n.c)));
      g.add(new THREE.Mesh(new THREE.SphereGeometry(r * 1.9, 32, 16), new THREE.MeshBasicMaterial({ color: n.c, transparent: true, opacity: 0.08, depthWrite: false })));
    } else if (n.kind === "cloud") {
      // A cloud: a few overlapping spheres, flattened at the bottom.
      const m = new THREE.MeshBasicMaterial({ color: 0x9fe6c9 });
      for (const [x, y, r] of [[-0.42, -0.08, 0.26], [-0.12, 0.12, 0.36], [0.26, 0.06, 0.3], [0.5, -0.1, 0.2], [0.05, -0.14, 0.26]]) {
        const b = new THREE.Mesh(new THREE.SphereGeometry(r, 24, 12), m); b.position.set(x, y, 0); b.scale.z = 0.7; g.add(b);
      }
    } else if (n.kind === "fan") {
      const blades = new THREE.Group();
      for (let i = 0; i < 5; i++) {
        const b = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.62, 0.04), new THREE.MeshStandardMaterial({ color: 0x1b2a24, metalness: 0.6, roughness: 0.3 }));
        b.position.y = 0.3; const arm = new THREE.Group(); arm.add(b); arm.rotation.z = (i / 5) * Math.PI * 2; blades.add(arm);
      }
      blades.add(new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.1, 24).rotateX(Math.PI / 2), glowMat(GREEN)));
      const ringM = new THREE.Mesh(new THREE.TorusGeometry(0.72, 0.03, 12, 64), glowMat(GREEN));
      g.add(blades, ringM); g.rotation.y = -0.5; g.userData.blades = blades;
    } else if (n.kind === "phone") {
      const body = new THREE.Mesh(new THREE.BoxGeometry(0.62, 1.2, 0.07), new THREE.MeshStandardMaterial({ color: 0x0c1411, metalness: 0.7, roughness: 0.3 }));
      const screen = new THREE.Mesh(new THREE.PlaneGeometry(0.54, 1.08), glowMat(0x0f2a20)); screen.position.z = 0.04;
      const alert = new THREE.Mesh(new THREE.PlaneGeometry(0.44, 0.18), glowMat(RED)); alert.position.set(0, 0.32, 0.045);
      g.add(body, screen, alert); g.rotation.y = -0.4; g.userData.alert = alert;
    }
    scene.add(g);
    nodes[k] = g;
  }

  // Blender models: cameras, the Pi hub and the ESP32 board.
  const loader = new GLTFLoader();
  const edgeMat = new THREE.LineBasicMaterial({ color: GREEN, transparent: true, opacity: 0.35 });
  const dress = (root, scale) => {
    root.scale.setScalar(scale);
    root.traverse((o) => {
      if (!o.isMesh) return;
      if (!/Glass|LED|Led/.test(o.name)) o.add(new THREE.LineSegments(new THREE.EdgesGeometry(o.geometry, 35), edgeMat));
    });
    return root;
  };
  loader.load(camUrl, (g) => {
    ["cam9", "cam10", "cam11", "cam12"].forEach((k) => {
      const c = dress(g.scene.clone(true), 1.5);
      c.rotation.y = 0; // lens looks down +X: straight into the network
      c.rotation.z = -0.12;
      nodes[k].add(c);
    });
  });
  loader.load(hubUrl, (g) => { const h = dress(g.scene, 1.6); h.rotation.set(0.35, -0.5, 0); nodes.hub.add(h); });
  loader.load(espUrl, (g) => { const e = dress(g.scene, 1.4); e.rotation.set(0.5, -0.4, 0); nodes.esp.add(e); });

  // Combined deck: a dashed outline for the Raspberry Pi. Detection, tracking, fusion and the agent (all three
  // levels) run on it; the cameras, probes, ESP32, fan and cloud are outside.
  const piBox = V2 ? (() => {
    const [x0, x1, y0, y1] = [-5.0, 3.7, -2.75, 2.75];
    const g = new THREE.BufferGeometry().setFromPoints([[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]].map(([x, y]) => new THREE.Vector3(x, y, 0)));
    const line = new THREE.Line(g, new THREE.LineDashedMaterial({ color: BLUE, dashSize: 0.18, gapSize: 0.14, transparent: true, opacity: 0.55 }));
    line.computeLineDistances();
    scene.add(line);
    return new THREE.Vector3(x0 + 1.25, y1, 0);
  })() : null;

  // Faint dense mesh between cameras and detectors: the "fully connected" look of a network.
  {
    const pts = [];
    for (const a of ["cam9", "cam10", "cam11", "cam12"]) for (const b of ["det9", "det10", "det11", "det12"]) pts.push(V(a), V(b));
    for (const a of ["det9", "det10", "det11", "det12"]) for (const b of ["hub", "agent"]) pts.push(V(a), V(b));
    const g = new THREE.BufferGeometry().setFromPoints(pts);
    scene.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: GREEN, transparent: true, opacity: 0.05 })));
  }

  // Links as curves, packets as small glowing spheres travelling along them.
  const packetGeo = new THREE.SphereGeometry(V2 ? 0.055 : 0.075, 12, 8);
  const packetMat = (c) => (V2 ? glowMat(new THREE.Color(c).multiplyScalar(0.55)) : glowMat(c));
  const links = L.map(([a, b, c, label, stage, rate, bend]) => {
    const pa = V(a), pb = V(b);
    const mid = pa.clone().lerp(pb, 0.5); mid.y += bend; mid.z += bend * 0.4;
    const curve = new THREE.QuadraticBezierCurve3(pa, mid, pb);
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve.getPoints(48)),
      new THREE.LineBasicMaterial({ color: c, transparent: true, opacity: 0.0 }));
    scene.add(line);
    const n = Math.max(1, Math.round(rate * 2.2));
    const packets = Array.from({ length: n }, (_, i) => {
      const m = new THREE.Mesh(packetGeo, packetMat(c)); m.visible = false; scene.add(m);
      return { m, off: i / n };
    });
    let tag = null;
    if (label && !V2) { tag = document.createElement("div"); tag.className = "net-tag"; tag.textContent = label; tag.style.color = "#" + c.toString(16).padStart(6, "0"); labels.appendChild(tag); }
    return { curve, line, packets, rate, stage, tag, on: 0 };
  });

  let piTag = null;
  if (piBox) { piTag = document.createElement("div"); piTag.className = "net-node net-pi"; piTag.textContent = "Raspberry Pi 4 · edge"; labels.appendChild(piTag); }
  const nodeTags = Object.entries(N).filter(([, n]) => n.label).map(([k, n]) => {
    const t = document.createElement("div"); t.className = "net-node"; t.textContent = n.label; labels.appendChild(t);
    return { k, t, kind: n.kind };
  });

  const icons = Object.entries(ICONS).map(([k, name]) => {
    const t = document.createElement("i"); t.className = `ph-light ph-${name} net-ico`; labels.appendChild(t);
    return { k, t };
  });

  let stage = 0;
  const v = new THREE.Vector3();
  function place(el2, p, dy = 0) {
    v.copy(p).project(cam);
    el2.style.transform = `translate(-50%, -50%) translate(${((v.x + 1) / 2) * W()}px, ${((1 - v.y) / 2) * H() + dy}px)`;
  }

  function resize() {
    renderer.setSize(W(), H(), false);
    composer.setSize(W(), H());
    cam.aspect = W() / H();
    cam.updateProjectionMatrix();
  }
  window.addEventListener("resize", resize);
  resize();

  let running = false, t0 = performance.now();
  function frame(now) {
    if (!running) return;
    const t = (now - t0) / 1000;
    // Slow drift of the viewpoint so the depth reads.
    cam.position.set(0.3 + Math.sin(t * 0.12) * 2.0, 1.2 + Math.sin(t * 0.09) * 0.4, 21);
    cam.lookAt(0.3, 1.5, 0);
    nodes.fan.userData.blades && (nodes.fan.userData.blades.rotation.z = -t * (stage >= 3 ? 9 : 1.2));
    if (nodes.phone.userData.alert) nodes.phone.userData.alert.visible = stage >= 4 && Math.sin(t * 6) > -0.2;
    for (const l of links) {
      const target = stage >= l.stage ? 1 : 0;
      l.on += (target - l.on) * 0.06;
      l.line.material.opacity = 0.08 + 0.42 * l.on;
      for (const p of l.packets) {
        const u = (t * l.rate * 0.35 + p.off) % 1;
        p.m.visible = l.on > 0.5 && l.rate > 0;
        if (p.m.visible) p.m.position.copy(l.curve.getPoint(u));
      }
      if (l.tag) { place(l.tag, l.curve.getPoint(0.42), -18); l.tag.style.opacity = l.on; }
    }
    for (const nt of nodeTags) {
      const r = N[nt.k].r || 0.24;
      const dy = nt.kind === "cam" ? -58 : nt.kind === "hub" || nt.kind === "esp" ? 56 : nt.kind === "phone" ? 66 : nt.kind === "fan" ? 64 : nt.k.startsWith("sht") ? -36 : 26 + r * 70;
      place(nt.t, nodes[nt.k].position, dy);
    }
    for (const ic of icons) place(ic.t, nodes[ic.k].position, 0);
    if (piTag) place(piTag, piBox, 0);
    composer.render();
    requestAnimationFrame(frame);
  }
  return {
    start() { if (!running) { running = true; resize(); requestAnimationFrame(frame); } },
    stop() { running = false; },
    stage(n) { stage = n; },
  };
}
