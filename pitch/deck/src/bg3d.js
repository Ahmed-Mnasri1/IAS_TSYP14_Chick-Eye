// Background layer: security cameras (modelled in Blender, pitch/blender/make_assets.py)
// float over a dim flock. Each slide moves the viewing rig to its own angle.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { gsap } from "gsap";
// ?url: Vite inlines these as data URIs in the build, so the deck also opens from a local file.
import chickenUrl from "./assets/models/chicken.glb?url";
import camUrl from "./assets/models/security_cam.glb?url";

const GREEN = 0x3ee08f;
const BLUE = 0x5aa8ff;

const RIGS = {
  hook:    { p: [0, 0.6, 9],    l: [0, -0.5, -4] },
  problem: { p: [-3.5, 1.6, 7.5], l: [1, -1, -5] },
  trad:    { p: [3.2, 0.2, 7.5], l: [-1, -1.2, -5] },
  intro:   { p: [0, 3.2, 9.5],  l: [0, -2.4, -5] },
  how:     { p: [-2.4, -0.4, 6.5], l: [2, 0, -6] },
  diff:    { p: [2.4, 2.2, 7.5], l: [-2, -1, -6] },
  live:    { p: [0, 7, 7],      l: [0, -4, -5] },
  fail:    { p: [-4.4, 1, 6.5], l: [0, -0.5, -6] },
  video:   { p: [0, 7, 7],      l: [0, -4, -5] },
  cost:    { p: [4.2, 1.2, 7.5], l: [0, -1, -6] },
  lim:     { p: [-1.2, -1.2, 7.5], l: [0.5, 0, -6] },
  impact:  { p: [0, 1.6, 10.5], l: [0, -0.5, -8] },
  close:   { p: [0, 0.4, 12],   l: [0, -0.4, -6] },
  // Second pass: cover, part dividers (each dives towards a different camera) and the new slides.
  cover:   { p: [-2.6, 1.4, 10.5], l: [1.5, -1, -6] },
  div1:    { p: [-6.2, 2.4, -1.5], l: [-7.5, 2.6, -6] },
  div2:    { p: [5.6, 3.0, -3.8],  l: [6.8, 3.2, -8] },
  div3:    { p: [-1.8, 3.4, -6.5], l: [-3.2, 3.8, -11] },
  div4:    { p: [2.8, 0.6, -0.5],  l: [3.8, -1.5, -4.5] },
  div5:    { p: [-4.8, -0.4, 0.5], l: [-6, -1, -3.5] },
  div6:    { p: [7.2, 0.4, -7.5],  l: [8.5, 0, -12] },
  div7:    { p: [0, 5.0, -10],     l: [0.6, 4.6, -15] },
  signals: { p: [0, 8, 4],         l: [0, -4.2, -6] },
  net:     { p: [0, 1, 14],        l: [0, 0, -6] },
  pipe:    { p: [-3, 2.5, 7],      l: [1, -2, -6] },
  models:  { p: [3, -0.5, 7],      l: [-1, 0, -6] },
  fusion:  { p: [0, 9, 3],         l: [0, -4.2, -6] },
  edge:    { p: [-3.5, 0.5, 6.5],  l: [1, -0.5, -6] },
  layers:  { p: [2, -1.5, 7],      l: [-1, 0.5, -6] },
  sick:    { p: [2.5, 2.5, 4.5],   l: [1, -4, -6] },
  honest:  { p: [-2.5, 1.5, 7],    l: [0, -1, -6] },
  flow:    { p: [-3, 2, 7.5],      l: [1, -1, -6] },
  phones:  { p: [0, 0.5, 11],      l: [0, 0, -6] },
  bmc:     { p: [4, 1, 8],         l: [0, -1, -6] },
  road:    { p: [0, 2, 11],        l: [0, 0, -9] },
};

export function initBackground(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
  renderer.setClearColor(0x040706, 1);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x040706, 0.055);

  const cam = new THREE.PerspectiveCamera(42, 1, 0.1, 120);
  const look = new THREE.Vector3(0, 0, -4);
  const rig = { px: 0, py: 0.6, pz: 9, lx: 0, ly: -0.5, lz: -4 };

  scene.add(new THREE.HemisphereLight(0x9fffd0, 0x020403, 0.35));
  const key = new THREE.DirectionalLight(0xffffff, 1.6);
  key.position.set(-6, 10, 6);
  scene.add(key);
  const rimG = new THREE.PointLight(GREEN, 30, 30, 1.6);
  rimG.position.set(6, 2, -2);
  scene.add(rimG);
  const rimB = new THREE.PointLight(BLUE, 24, 30, 1.6);
  rimB.position.set(-7, -1, -6);
  scene.add(rimB);

  // Floor: a dot lattice, like a calibration grid seen at night.
  const FLOOR_Y = -4.2;
  {
    const pts = [];
    for (let x = -30; x <= 30; x += 0.9) for (let z = -40; z <= 8; z += 0.9) pts.push(x, FLOOR_Y, z);
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
    scene.add(new THREE.Points(g, new THREE.PointsMaterial({ color: GREEN, size: 0.035, transparent: true, opacity: 0.45 })));
  }

  const cams = [];
  const loader = new GLTFLoader();

  // The flock below: instanced chickens from the demo-box model.
  loader.load(chickenUrl, (gltf) => {
    let geo = null;
    gltf.scene.traverse((o) => { if (o.isMesh && !geo) geo = o.geometry; });
    if (!geo) return;
    const N = 90;
    const mat = new THREE.MeshStandardMaterial({ color: 0x5f5c48, roughness: 0.9, metalness: 0 });
    const inst = new THREE.InstancedMesh(geo, mat, N);
    const m = new THREE.Matrix4();
    const rnd = mulberry(7);
    for (let i = 0; i < N; i++) {
      const a = rnd() * Math.PI * 2, r = Math.sqrt(rnd()) * 6.5;
      const x = Math.cos(a) * r * 1.5, z = -6 + Math.sin(a) * r * 0.8;
      const s = 0.38 + rnd() * 0.1;
      m.compose(new THREE.Vector3(x, FLOOR_Y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(-Math.PI / 2 * 0, rnd() * 6.28, 0)), new THREE.Vector3(s, s, s));
      inst.setMatrixAt(i, m);
    }
    scene.add(inst);
  });

  loader.load(camUrl, (gltf) => {
    const src = gltf.scene;
    const bodyMat = new THREE.MeshStandardMaterial({ color: 0x0c1411, metalness: 0.75, roughness: 0.32 });
    const glassMat = new THREE.MeshBasicMaterial({ color: GREEN });
    const edgeMat = new THREE.LineBasicMaterial({ color: GREEN, transparent: true, opacity: 0.22 });
    src.traverse((o) => {
      if (!o.isMesh) return;
      const glow = /Glass|LED/.test(o.name) || /Glass/.test(o.material?.name || "");
      o.material = glow ? glassMat : bodyMat;
      if (!glow) o.add(new THREE.LineSegments(new THREE.EdgesGeometry(o.geometry, 35), edgeMat));
    });

    const rnd = mulberry(42);
    const SPOTS = [
      [-7.5, 2.6, -6], [6.8, 3.2, -8], [-3.2, 3.8, -11], [3.8, 1.2, -4.5], [-6, -0.6, -3.5],
      [8.5, -0.2, -12], [0.6, 4.6, -15], [-10, 1.6, -14], [10.5, 3.4, -5.5],
    ];
    SPOTS.forEach((pos, i) => {
      const holder = new THREE.Group();
      const c = src.clone(true);
      c.scale.setScalar(1.25);
      holder.add(c);
      holder.add(frustum(i % 3 === 0 ? BLUE : GREEN));
      holder.position.set(...pos);
      scene.add(holder);
      cams.push({ g: holder, base: new THREE.Vector3(...pos), ph: rnd() * 10, sp: 0.25 + rnd() * 0.3, yaw0: 0 });
    });
    // Point every camera at the flock.
    const target = new THREE.Vector3(0, FLOOR_Y, -6);
    cams.forEach((c) => {
      c.g.lookAt(target);
      c.g.rotateY(-Math.PI / 2); // the model looks down +X; lookAt aims -Z
      c.q0 = c.g.quaternion.clone();
    });
  });

  function frustum(color) {
    const d = 5.5, w = 2.2, h = 1.3, o = new THREE.Vector3(0.48, 0, 0);
    const c = [[d, w, h], [d, -w, h], [d, -w, -h], [d, w, -h]].map(([x, y, z]) => new THREE.Vector3(x, z, y));
    const pts = [];
    c.forEach((p) => pts.push(o, p));
    for (let i = 0; i < 4; i++) pts.push(c[i], c[(i + 1) % 4]);
    const g = new THREE.BufferGeometry().setFromPoints(pts);
    return new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.13, blending: THREE.AdditiveBlending, depthWrite: false }));
  }

  // Gentle pointer parallax.
  const ptr = { x: 0, y: 0, tx: 0, ty: 0 };
  window.addEventListener("pointermove", (e) => {
    ptr.tx = (e.clientX / window.innerWidth - 0.5) * 2;
    ptr.ty = (e.clientY / window.innerHeight - 0.5) * 2;
  });

  function resize() {
    const w = window.innerWidth, h = window.innerHeight;
    renderer.setSize(w, h, false);
    cam.aspect = w / h;
    cam.updateProjectionMatrix();
  }
  window.addEventListener("resize", resize);
  resize();

  const clock = new THREE.Clock();
  const q = new THREE.Quaternion();
  const yAxis = new THREE.Vector3(0, 1, 0);
  function frame() {
    const t = clock.getElapsedTime();
    ptr.x += (ptr.tx - ptr.x) * 0.03;
    ptr.y += (ptr.ty - ptr.y) * 0.03;
    for (const c of cams) {
      c.g.position.set(c.base.x + Math.sin(t * c.sp + c.ph) * 0.35, c.base.y + Math.sin(t * c.sp * 1.3 + c.ph) * 0.25, c.base.z);
      // A slow PTZ-style pan around the aim.
      q.setFromAxisAngle(yAxis, Math.sin(t * 0.22 + c.ph) * 0.28);
      c.g.quaternion.copy(c.q0).premultiply(q);
    }
    cam.position.set(rig.px + ptr.x * 0.5, rig.py - ptr.y * 0.3, rig.pz);
    look.set(rig.lx, rig.ly, rig.lz);
    cam.lookAt(look);
    renderer.render(scene, cam);
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  return {
    goTo(name, dim) {
      const r = RIGS[name] || RIGS.hook;
      gsap.to(rig, { px: r.p[0], py: r.p[1], pz: r.p[2], lx: r.l[0], ly: r.l[1], lz: r.l[2], duration: 2.4, ease: "power3.inOut", overwrite: true });
      canvas.classList.toggle("dim", !!dim);
    },
  };
}

function mulberry(a) {
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
