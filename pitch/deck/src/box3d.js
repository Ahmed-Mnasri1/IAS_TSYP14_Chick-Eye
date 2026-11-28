// Live-demo slide: the Chick-Eye demo box (docs/prototype/web/chickeye_box.glb), turning slowly.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import boxUrl from "./assets/models/chickeye_box.glb?url";

export function initBox(el) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.9;
  el.appendChild(renderer.domElement);
  renderer.domElement.style.width = "100%";
  renderer.domElement.style.height = "100%";

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  const key = new THREE.DirectionalLight(0xffffff, 1.2);
  key.position.set(3, 6, 4);
  scene.add(key);
  const green = new THREE.PointLight(0x3ee08f, 12, 20);
  green.position.set(-3, 2, 2);
  scene.add(green);

  const cam = new THREE.PerspectiveCamera(32, 1, 0.01, 100);
  const pivot = new THREE.Group();
  scene.add(pivot);

  // Ground ring: a thin green circle under the model.
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.98, 1, 128), new THREE.MeshBasicMaterial({ color: 0x3ee08f, transparent: true, opacity: 0.5, side: THREE.DoubleSide }));
  ring.rotation.x = -Math.PI / 2;
  ring.visible = false; // kept for a later pass; the auto-framed radius reads as a stray arc
  scene.add(ring);

  let mixer = null;
  new GLTFLoader().load(boxUrl, (gltf) => {
    const model = gltf.scene;
    model.getObjectByName("table")?.removeFromParent(); // the Blender scene's table: frame the box, not the table
    const box = new THREE.Box3().setFromObject(model);
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    model.position.sub(center);
    model.position.y += size.y / 2;
    pivot.add(model);
    const r = Math.max(size.x, size.z) * 0.78;
    ring.scale.setScalar(r);
    const d = Math.max(size.x, size.y, size.z) * 1.55;
    cam.position.set(d * 0.75, d * 0.62, d * 0.85);
    cam.lookAt(0, size.y * 0.5, 0);
    if (gltf.animations?.length) {
      mixer = new THREE.AnimationMixer(model);
      gltf.animations.forEach((a) => mixer.clipAction(a).play());
    }
  });

  function resize() {
    const w = el.clientWidth || 1040, h = el.clientHeight || 840;
    renderer.setSize(w, h, false);
    cam.aspect = w / h;
    cam.updateProjectionMatrix();
  }
  window.addEventListener("resize", resize);
  resize();

  let running = false;
  const clock = new THREE.Clock();
  function frame() {
    if (!running) return;
    const dt = clock.getDelta();
    pivot.rotation.y += dt * 0.18;
    mixer?.update(dt);
    renderer.render(scene, cam);
    requestAnimationFrame(frame);
  }
  return {
    start() { if (!running) { running = true; clock.getDelta(); resize(); requestAnimationFrame(frame); } },
    stop() { running = false; },
  };
}
