// Digital-twin scene shared by the 3D-only render (twin3d/) and the overlay scene (compositions/twin.html).
// Everything is a pure function of local time t (0..8 s), so the pre-rendered 3D clip and the HTML
// overlay (leader line to the bird) stay frame-locked.
(function () {
  const W = 1920, H = 1080, SPEED = 3; // dataset seconds per video second

  const clamp01 = (x) => Math.max(0, Math.min(1, x));
  const p3io = (u) => (u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2);
  const p2o = (u) => 1 - (1 - u) * (1 - u);
  const lerp = (a, b, u) => a + (b - a) * u;

  window.TwinScene = function TwinScene({ stage, render }) {
    const THREE = window.THREE, D = window.TWIN, G = window.CHICKEN_GEO;
    const N = D.birds.length, S = D.info.samples;
    const pickIdx = D.birds.findIndex((b) => b.id === D.info.pick);
    const pick = D.birds[pickIdx].p;
    const tgt = { x: pick[0], z: pick[1] };
    const cam = new THREE.PerspectiveCamera(38, W / H, 0.05, 80);

    function rigAt(t) {
      const u = p3io(clamp01((t - 1.6) / 2.8));
      return {
        px: lerp(0, tgt.x - 3.4, u), py: lerp(13.5, 3.6, u), pz: lerp(0.6, tgt.z + 4.6, u),
        lx: lerp(0, tgt.x + 0.6, u), ly: 0, lz: lerp(0, tgt.z, u),
        ring: p2o(clamp01((t - 3.6) / 0.5)),
        lead: p2o(clamp01((t - 4.3) / 0.6)),
      };
    }
    function aim(r) { cam.position.set(r.px, r.py, r.pz); cam.lookAt(r.lx, r.ly, r.lz); cam.updateMatrixWorld(); }

    const v = new THREE.Vector3();
    function project(t) {
      const r = rigAt(t); aim(r);
      v.set(tgt.x, 0.25, tgt.z).project(cam);
      return { x: (v.x + 1) / 2 * W, y: (1 - v.y) / 2 * H, ring: r.ring, lead: r.lead };
    }
    if (!render) return { project };

    const renderer = window.__twinRenderer || (window.__twinRenderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }));
    renderer.setPixelRatio(1);
    renderer.setSize(W, H, false);
    renderer.setClearColor(0x040706, 1);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    stage.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.fog = new THREE.Fog(0x040706, 14, 30);
    scene.add(new THREE.HemisphereLight(0xcfffe6, 0x050807, 0.9));
    const key = new THREE.DirectionalLight(0xffffff, 1.5); key.position.set(-4, 9, 5); scene.add(key);
    const rim = new THREE.DirectionalLight(0x5aa8ff, 0.8); rim.position.set(6, 3, -6); scene.add(rim);

    // Pen: floor, a 0.5-unit grid and the outline.
    const PX = 5.6, PZ = 2.9;
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(PX * 2, PZ * 2), new THREE.MeshStandardMaterial({ color: 0x0b1511, roughness: 1 }));
    floor.rotation.x = -Math.PI / 2; scene.add(floor);
    const gl = [];
    for (let x = -PX; x <= PX + 1e-6; x += 0.5) gl.push(x, 0.002, -PZ, x, 0.002, PZ);
    for (let z = -PZ; z <= PZ + 1e-6; z += 0.5) gl.push(-PX, 0.002, z, PX, 0.002, z);
    const gg = new THREE.BufferGeometry(); gg.setAttribute("position", new THREE.Float32BufferAttribute(gl, 3));
    scene.add(new THREE.LineSegments(gg, new THREE.LineBasicMaterial({ color: 0x3ee08f, transparent: true, opacity: 0.09 })));
    const ob = new THREE.BufferGeometry().setFromPoints([[-PX, -PZ], [PX, -PZ], [PX, PZ], [-PX, PZ], [-PX, -PZ]].map(([x, z]) => new THREE.Vector3(x, 0.004, z)));
    scene.add(new THREE.Line(ob, new THREE.LineBasicMaterial({ color: 0x3ee08f, transparent: true, opacity: 0.6 })));

    // Birds: one instanced mesh of the demo-box chicken modelled in Blender.
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(G.p, 3));
    geo.setIndex(G.i); geo.computeVertexNormals();
    const mesh = new THREE.InstancedMesh(geo, new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.75 }), N);
    for (let i = 0; i < N; i++) mesh.setColorAt(i, new THREE.Color(i === pickIdx ? 0xff5b4a : 0xcfdcd4));
    scene.add(mesh);

    // Headings from the tracks, with a seeded fallback while a bird is still.
    const hash = (n) => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };
    const head = D.birds.map((b, i) => {
      const h = new Float32Array(S); let last = hash(i + 1) * Math.PI * 2;
      for (let k = 0; k < S; k++) {
        const a = Math.max(0, k - 3), c = Math.min(S - 1, k + 3);
        const dx = b.p[c * 2] - b.p[a * 2], dz = b.p[c * 2 + 1] - b.p[a * 2 + 1];
        if (Math.hypot(dx, dz) > 0.03) last = Math.atan2(-dz, dx);
        h[k] = last;
      }
      return h;
    });

    const ring = new THREE.Mesh(new THREE.RingGeometry(0.36, 0.42, 64), new THREE.MeshBasicMaterial({ color: 0xff5b4a, transparent: true, side: THREE.DoubleSide }));
    ring.rotation.x = -Math.PI / 2; scene.add(ring);

    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), pos = new THREE.Vector3(), sc = new THREE.Vector3(0.46, 0.46, 0.46);
    function draw(t) {
      const s = Math.min(S - 1.001, t * SPEED * D.info.hz);
      const k = Math.floor(s), f = s - k;
      for (let i = 0; i < N; i++) {
        const p = D.birds[i].p;
        pos.set(p[k * 2] + (p[k * 2 + 2] - p[k * 2]) * f, 0, p[k * 2 + 1] + (p[k * 2 + 3] - p[k * 2 + 1]) * f);
        q.setFromAxisAngle(up, head[i][k]);
        m.compose(pos, q, sc); mesh.setMatrixAt(i, m);
      }
      mesh.instanceMatrix.needsUpdate = true;
      const r = rigAt(t);
      ring.position.set(tgt.x, 0.01, tgt.z);
      ring.scale.setScalar(1 + 0.18 * Math.sin(t * 6));
      ring.material.opacity = r.ring;
      aim(r);
      renderer.render(scene, cam);
    }
    return { project, draw };
  };
})();
