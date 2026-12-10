// Chick-Eye · X-ray twin loop (film 4). 12 s, seamless: every motion has a period that divides 12 s.
// Left: the real broiler-house section (solid). Right: its digital twin, drawn as an X-ray hologram that
// sees (camera cones), listens (sensor pulses), tracks (every bird + trail) and predicts (fan B in amber).
// The flock is the real MVBroTrack sample (assets/twin_data.js), played forward then back (ping-pong).
(function () {
  const W = 1920, H = 1080, LOOP = 12, TAU = Math.PI * 2;
  const clamp01 = (x) => Math.max(0, Math.min(1, x));
  const lerp = (a, b, u) => a + (b - a) * u;
  const frac = (x) => ((x % 1) + 1) % 1;
  function mulberry32(a) { return function () { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  const THREE = window.THREE;

  // ---------- House section, local metres (long axis = x) ----------
  const BX = 6.5, BZ = 3.2, WALL = 2.4, PEAK = 3.7;
  const CAMX = [-3.9, -1.3, 1.3, 3.9], CAMY = 3.0, FHX = 1.65, FHZ = 2.95;
  const FAN = [[6.42, 1.3, -1.45], [6.42, 1.3, 1.45]];
  const DHT = [-6.3, 1.7, -0.8], CAB = [-6.25, 1.25, -2.2];
  // Where the two houses stand, and how they turn
  const REAL = { pos: [-6.6, 0, 3.4], rot: 0.5 }, TWIN = { pos: [6.6, 0, -3.4], rot: 0.5 };

  // ---------- Flock: real tracks, ping-pong over the loop ----------
  const TD = window.TWIN, NB = TD.birds.length, S = TD.info.samples, HZ = TD.info.hz;
  const SPAN = Math.min(S - 2, 34);                       // samples used (≈ 6.8 s of real walking)
  const PICK = TD.birds.findIndex((b) => b.id === TD.info.pick);
  const sAt = (t) => SPAN * (1 - Math.cos(TAU * t / LOOP)) / 2;
  function rawAt(i, s) { const p = TD.birds[i].p, k = Math.min(S - 2, Math.floor(s)), f = s - k; return [lerp(p[k * 2], p[k * 2 + 2], f), lerp(p[k * 2 + 1], p[k * 2 + 3], f)]; }
  const heads = new Float32Array(NB);
  function birdAt(i, t) {
    const a = rawAt(i, sAt(t)), b = rawAt(i, sAt(t + 0.4));
    const dx = b[0] - a[0], dz = b[1] - a[1];
    if (Math.hypot(dx, dz) > 0.004) heads[i] = Math.atan2(-dz, dx);
    return { x: a[0], z: a[1], h: heads[i] };
  }

  // ---------- Camera tour (12 s, starts and ends on the wide shot, so the loop is seamless) ----------
  // shots: wide → real house cameras (SEES) → twin sensor cabinet (LISTENS, Pi goes down here) → twin fan B (PREDICTS) → wide
  const cam = new THREE.PerspectiveCamera(34, W / H, 0.1, 200);
  const toWorld = (pl, l) => { const c = Math.cos(pl.rot), s = Math.sin(pl.rot); return [pl.pos[0] + l[0] * c + l[2] * s, l[1], pl.pos[2] - l[0] * s + l[2] * c]; };
  const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
  const SHOTS = {
    wide: { look: [6.0, 0.4, -0.8], pos: [6.4, 20, 41.5], off: 0 },
    cams: { look: toWorld(REAL, [0, 1.9, 0.2]), pos: add(toWorld(REAL, [0, 1.9, 0.2]), [4.2, 8.6, 14.5]), off: 1 },
    cab:  { look: toWorld(TWIN, [-5.6, 1.4, -1.4]), pos: add(toWorld(TWIN, [-5.6, 1.4, -1.4]), [2.6, 5.4, 10.5]), off: -0.2 },
    fan:  { look: toWorld(TWIN, [6.0, 1.3, 1.2]), pos: add(toWorld(TWIN, [6.0, 1.3, 1.2]), [8.6, 4.4, 9.0]), off: 1 },
  };
  // [time, shot]: holds between equal shots, smooth moves between different ones
  const KEYS = [[0, "wide"], [1.3, "wide"], [2.3, "cams"], [3.9, "cams"], [4.9, "cab"], [7.5, "cab"], [8.5, "fan"], [10.2, "fan"], [11.3, "wide"], [12, "wide"]];
  const ease = (x) => x * x * x * (x * (x * 6 - 15) + 10);
  // weight of each shot at time t (sums to 1); used by the camera and by the callouts
  function shotW(t) {
    const m = ((t % LOOP) + LOOP) % LOOP, w = { wide: 0, cams: 0, cab: 0, fan: 0 };
    for (let k = 0; k < KEYS.length - 1; k++) {
      const [t0, a] = KEYS[k], [t1, b] = KEYS[k + 1];
      if (m >= t0 && m <= t1) { const u = a === b ? 0 : ease((m - t0) / (t1 - t0)); w[a] += 1 - u; w[b] += u; return w; }
    }
    w.wide = 1; return w;
  }
  const P = new THREE.Vector3(), L = new THREE.Vector3();
  function aim(t) {
    const w = shotW(t), p = TAU * t / LOOP; P.set(0, 0, 0); L.set(0, 0, 0); let off = 0;
    for (const k in w) { const S = SHOTS[k]; P.x += S.pos[0] * w[k]; P.y += S.pos[1] * w[k]; P.z += S.pos[2] * w[k]; L.x += S.look[0] * w[k]; L.y += S.look[1] * w[k]; L.z += S.look[2] * w[k]; off += S.off * w[k]; }
    // a slow drift on top, periodic in 12 s
    P.x += 0.5 * Math.sin(p); P.y += 0.25 * Math.sin(2 * p); P.z += 0.4 * Math.cos(p);
    cam.position.copy(P); cam.lookAt(L);
    // in close-ups, push the subject left so it sits clear of the chart column
    cam.setViewOffset(W, H, 300 * off, 0, W, H);
    cam.updateMatrixWorld();
  }
  const piDown = (t) => { const m = ((t % LOOP) + LOOP) % LOOP; return m >= 5.5 && m < 7.6; };
  const groups = {};
  const tmp = new THREE.Vector3();
  // screen position of a local point of the real ("r") or twin ("t") house
  function project(which, local, t) {
    aim(t);
    const g = groups[which]; g.updateMatrixWorld();
    tmp.set(local[0], local[1], local[2]).applyMatrix4(g.matrixWorld).project(cam);
    return { x: (tmp.x + 1) / 2 * W, y: (1 - tmp.y) / 2 * H };
  }

  function canvasTex(w, h, paint) { const c = document.createElement("canvas"); c.width = w; c.height = h; paint(c.getContext("2d"), w, h); return new THREE.CanvasTexture(c); }
  const glowT = () => canvasTex(64, 64, (x) => { const g = x.createRadialGradient(32, 32, 0, 32, 32, 32); g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(0.3, "rgba(255,255,255,.4)"); g.addColorStop(1, "rgba(255,255,255,0)"); x.fillStyle = g; x.fillRect(0, 0, 64, 64); });
  const ringT = () => canvasTex(128, 128, (x) => { x.strokeStyle = "rgba(255,255,255,1)"; x.lineWidth = 6; x.beginPath(); x.arc(64, 64, 56, 0, TAU); x.stroke(); });

  let B = null;
  function build(stage) {
    const renderer = window.__xrRenderer || (window.__xrRenderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }));
    renderer.setPixelRatio(1); renderer.setSize(W, H, false);
    renderer.setClearColor(0x010304, 1);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.15;
    renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    stage.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.fog = new THREE.Fog(0x010304, 30, 62);
    scene.add(new THREE.HemisphereLight(0xdff3ff, 0x020406, 0.55));
    const key = new THREE.DirectionalLight(0xfff0dc, 1.6); key.position.set(-14, 16, 12); scene.add(key);
    key.target.position.set(REAL.pos[0], 0, REAL.pos[2]); scene.add(key.target);
    key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0004; key.shadow.normalBias = 0.02;
    Object.assign(key.shadow.camera, { left: -11, right: 11, top: 11, bottom: -11, near: 1, far: 60 }); key.shadow.camera.updateProjectionMatrix();
    const rim = new THREE.DirectionalLight(0x5ad8ff, 1.1); rim.position.set(10, 6, -6); scene.add(rim);
    const glow = glowT(), ring = ringT();
    const CY = 0x5ad8ff, AMB = 0xffb547;

    // ground: dark floor + a wide faint grid + a blue pool of light under the twin
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(120, 120), new THREE.MeshStandardMaterial({ color: 0x030709, roughness: 0.9 }));
    ground.rotation.x = -Math.PI / 2; ground.position.y = -0.02; ground.receiveShadow = true; scene.add(ground);
    const gl = []; for (let k = -40; k <= 40; k += 1.5) { gl.push(k, 0, -40, k, 0, 40); gl.push(-40, 0, k, 40, 0, k); }
    const gg = new THREE.BufferGeometry(); gg.setAttribute("position", new THREE.Float32BufferAttribute(gl, 3));
    scene.add(new THREE.LineSegments(gg, new THREE.LineBasicMaterial({ color: 0x1d4a5c, transparent: true, opacity: 0.32 })));
    const pool = new THREE.Sprite(new THREE.SpriteMaterial({ map: glow, color: 0x1e7fb0, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false }));
    pool.scale.set(26, 13, 1); pool.position.set(TWIN.pos[0], 0.05, TWIN.pos[2]); scene.add(pool);

    // vertical light rays behind the twin
    const rayTex = canvasTex(8, 256, (x) => { const g = x.createLinearGradient(0, 256, 0, 0); g.addColorStop(0, "rgba(90,216,255,.9)"); g.addColorStop(0.5, "rgba(90,216,255,.18)"); g.addColorStop(1, "rgba(90,216,255,0)"); x.fillStyle = g; x.fillRect(0, 0, 8, 256); });
    const rays = []; const rr = mulberry32(5);
    for (let k = 0; k < 26; k++) {
      const w = 0.08 + rr() * 0.5, h = 7 + rr() * 9;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: rayTex, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
      m.position.set(TWIN.pos[0] - 9 + rr() * 20, h / 2, TWIN.pos[2] - 7 - rr() * 5); scene.add(m);
      rays.push({ m, base: 0.12 + rr() * 0.3, ph: rr(), n: 1 + Math.floor(rr() * 3) });
    }

    const M = (c, o = {}) => new THREE.MeshStandardMaterial(Object.assign({ color: c, roughness: 0.8, metalness: 0.05 }, o));
    // edges are pushed above 1.0 so the bloom pass picks them up
    const edgeMat = (c, o) => { const m = new THREE.LineBasicMaterial({ color: c, transparent: true, opacity: o, blending: THREE.AdditiveBlending, depthWrite: false }); m.color.multiplyScalar(1.35); return m; };
    // hologram faces: fresnel rim, fine scan lines and a bright band rising every 4 s (period divides the 12 s loop)
    const HOLO_T = { value: 0 };
    const holoMat = (c, o) => new THREE.ShaderMaterial({
      uniforms: { time: HOLO_T, color: { value: new THREE.Color(c) }, op: { value: o } },
      vertexShader: "varying vec3 vN; varying vec3 vV; varying vec3 vW; void main(){ vN = normalize(normalMatrix * normal); vec4 mv = modelViewMatrix * vec4(position, 1.0); vV = normalize(-mv.xyz); vW = (modelMatrix * vec4(position, 1.0)).xyz; gl_Position = projectionMatrix * mv; }",
      fragmentShader: "uniform float time; uniform vec3 color; uniform float op; varying vec3 vN; varying vec3 vV; varying vec3 vW; void main(){ float f = pow(1.0 - abs(dot(normalize(vN), normalize(vV))), 2.2); float lines = 0.75 + 0.25 * step(0.5, fract(vW.y * 9.0)); float yb = fract(time / 4.0) * 6.0 - 1.0; float band = exp(-pow((vW.y - yb) * 2.2, 2.0)); vec3 c = color * ((0.1 + 1.5 * f) * lines + band * 0.6); gl_FragColor = vec4(c, clamp((0.1 + 1.2 * f + band * 0.8) * op * 3.5, 0.0, 1.0)); }",
      transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
    const ghostMat = (c, o) => new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: o, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });

    // One builder, two looks: solid meshes for the real house, edges + ghost faces for the twin.
    function makeHouse(isTwin, place) {
      const g = new THREE.Group(); g.position.set(...place.pos); g.rotation.y = place.rot; scene.add(g);
      const parts = { g, fanBlades: [], fanEdges: [] };
      const put = (geo, mat, x, y, z, parent = g, opt = {}) => {
        let o;
        if (!isTwin) { o = new THREE.Mesh(geo, mat); o.castShadow = true; o.receiveShadow = true; }
        else {
          o = new THREE.Group();
          const c = opt.color || CY;
          const e = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 25), edgeMat(c, opt.edge ?? 0.85)); o.add(e);
          if (opt.ghost !== 0) o.add(new THREE.Mesh(geo, holoMat(c, opt.ghost ?? 0.045)));
          o.userData.edges = e;
        }
        o.position.set(x, y, z); parent.add(o); return o;
      };
      // floor
      if (!isTwin) {
        const ftex = canvasTex(512, 512, (x) => { x.fillStyle = "#3a3224"; x.fillRect(0, 0, 512, 512); const r = mulberry32(7); for (let k = 0; k < 9000; k++) { const v = 60 + Math.floor(r() * 50); x.fillStyle = `rgba(${v + 30},${v + 18},${v - 10},${0.35 + r() * 0.4})`; x.fillRect(r() * 512, r() * 512, 1 + r() * 2.5, 1 + r() * 1.5); } });
        ftex.wrapS = ftex.wrapT = THREE.RepeatWrapping; ftex.repeat.set(5, 2.5); ftex.colorSpace = THREE.SRGBColorSpace;
        const f = put(new THREE.PlaneGeometry(BX * 2, BZ * 2), M(0xffffff, { map: ftex }), 0, 0.01, 0); f.rotation.x = -Math.PI / 2;
      } else {
        const fl = []; for (let x = -BX; x <= BX + 1e-6; x += 0.5) fl.push(x, 0.01, -BZ, x, 0.01, BZ); for (let z = -BZ; z <= BZ + 1e-6; z += 0.5) fl.push(-BX, 0.01, z, BX, 0.01, z);
        const fg = new THREE.BufferGeometry(); fg.setAttribute("position", new THREE.Float32BufferAttribute(fl, 3));
        g.add(new THREE.LineSegments(fg, edgeMat(CY, 0.22)));
        const ff = new THREE.Mesh(new THREE.PlaneGeometry(BX * 2, BZ * 2), ghostMat(0x0d4a66, 0.35)); ff.rotation.x = -Math.PI / 2; ff.position.y = 0.005; g.add(ff);
      }
      // shell: back wall, two gable ends, low front kerb, roof trusses (the house is cut open towards us)
      const wallM = M(0xd9d2c3, { roughness: 0.9 });
      put(new THREE.BoxGeometry(BX * 2, WALL, 0.12), wallM, 0, WALL / 2, -BZ - 0.06);
      const endShape = new THREE.Shape([new THREE.Vector2(-BZ, 0), new THREE.Vector2(BZ, 0), new THREE.Vector2(BZ, WALL), new THREE.Vector2(0, PEAK), new THREE.Vector2(-BZ, WALL)]);
      const endGeo = new THREE.ExtrudeGeometry(endShape, { depth: 0.12, bevelEnabled: false });
      put(endGeo, wallM, -BX - 0.12, 0, 0).rotation.y = Math.PI / 2;
      put(endGeo, wallM, BX, 0, 0, g, { ghost: 0.03 }).rotation.y = Math.PI / 2;
      put(new THREE.BoxGeometry(BX * 2, 0.35, 0.1), wallM, 0, 0.175, BZ + 0.05);
      // back roof slope as panels, front slope open; trusses every metre
      const slope = Math.hypot(BZ, PEAK - WALL), ang = Math.atan2(PEAK - WALL, BZ);
      const roof = put(new THREE.BoxGeometry(BX * 2 + 0.3, 0.06, slope), M(0x8f9a94, { metalness: 0.4, roughness: 0.55 }), 0, (WALL + PEAK) / 2, -BZ / 2, g, { ghost: 0.03, edge: 0.6 });
      roof.rotation.x = ang;
      const trussM = M(0x6d5a43);
      for (let x = -BX; x <= BX + 1e-6; x += 1.3) {
        const tr = put(new THREE.BoxGeometry(0.06, 0.06, slope), trussM, x, (WALL + PEAK) / 2, BZ / 2, g, { ghost: 0, edge: 0.5 }); tr.rotation.x = -ang;
      }
      put(new THREE.BoxGeometry(BX * 2, 0.08, 0.08), trussM, 0, PEAK, 0, g, { ghost: 0, edge: 0.6 });
      // warm ceiling lamps in the real house (bright strips feed the bloom; point lights light the litter)
      if (!isTwin) {
        for (const z of [-1.2, 1.2]) { const lm = new THREE.MeshBasicMaterial({ color: 0xffd9a0 }); lm.color.multiplyScalar(1.8); const l = new THREE.Mesh(new THREE.BoxGeometry(BX * 2 - 1, 0.04, 0.1), lm); l.position.set(0, WALL + 0.35, z); g.add(l); }
        for (const x of [-4, 0, 4]) { const pl = new THREE.PointLight(0xffc98a, 9, 9, 1.4); pl.position.set(x, WALL + 0.1, 0); g.add(pl); }
      }
      // feeder and drinker lines
      const pipeM = M(0x9aa5a0, { metalness: 0.5, roughness: 0.45 }), panM = M(0xc28a2c);
      for (const z of [-1.5, 1.5]) put(new THREE.CylinderGeometry(0.03, 0.03, BX * 2 - 0.8, 8), pipeM, 0, 0.45, z, g, { ghost: 0, edge: 0.5 }).rotation.z = Math.PI / 2;
      for (let x = -5.25; x <= 5.25; x += 1.5) for (const z of [-1.5, 1.5]) put(new THREE.CylinderGeometry(0.17, 0.2, 0.08, 18), panM, x, 0.04, z, g, { ghost: 0.08, edge: 0.55 });
      // ceiling cameras
      const camM = M(0xeef1ee, { roughness: 0.45 }), lensM = M(0x0a0f0d, { roughness: 0.2, metalness: 0.6 });
      CAMX.forEach((cx) => { put(new THREE.BoxGeometry(0.34, 0.2, 0.26), camM, cx, CAMY, 0, g, { color: 0x7ff0c0 }); put(new THREE.CylinderGeometry(0.07, 0.08, 0.1, 18), lensM, cx, CAMY - 0.14, 0, g, { color: 0x7ff0c0 }); });
      // control cabinet (Pi + ESP32) and the T/RH sensor on the left gable
      put(new THREE.BoxGeometry(0.22, 1.3, 0.95), M(0x2f3b36, { roughness: 0.55 }), CAB[0], CAB[1], CAB[2], g, { color: 0x3ee08f });
      put(new THREE.BoxGeometry(0.08, 0.36, 0.5), M(0x1f7a4f), CAB[0] + 0.12, CAB[1] + 0.25, CAB[2], g, { color: 0x3ee08f });
      put(new THREE.BoxGeometry(0.1, 0.24, 0.16), M(0xf2f4f1), DHT[0], DHT[1], DHT[2], g, { color: 0x3ee08f });
      // two fans on the right gable
      FAN.forEach((fp, k) => {
        const f = new THREE.Group(); f.position.set(...fp); f.rotation.y = -Math.PI / 2; g.add(f);
        const fc = isTwin && k === 1 ? AMB : CY;
        put(new THREE.BoxGeometry(1.5, 1.5, 0.12), M(0x8c9690, { metalness: 0.5, roughness: 0.45 }), 0, 0, -0.06, f, { color: fc, ghost: 0.03 });
        put(new THREE.TorusGeometry(0.66, 0.045, 10, 40), M(0xb4bdb8, { metalness: 0.6, roughness: 0.4 }), 0, 0, 0.02, f, { color: fc });
        const bl = new THREE.Group(); bl.position.z = 0.05; f.add(bl);
        for (let j = 0; j < 5; j++) { const arm = new THREE.Group(); arm.rotation.z = j * TAU / 5; bl.add(arm); const b = put(new THREE.BoxGeometry(0.24, 0.56, 0.02), M(0xd0d6d3, { metalness: 0.5, roughness: 0.35 }), 0, 0.33, 0, arm, { color: fc, ghost: 0.1 }); b.rotation.y = 0.35; }
        parts.fanBlades.push(bl);
      });
      return parts;
    }
    const R = makeHouse(false, REAL), T = makeHouse(true, TWIN);
    groups.r = R.g; groups.t = T.g;

    // real birds: instanced chickens; twin birds: glowing points + trails
    const G = window.CHICKEN_GEO;
    const bgeo = new THREE.BufferGeometry(); bgeo.setAttribute("position", new THREE.Float32BufferAttribute(G.p, 3)); bgeo.setIndex(G.i); bgeo.computeVertexNormals();
    const birds = new THREE.InstancedMesh(bgeo, M(0xf3f1ea, { roughness: 0.75 }), NB); birds.castShadow = true; birds.receiveShadow = true; R.g.add(birds);
    const ptsPos = new Float32Array(NB * 3), ptsCol = new Float32Array(NB * 3);
    const pg = new THREE.BufferGeometry(); pg.setAttribute("position", new THREE.BufferAttribute(ptsPos, 3)); pg.setAttribute("color", new THREE.BufferAttribute(ptsCol, 3));
    const pts = new THREE.Points(pg, new THREE.PointsMaterial({ size: 0.7, map: glow, vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false })); T.g.add(pts);
    const TRL = 8;
    const trPos = new Float32Array(NB * TRL * 6), trCol = new Float32Array(NB * TRL * 6);
    const tg = new THREE.BufferGeometry(); tg.setAttribute("position", new THREE.BufferAttribute(trPos, 3)); tg.setAttribute("color", new THREE.BufferAttribute(trCol, 3));
    T.g.add(new THREE.LineSegments(tg, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false })));
    const pickRing = new THREE.Mesh(new THREE.RingGeometry(0.36, 0.44, 48), ghostMat(0xffffff, 0.9)); pickRing.rotation.x = -Math.PI / 2; T.g.add(pickRing);

    // twin: camera view cones ("sees")
    const cones = [];
    CAMX.forEach((cx) => {
      const A = [cx, CAMY - 0.18, 0], C4 = [[cx - FHX, 0.02, -FHZ], [cx + FHX, 0.02, -FHZ], [cx + FHX, 0.02, FHZ], [cx - FHX, 0.02, FHZ]];
      const e = []; C4.forEach((c, j) => { e.push(...A, ...c, ...c, ...C4[(j + 1) % 4]); });
      const eg = new THREE.BufferGeometry(); eg.setAttribute("position", new THREE.Float32BufferAttribute(e, 3));
      const l = new THREE.LineSegments(eg, edgeMat(0x7ff0c0, 0.5)); T.g.add(l);
      const tri = []; C4.forEach((c, j) => tri.push(...A, ...c, ...C4[(j + 1) % 4]));
      const fg = new THREE.BufferGeometry(); fg.setAttribute("position", new THREE.Float32BufferAttribute(tri, 3));
      const f = new THREE.Mesh(fg, ghostMat(0x3ee08f, 0.05)); T.g.add(f);
      cones.push([l, f]);
    });
    // twin: listening pulses on the sensor and on each fan's tachometer
    const pulses = [DHT, CAB, FAN[0], FAN[1]].map((p, k) => {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: ring, color: k === 3 ? AMB : 0x3ee08f, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
      s.position.set(...p); T.g.add(s); return s;
    });
    // twin: fan B predicted to fail — amber glow
    const warn = new THREE.Sprite(new THREE.SpriteMaterial({ map: glow, color: AMB, transparent: true, opacity: 0.6, blending: THREE.AdditiveBlending, depthWrite: false }));
    warn.position.set(FAN[1][0] + 0.2, FAN[1][1], FAN[1][2]); T.g.add(warn);
    const piAlarm = new THREE.Sprite(new THREE.SpriteMaterial({ map: glow, color: 0xff5b4a, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
    piAlarm.scale.set(3.2, 3.2, 1); piAlarm.position.set(CAB[0] + 0.2, CAB[1], CAB[2]); T.g.add(piAlarm);
    // twin: scan sheet sweeping its length
    const scanTex = canvasTex(256, 8, (x) => { const g2 = x.createLinearGradient(0, 0, 256, 0); g2.addColorStop(0, "rgba(90,216,255,0)"); g2.addColorStop(0.8, "rgba(90,216,255,.35)"); g2.addColorStop(1, "rgba(220,250,255,1)"); x.fillStyle = g2; x.fillRect(0, 0, 256, 8); });
    const scanF = new THREE.Mesh(new THREE.PlaneGeometry(2.4, BZ * 2 + 0.3), new THREE.MeshBasicMaterial({ map: scanTex, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
    scanF.rotation.x = -Math.PI / 2; scanF.position.y = 0.03; T.g.add(scanF);
    const scanV = new THREE.Mesh(new THREE.PlaneGeometry(BZ * 2 + 0.3, PEAK + 0.4), ghostMat(0x9fe8ff, 0)); scanV.rotation.y = Math.PI / 2; scanV.position.y = (PEAK + 0.4) / 2; T.g.add(scanV);

    // floating motes inside and around the twin
    const NM = 420, motePos = new Float32Array(NM * 3), moteSeed = []; const rm = mulberry32(17);
    for (let k = 0; k < NM; k++) moteSeed.push([(rm() * 2 - 1) * (BX + 1.5), rm(), (rm() * 2 - 1) * (BZ + 1.2), 1 + Math.floor(rm() * 2), rm() * TAU]);
    const mg = new THREE.BufferGeometry(); mg.setAttribute("position", new THREE.BufferAttribute(motePos, 3));
    const motes = new THREE.Points(mg, new THREE.PointsMaterial({ map: glow, color: 0x9fe8ff, size: 0.16, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending, depthWrite: false }));
    T.g.add(motes);
    // data packets: from each device of the real house to the same device of the twin
    const anchors = [[CAMX[0], CAMY, 0], [CAMX[3], CAMY, 0], [CAB[0], CAB[1], CAB[2]], [FAN[0][0], FAN[0][1], FAN[0][2]], [FAN[1][0], FAN[1][1], FAN[1][2]]];
    R.g.updateMatrixWorld(); T.g.updateMatrixWorld();
    const curves = anchors.map((a) => {
      const A = new THREE.Vector3(...a).applyMatrix4(R.g.matrixWorld), Bv = new THREE.Vector3(...a).applyMatrix4(T.g.matrixWorld);
      const mid = A.clone().lerp(Bv, 0.5); mid.y = Math.max(A.y, Bv.y) + 4.5;
      return new THREE.QuadraticBezierCurve3(A, mid, Bv);
    });
    curves.forEach((c) => scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(c.getPoints(60)), edgeMat(0x5ad8ff, 0.16))));
    const packets = curves.map(() => Array.from({ length: 3 }, () => { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: glow, color: 0x9fe8ff, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false })); s.scale.set(0.55, 0.55, 1); scene.add(s); return s; }));

    // ---- post: bloom (bright pass, two blur scales, additive composite, ACES + sRGB on output) ----
    const HF = { type: THREE.HalfFloatType };
    const rtS = new THREE.WebGLRenderTarget(W, H, Object.assign({ samples: 4 }, HF));
    const rtA = new THREE.WebGLRenderTarget(W / 2, H / 2, HF), rtB = new THREE.WebGLRenderTarget(W / 2, H / 2, HF);
    const rtC = new THREE.WebGLRenderTarget(W / 4, H / 4, HF), rtD = new THREE.WebGLRenderTarget(W / 4, H / 4, HF);
    const qs = new THREE.Scene(), qc = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); qs.add(quad);
    const VS = "varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }";
    const bright = new THREE.ShaderMaterial({ uniforms: { tD: { value: null }, th: { value: 0.85 } }, vertexShader: VS, depthTest: false, depthWrite: false,
      fragmentShader: "uniform sampler2D tD; uniform float th; varying vec2 vUv; void main(){ vec3 c = texture2D(tD, vUv).rgb; float l = max(max(c.r, c.g), c.b); gl_FragColor = vec4(c * smoothstep(th, th + 0.5, l), 1.0); }" });
    const blur = new THREE.ShaderMaterial({ uniforms: { tD: { value: null }, dir: { value: new THREE.Vector2() } }, vertexShader: VS, depthTest: false, depthWrite: false,
      fragmentShader: "uniform sampler2D tD; uniform vec2 dir; varying vec2 vUv; void main(){ vec3 c = texture2D(tD, vUv).rgb * 0.2270; c += (texture2D(tD, vUv + dir * 1.3846).rgb + texture2D(tD, vUv - dir * 1.3846).rgb) * 0.3162; c += (texture2D(tD, vUv + dir * 3.2308).rgb + texture2D(tD, vUv - dir * 3.2308).rgb) * 0.0703; gl_FragColor = vec4(c, 1.0); }" });
    const comp = new THREE.ShaderMaterial({ uniforms: { tS: { value: rtS.texture }, tA: { value: rtA.texture }, tC: { value: rtC.texture }, sA: { value: 0.45 }, sC: { value: 0.4 } }, vertexShader: VS, depthTest: false, depthWrite: false,
      fragmentShader: "uniform sampler2D tS; uniform sampler2D tA; uniform sampler2D tC; uniform float sA; uniform float sC; varying vec2 vUv; void main(){ vec3 c = texture2D(tS, vUv).rgb + texture2D(tA, vUv).rgb * sA + texture2D(tC, vUv).rgb * sC; gl_FragColor = vec4(c, 1.0);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}" });
    comp.toneMapped = true;
    const pass = (mat, target) => { quad.material = mat; renderer.setRenderTarget(target); renderer.render(qs, qc); };
    const blurPass = (src, mid, dst, w, h, r) => { blur.uniforms.tD.value = src.texture; blur.uniforms.dir.value.set(r / w, 0); pass(blur, mid); blur.uniforms.tD.value = mid.texture; blur.uniforms.dir.value.set(0, r / h); pass(blur, dst); };
    function post(sc, camera) {
      renderer.setRenderTarget(rtS); renderer.render(sc, camera);
      bright.uniforms.tD.value = rtS.texture; pass(bright, rtA);
      blurPass(rtA, rtB, rtA, W / 2, H / 2, 1.0);
      blurPass(rtA, rtC, rtD, W / 4, H / 4, 1.0); blurPass(rtD, rtC, rtC, W / 4, H / 4, 1.6);
      pass(comp, null);
    }

    B = { renderer, scene, post, HOLO_T, motes, motePos, moteSeed, mg, R, T, piAlarm, birds, pts, ptsPos, ptsCol, pg, trPos, trCol, tg, TRL, pickRing, cones, pulses, warn, scanF, scanV, curves, packets, rays,
      m4: new THREE.Matrix4(), q: new THREE.Quaternion(), up: new THREE.Vector3(0, 1, 0), pos: new THREE.Vector3(), scl: new THREE.Vector3() };
  }

  const CYAN = new THREE.Color(0x5ad8ff), ORANGE = new THREE.Color(0xff9a3c);
  function draw(t) {
    if (!B) return;
    aim(t);
    const ph = (n) => TAU * n * t / LOOP;            // phase that completes n cycles per loop
    // fans: real ones and twin fan A turn at a steady 1 rev / 0.5 s; twin fan B turns slower (the twin's forecast)
    B.R.fanBlades.forEach((bl) => (bl.rotation.z = -ph(24)));
    B.T.fanBlades[0].rotation.z = -ph(24); B.T.fanBlades[1].rotation.z = -ph(6);
    // birds
    for (let i = 0; i < NB; i++) {
      const p = birdAt(i, t);
      B.pos.set(p.x, 0.01, p.z); B.q.setFromAxisAngle(B.up, p.h); B.scl.setScalar(0.3);
      B.m4.compose(B.pos, B.q, B.scl); B.birds.setMatrixAt(i, B.m4);
      B.ptsPos[i * 3] = p.x; B.ptsPos[i * 3 + 1] = 0.22; B.ptsPos[i * 3 + 2] = p.z;
      const c = i === PICK ? ORANGE : CYAN; B.ptsCol[i * 3] = c.r * 1.5; B.ptsCol[i * 3 + 1] = c.g * 1.5; B.ptsCol[i * 3 + 2] = c.b * 1.5;
      for (let j = 0; j < B.TRL; j++) {
        const a0 = rawAt(i, sAt(t - j * 0.22)), a1 = rawAt(i, sAt(t - (j + 1) * 0.22)), o = (i * B.TRL + j) * 6, f = (1 - j / B.TRL) * (i === PICK ? 1 : 0.85);
        B.trPos[o] = a0[0]; B.trPos[o + 1] = 0.06; B.trPos[o + 2] = a0[1]; B.trPos[o + 3] = a1[0]; B.trPos[o + 4] = 0.06; B.trPos[o + 5] = a1[1];
        for (const k of [0, 3]) { B.trCol[o + k] = c.r * f; B.trCol[o + k + 1] = c.g * f; B.trCol[o + k + 2] = c.b * f; }
      }
    }
    B.birds.instanceMatrix.needsUpdate = true;
    B.pg.attributes.position.needsUpdate = true; B.pg.attributes.color.needsUpdate = true;
    B.tg.attributes.position.needsUpdate = true; B.tg.attributes.color.needsUpdate = true;
    const pk = birdAt(PICK, t); B.pickRing.position.set(pk.x, 0.05, pk.z);
    B.pickRing.material.color.setHex(0xff9a3c); B.pickRing.material.opacity = 0.6 + 0.35 * Math.sin(ph(6));
    // camera cones breathe, one after another
    B.cones.forEach(([l, f], k) => { const s = 0.5 + 0.5 * Math.sin(ph(2) - k * 0.9); l.material.opacity = 0.25 + 0.5 * s; f.material.opacity = 0.02 + 0.06 * s; });
    // listening pulses: one ring every 2 s per sensor, staggered
    const down = piDown(t);
    B.pulses.forEach((s, k) => { const u = frac(t / 2 + k * 0.25); s.scale.setScalar(0.3 + 2.2 * u); s.material.opacity = (1 - u) * (k === 3 ? 1 : 0.8); });
    // the Pi's cabinet: a red alarm while it is silent
    B.piAlarm.material.opacity = down ? 0.4 + 0.25 * Math.sin(ph(36)) : 0; B.pulses[1].material.color.setHex(down ? 0xff5b4a : 0x3ee08f);
    B.warn.material.opacity = 0.3 + 0.2 * Math.sin(ph(12)); B.warn.scale.setScalar(2.4 + 0.4 * Math.sin(ph(12)));
    // scan: two sweeps per loop along the twin
    const u = frac(t / 6), so = Math.sin(u * Math.PI);
    const sx = lerp(-BX - 0.6, BX + 0.6, u);
    B.scanF.position.x = sx - 1.2; B.scanF.material.opacity = so * 0.4;
    B.scanV.position.x = sx; B.scanV.material.opacity = so * 0.07;
    // packets
    B.curves.forEach((c, k) => B.packets[k].forEach((sp, j) => { const v = frac(t / 2 + j / 3 + k * 0.13); c.getPoint(v, sp.position); sp.material.opacity = Math.sin(v * Math.PI) * 0.95 * (k === 2 && down ? 0 : 1); }));
    // rays flicker
    B.rays.forEach((r) => (r.m.material.opacity = r.base * (0.6 + 0.4 * Math.sin(ph(r.n) + r.ph * TAU))));
    B.HOLO_T.value = t;
    B.moteSeed.forEach((m, k) => { const y = frac(m[1] + m[3] * t / LOOP); B.motePos[k * 3] = m[0] + 0.15 * Math.sin(ph(1) + m[4]); B.motePos[k * 3 + 1] = y * (PEAK + 1.2); B.motePos[k * 3 + 2] = m[2] + 0.15 * Math.cos(ph(1) + m[4]); });
    B.mg.attributes.position.needsUpdate = true;
    aim(t);
    B.post(B.scene, cam);
  }

  window.XRay = { LOOP, init: build, draw, project, birdAt, piDown, shotW, PICK, CAMX, CAMY, FAN, DHT, CAB };
})();
