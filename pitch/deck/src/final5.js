// Effects of the final 5-minute deck (final5.html), keyed by each slide's data-k.
// Loaded after main.js (Reveal as window.deck, GSAP as window.gsap) and deck29.js.
const deck = window.deck;
const gsap = window.gsap;

/* ---------- 10 · When the Pi crashes: one state per click ----------
   0 normal · 1 Pi down · 2 ESP32 holds the floor · 3 remote server takes over · 4 farmer told */

// Wires are drawn between the icons' measured centres, so moving a node in the CSS keeps them attached.
function layoutWires(slide) {
  const scale = deck.getScale() || 1;
  const box = slide.getBoundingClientRect();
  const c = (sel) => {
    const r = slide.querySelector(`${sel} .ic`).getBoundingClientRect();
    return { x: (r.left - box.left + r.width / 2) / scale, y: (r.top - box.top + r.height / 2) / scale, h: r.width / scale / 2 };
  };
  const pi = c(".n-pi"), srv = c(".n-srv"), esp = c(".n-esp"), ph = c(".n-ph");
  const curve = (a, b, dyA = 0, dyB = 0) => {
    const x1 = a.x + a.h + 18, y1 = a.y + dyA, x2 = b.x - b.h - 18, y2 = b.y + dyB, m = (x1 + x2) / 2;
    return `M${x1} ${y1} C ${m} ${y1}, ${m} ${y2}, ${x2} ${y2}`;
  };
  slide.querySelector("#w-pi-srv").setAttribute("d", curve(pi, srv, -14));
  slide.querySelector("#w-pi-esp").setAttribute("d", curve(pi, esp, 14));
  slide.querySelector("#w-srv-ph").setAttribute("d", curve(srv, ph, 0, -14));
  slide.querySelector("#w-esp-ph").setAttribute("d", curve(esp, ph, 0, 14));
  slide.querySelector("#w-esp-srv").setAttribute("d", `M${esp.x} ${esp.y - esp.h - 18} L ${srv.x} ${srv.y + srv.h + 70}`);
}

function crashState(slide, animate) {
  const n = slide.querySelectorAll('.fragment.visible[data-fx="crash"]').length;
  const q = (s) => slide.querySelector(s);
  const wire = (id, cls) => { const w = q(id); w.classList.remove("on", "dead"); if (cls) w.classList.add(cls); };
  const node = (s, ...cls) => { const e = q(s); e.classList.remove("live", "down", "ring", "glitch"); cls.forEach((c) => c && e.classList.add(c)); };

  const piDown = n >= 1;
  node(".n-pi", piDown ? "down" : "live", piDown && animate && n === 1 ? "glitch" : null);
  node(".n-esp", n === 0 || n >= 2 ? "live" : null);
  node(".n-srv", n === 0 || n >= 3 ? "live" : null);
  node(".n-ph", n >= 4 ? "live" : null, n >= 4 && animate && n === 4 ? "ring" : null);

  wire("#w-pi-esp", piDown ? "dead" : "on");
  wire("#w-pi-srv", piDown ? "dead" : "on");
  wire("#w-srv-ph", n === 0 || n >= 4 ? "on" : null);
  wire("#w-esp-srv", n >= 3 ? "on" : null);
  wire("#w-esp-ph", n >= 4 ? "on" : null);

  slide.querySelectorAll(".steps .st").forEach((s) => s.classList.toggle("on", Number(s.dataset.s) === n));
  if (animate && n === 2) gsap.fromTo(q(".n-esp .ic"), { scale: 1.25 }, { scale: 1, duration: 0.8, ease: "elastic.out(1, 0.5)" });
  if (animate && n === 3) gsap.fromTo(q(".n-srv .ic"), { scale: 1.25 }, { scale: 1, duration: 0.8, ease: "elastic.out(1, 0.5)" });
}

const FX = {
  crash(slide) {
    requestAnimationFrame(() => { layoutWires(slide); crashState(slide, false); });
  },
};

function enter(slide) { FX[slide.dataset.k]?.(slide); }

deck.on("slidechanged", (e) => enter(e.currentSlide));
deck.on("resize", () => { const s = deck.getCurrentSlide(); if (s?.dataset.k === "crash") layoutWires(s); });
deck.on("fragmentshown", (e) => { if (e.fragment.dataset.fx === "crash") crashState(e.fragment.closest("section"), true); });
deck.on("fragmenthidden", (e) => { if (e.fragment.dataset.fx === "crash") crashState(e.fragment.closest("section"), false); });
if (deck.isReady()) enter(deck.getCurrentSlide());
else deck.on("ready", (e) => enter(e.currentSlide));

/* ---------- Appendix (A1–A6) ----------
   data-fx="state" fragments toggle a class (data-cls) on their slide; CSS does the motion.
   The HUD counts the main talk as "xx / 14" and the backup slides as "A1 / A6". */
function syncState(slide) {
  slide.querySelectorAll('.fragment[data-fx="state"]').forEach((f) => slide.classList.toggle(f.dataset.cls, f.classList.contains("visible")));
}
function appendixHud(slide) {
  const all = [...document.querySelectorAll(".reveal .slides > section")];
  const app = all.filter((s) => s.hasAttribute("data-appendix"));
  const main = all.length - app.length;
  const el = document.getElementById("hud-count");
  if (slide.hasAttribute("data-appendix")) el.textContent = `A${app.indexOf(slide) + 1} / A${app.length}`;
  else el.textContent = `${String(all.indexOf(slide) + 1).padStart(2, "0")} / ${String(main).padStart(2, "0")}`;
}
function onSlide(slide) { syncState(slide); appendixHud(slide); }
deck.on("slidechanged", (e) => onSlide(e.currentSlide));
deck.on("fragmentshown", (e) => { if (e.fragment.dataset.fx === "state") syncState(e.fragment.closest("section")); });
deck.on("fragmenthidden", (e) => { if (e.fragment.dataset.fx === "state") syncState(e.fragment.closest("section")); });
if (deck.isReady()) onSlide(deck.getCurrentSlide());
else deck.on("ready", (e) => onSlide(e.currentSlide));
