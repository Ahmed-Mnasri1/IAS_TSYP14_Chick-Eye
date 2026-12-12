import Reveal from "reveal.js";
import Notes from "reveal.js/plugin/notes";
import "reveal.js/reveal.css";
import { gsap } from "gsap";
import { MotionPathPlugin } from "gsap/MotionPathPlugin";
import { ScrambleTextPlugin } from "gsap/ScrambleTextPlugin";
import {
  Chart, DoughnutController, BarController, LineController, ArcElement, BarElement, LineElement, PointElement,
  CategoryScale, LinearScale, Tooltip, Legend,
} from "chart.js";

import "@fontsource-variable/hubot-sans/standard.css";
import "@fontsource-variable/mona-sans/standard.css";
import "@fontsource-variable/martian-mono/standard.css";
import "@phosphor-icons/web/light";
import "./style.css";
import "./sections.css";

import { initBackground } from "./bg3d.js";
import { initBox } from "./box3d.js";
import { initNet } from "./net3d.js";

gsap.registerPlugin(MotionPathPlugin, ScrambleTextPlugin);
// After a frame hitch, jump to where the animation should be instead of slowing it down.
gsap.ticker.lagSmoothing(0);
Chart.register(DoughnutController, BarController, LineController, ArcElement, BarElement, LineElement, PointElement,
  CategoryScale, LinearScale, Tooltip, Legend);
Chart.defaults.font.family = "Martian Mono Variable";
Chart.defaults.font.size = 13;
Chart.defaults.color = "#7f9088";

// Entrances use strong ease-out curves; big headline moves use expo.
const EASE = "expo.out";

// Timed cuts of the deck: ?cut=5 (13 slides, pitch/SCRIPT_5MIN.md) or ?cut=8 (19 slides,
// pitch/SCRIPT_8MIN.md). The full 34-slide deck stays the default, for Q&A.
const CUTS = {
  5: ["s-cover", "s-problem", "s-signals", "s-intro", "s-how", "s-layers", "s-sick", "s-honest",
    "s-live", "s-video", "s-cost", "s-impact", "s-close"],
  8: ["s-cover", "s-problem", "s-trad", "s-signals", "s-intro", "s-how", "s-diff", "s-fusion", "s-layers",
    "s-sick", "s-honest", "s-phones", "s-live", "s-fail", "s-video", "s-cost", "s-impact", "s-lim", "s-close"],
};
const keep = CUTS[new URLSearchParams(location.search).get("cut")];
if (keep) {
  document.querySelectorAll(".slides > section").forEach((s) => {
    if (!keep.some((c) => s.classList.contains(c))) s.remove();
  });
}

const deck = new Reveal({
  width: 1920,
  height: 1080,
  margin: 0,
  minScale: 0.1,
  maxScale: 3,
  center: false,
  controls: false,
  progress: false,
  hash: true,
  transition: "fade",
  transitionSpeed: "default",
  backgroundTransition: "none",
  plugins: [Notes],
});

window.deck = deck; window.gsap = gsap; // handy in the console: deck.slide(4)
const bg = initBackground(document.getElementById("bg3d"));
let box = null;
let net = null;

/* ---------------- HUD: section label and slide counter ---------------- */
function updateHud(slide) {
  const total = deck.getTotalSlides();
  const idx = deck.getIndices(slide).h + 1;
  document.getElementById("hud-section").textContent = slide.dataset.section || "";
  document.getElementById("hud-count").textContent = `${String(idx).padStart(2, "0")} / ${String(total).padStart(2, "0")}`;
}

/* ---------------- Count-up numbers ---------------- */
function countUp(root) {
  root.querySelectorAll(".count").forEach((el) => {
    const to = Number(el.dataset.to);
    const sep = el.dataset.sep;
    const o = { v: 0 };
    gsap.to(o, {
      v: to, duration: 1.4, ease: "power3.out",
      onUpdate: () => { const n = Math.round(o.v); el.textContent = sep ? n.toLocaleString("en-US") : n; },
    });
  });
}
function resetCounts(root) { root.querySelectorAll(".count").forEach((el) => (el.textContent = "0")); }

/* ---------------- Scrambled HUD labels ---------------- */
const SCRAMBLE = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/·#";
document.querySelectorAll("[data-scramble]").forEach((el) => (el.dataset.text = el.textContent));
function scramble(el, delay = 0) {
  gsap.to(el, { duration: 0.9, delay, ease: "none", scrambleText: { text: el.dataset.text, chars: SCRAMBLE, speed: 0.7, revealDelay: 0.15 } });
}

/* ---------------- Slide entrance ----------------
   Headlines rise out of a mask (line by line); old-style headings get a clip-path wipe;
   everything else fades up with a little blur. */
function classesOf(slide) { return slide.className.split(" ").filter((c) => c.startsWith("s-")); }

function enter(slide) {
  // data-static slides (29-slide deck) show their final state: no entrance, no scramble, no slide effect.
  if (slide.hasAttribute("data-static")) return;
  const lines = slide.querySelectorAll(".mask > span");
  gsap.fromTo(lines, { yPercent: 105 }, { yPercent: 0, duration: 1.0, ease: EASE, stagger: 0.09, delay: 0.1, overwrite: true });
  const heads = slide.querySelectorAll(".display[data-in]");
  gsap.fromTo(heads, { opacity: 1, clipPath: "inset(0 0 100% 0)", y: 36 },
    { clipPath: "inset(0 0 -10% 0)", y: 0, duration: 1.0, ease: EASE, delay: 0.12, overwrite: true });
  const items = [...slide.querySelectorAll("[data-in]")].filter((e) => !e.classList.contains("display"));
  gsap.fromTo(items, { opacity: 0, y: 30, filter: "blur(6px)" },
    { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.9, ease: "power3.out", stagger: 0.07, delay: 0.18, overwrite: true });
  slide.querySelectorAll("[data-scramble]").forEach((el, i) => scramble(el, 0.1 + i * 0.1));
  slide.querySelectorAll(".count").forEach((c) => { if (!c.closest(".fragment")) countUp(c.parentElement); });
  classesOf(slide).forEach((c) => SLIDE_FX[c]?.enter?.(slide));
  // Arriving with fragments already shown (going back, or a jump): replay their effects.
  slide.querySelectorAll(".fragment.visible").forEach((f) => {
    FRAG_FX[f.dataset.fx]?.show?.(f, true);
    if (f.querySelector(".count")) countUp(f);
  });
}
function leave(slide) {
  if (!slide) return;
  classesOf(slide).forEach((c) => SLIDE_FX[c]?.leave?.(slide));
}

/* ---------------- Data for the charts (sources in the speaker notes) ---------------- */
const COST = [
  { k: "Vision · Pi 4, 2 cameras, cooling, light", v: 575, c: "#5aa8ff" },
  { k: "Control & safety · ESP32, relay, power", v: 172, c: "#3ee08f" },
  { k: "Enclosure & 3D-printed flock", v: 115, c: "#2a6b4b" },
  { k: "Sensing · 2 × SHT31, DS18B20", v: 62, c: "#9be7c1" },
  { k: "Fan · 12 V PWM with tachometer", v: 35, c: "#ffb547" },
];
// The 29-slide deck counts the electronics only: no enclosure, printed flock or fan (809 TND).
const DECK29 = document.body.dataset.deck === "29";
const cost = () => (DECK29 ? COST.filter((c) => !/Enclosure|Fan ·/.test(c.k)) : COST);
// cv-feasibility/reports/multisource-retraining-report.md (mAP50, before → after the multi-source retrain)
const MODELS = {
  labels: ["PIO", ["ChickenDet F4", "unseen barn"], ["Big Broiler", "overhead"], ["Big Broiler", "angled*"]],
  before: [0.95, 0.963, 0.703, 0.378],
  after: [0.948, 0.97, 0.795, 0.974],
};
// cv-feasibility/results/pi4_benchmark/benchmark.json (YOLO11n NCNN + ByteTrack, ~225 birds)
const EDGE = { labels: ["640 px", "480 px", "320 px"], fps: [1.12, 1.47, 2.02] };

const grid = { color: "rgba(150,255,200,0.07)" };
const charts = {};
function makeChart(id, cfg) { charts[id]?.destroy(); charts[id] = new Chart(document.getElementById(id), cfg); }

let lockTimer = null;
let whyTween = null;
let signalsDrawn = false;

const SLIDE_FX = {
  "s-cover": {
    enter(slide) {
      gsap.fromTo(slide.querySelector("#cover-scan"), { opacity: 0, scale: 1.8 }, { opacity: 1, scale: 1, duration: 1.4, ease: EASE, delay: 0.8 });
    },
  },
  "s-hook": {
    enter(slide) {
      const lock = slide.querySelector("#lock");
      const tag = slide.querySelector("#lock-tag");
      lock.classList.remove("alert");
      gsap.fromTo(lock, { scale: 2.4, opacity: 0, x: -160, y: -120 }, { scale: 1, opacity: 1, x: 0, y: 0, duration: 1.6, ease: EASE, delay: 0.6 });
      let s = 0;
      clearInterval(lockTimer);
      lockTimer = setInterval(() => {
        s += 7; // runs fast on purpose: it is a story, not a measurement
        tag.textContent = `TRACK #05 · STILL ${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
      }, 120);
    },
    leave() { clearInterval(lockTimer); },
  },
  "s-signals": {
    enter(slide) {
      if (!signalsDrawn) { slide.querySelectorAll("svg.pen").forEach(drawPen); signalsDrawn = true; }
    },
  },
  "s-intro": {
    enter(slide) {
      const arc = slide.querySelector("#loop-arc");
      const len = arc.getTotalLength();
      gsap.set(arc, { strokeDasharray: len, strokeDashoffset: len });
      gsap.to(arc, { strokeDashoffset: 0, duration: 2.4, ease: "power2.inOut", delay: 0.4 });
      gsap.set("#loop-comet", { opacity: 1 });
      gsap.to("#loop-comet", { motionPath: { path: arc, align: arc, alignOrigin: [0.5, 0.5] }, duration: 7, ease: "none", repeat: -1 });
      slide.querySelectorAll(".node").forEach((n) => n.classList.remove("on"));
      gsap.fromTo(slide.querySelectorAll(".node"), { opacity: 0, scale: 0.85 }, { opacity: 1, scale: 1, duration: 0.9, stagger: 0.12, ease: EASE, delay: 0.5 });
    },
    leave() { gsap.killTweensOf("#loop-comet"); },
  },
  "s-how": {
    enter(slide) {
      slide.querySelectorAll(".pulse").forEach((p, i) => {
        gsap.fromTo(p, { attr: { cx: -20 } }, { attr: { cx: 1660 }, duration: 4.2, ease: "none", repeat: -1, delay: i * 2.1 });
      });
      document.getElementById("why-text").textContent = "";
    },
    leave(slide) { slide.querySelectorAll(".pulse").forEach((p) => gsap.killTweensOf(p)); whyTween?.kill(); },
  },
  "s-net": {
    enter(slide) {
      if (!net) net = initNet(document.getElementById("net3d"));
      net.stage(slide.querySelectorAll('.fragment.visible[data-fx="net"]').length);
      net.start();
    },
    leave() { net?.stop(); },
  },
  "s-models": {
    enter() {
      makeChart("models-chart", {
        type: "bar",
        data: {
          labels: MODELS.labels,
          datasets: [
            { label: "Single-dataset model", data: MODELS.before, backgroundColor: "rgba(127,144,136,0.35)", borderRadius: 6, barPercentage: 0.8, categoryPercentage: 0.62 },
            { label: "Multi-source YOLO11n", data: MODELS.after, backgroundColor: "#3ee08f", borderRadius: 6, barPercentage: 0.8, categoryPercentage: 0.62 },
          ],
        },
        options: {
          responsive: true, maintainAspectRatio: false,
          animation: { duration: 1400, easing: "easeOutQuart", delay: (c) => c.dataIndex * 120 + c.datasetIndex * 300 },
          scales: { y: { min: 0, max: 1, grid, ticks: { stepSize: 0.25 }, title: { display: true, text: "mAP50" } }, x: { grid: { display: false } } },
          plugins: { legend: { position: "top", align: "start", labels: { boxWidth: 14, boxHeight: 14, useBorderRadius: true, borderRadius: 3 } } },
        },
      });
    },
  },
  "s-edge": {
    enter() {
      makeChart("edge-chart", {
        type: "bar",
        data: {
          labels: EDGE.labels,
          datasets: [
            { type: "bar", label: "Raspberry Pi 4 · detection + tracking", data: EDGE.fps, backgroundColor: ["#5aa8ff", "#5aa8ff", "#3ee08f"], borderRadius: 8, barPercentage: 0.55 },
            { type: "line", label: "Per-bird tracking target · 5 fps", data: [5, 5, 5], borderColor: "#ffb547", borderDash: [8, 8], borderWidth: 2, pointRadius: 0 },
            { type: "line", label: "Flock indices need · 0.1 fps", data: [0.1, 0.1, 0.1], borderColor: "#3ee08f", borderDash: [2, 6], borderWidth: 2, pointRadius: 0 },
          ],
        },
        options: {
          responsive: true, maintainAspectRatio: false,
          animation: { duration: 1300, easing: "easeOutQuart", delay: (c) => c.dataIndex * 150 },
          scales: { y: { min: 0, max: 6, grid, title: { display: true, text: "frames per second" } }, x: { grid: { display: false } } },
          plugins: { legend: { position: "top", align: "start", labels: { boxWidth: 14, boxHeight: 3 } } },
        },
      });
    },
  },
  "s-flow": {
    enter(slide) { if (slide.querySelector(".phone-wrap.visible")) slide.querySelector("video").play().catch(() => {}); },
    leave(slide) { slide.querySelector("video")?.pause(); },
  },
  "s-live": {
    enter() {
      if (!box) box = initBox(document.getElementById("box3d"));
      box.start();
    },
    leave() { box?.stop(); },
  },
  "s-video": {
    enter(slide) {
      const v = slide.querySelector("video");
      v.currentTime = 0;
      v.play().catch(() => {});
    },
    leave(slide) { slide.querySelector("video").pause(); },
  },
  "s-cost": {
    enter(slide) {
      const legend = slide.querySelector("#cost-legend");
      legend.innerHTML = cost().map((c) => `<div class="li"><span class="sw" style="background:${c.c}"></span><span>${c.k}</span><span class="v">${c.v} TND</span></div>`).join("")
        + (DECK29 ? "" : `<div class="li" style="border:0"><span></span><span class="small-mono">First estimate · Tunisian retail · to confirm</span><span></span></div>`);
      makeChart("cost-chart", {
        type: "doughnut",
        data: { labels: cost().map((c) => c.k), datasets: [{ data: cost().map((c) => c.v), backgroundColor: cost().map((c) => c.c), borderColor: "#040706", borderWidth: 6, hoverOffset: 10 }] },
        options: {
          responsive: false, cutout: "74%", rotation: -90,
          animation: { animateRotate: true, duration: 1600, easing: "easeOutQuart" },
          plugins: { legend: { display: false }, tooltip: { enabled: true } },
        },
      });
    },
  },
};

/* Fragment-driven effects (data-fx on the fragment). */
const FRAG_FX = {
  "hook-turn": {
    show() {
      const lock = document.getElementById("lock");
      lock.classList.add("alert");
      gsap.fromTo(lock, { scale: 1.15 }, { scale: 1, duration: 0.8, ease: "elastic.out(1, 0.5)" });
      gsap.to(".s-hook .line:not(.big)", { opacity: 0.28, duration: 0.8, ease: EASE });
    },
    hide() {
      document.getElementById("lock").classList.remove("alert");
      gsap.to(".s-hook .line:not(.big)", { opacity: 1, duration: 0.6 });
    },
  },
  "trad-tags": {
    show(el) {
      gsap.fromTo(el.querySelectorAll(".tag"), { opacity: 0, scale: 0.6 }, { opacity: 1, scale: 1, duration: 0.6, stagger: 0.3, ease: "back.out(2)", delay: 0.35 });
    },
  },
  "loop-1": { show: () => lightNode(0), hide: () => lightNode(-1) },
  "loop-2": { show: () => lightNode(1), hide: () => lightNode(0) },
  "loop-3": { show: () => lightNode(2), hide: () => lightNode(1) },
  "loop-4": { show: () => lightNode(3), hide: () => lightNode(2) },
  "why-type": {
    show() {
      const el = document.getElementById("why-text");
      const txt = "Fan 60 % because 29.4 °C > 28.0 °C, the step-up point (band 24–28 °C, age 21 d)";
      const o = { n: 0 };
      whyTween?.kill();
      whyTween = gsap.to(o, { n: txt.length, duration: 2.4, ease: "none", onUpdate: () => (el.textContent = txt.slice(0, Math.round(o.n))) });
    },
    hide() { whyTween?.kill(); document.getElementById("why-text").textContent = ""; },
  },
  fault: {
    show(el) {
      const led = el.querySelector(".led");
      const chip = el.querySelector(".tagc .chip");
      const color = chip.classList.contains("a") ? "#ffb547" : chip.classList.contains("b") ? "#5aa8ff" : "#3ee08f";
      gsap.timeline()
        .fromTo(el, { opacity: 0, x: -30 }, { opacity: 1, x: 0, duration: 0.5, ease: EASE })
        .set(led, { background: "#ff5b4a", boxShadow: "0 0 16px #ff5b4a" }, 0)
        .fromTo([el.querySelector(".resp"), el.querySelector(".tagc")], { opacity: 0 }, { opacity: 1, duration: 0.5, stagger: 0.1 }, 0.6)
        .to(led, { background: color, boxShadow: `0 0 16px ${color}`, duration: 0.3 }, 0.6);
    },
    hide(el) { gsap.to(el, { opacity: 0, duration: 0.25 }); },
  },
  road: {
    show(el) {
      gsap.fromTo(el.querySelector(".fill"), { scaleX: 0 }, { scaleX: 1, duration: 2.0, ease: "power2.inOut" });
      gsap.fromTo(el.querySelectorAll(".ms"), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.7, stagger: 0.4, ease: EASE });
    },
  },
  net: {
    show(el) { net?.stage(Number(el.dataset.stage)); },
    hide(el) { net?.stage(Number(el.dataset.stage) - 1); },
  },
  pipe: {
    show(el) { showPipe(el); },
    hide(el) {
      const prev = [...el.parentElement.querySelectorAll(".st.visible")].filter((s) => s !== el).pop();
      showPipe(prev || { dataset: { img: "0", cap: "Cam 10 · raw fisheye frame" } });
    },
  },
  lay: {
    show(el) {
      gsap.fromTo(el, { opacity: 0, rotationX: 62, y: 70, transformPerspective: 1400 },
        { opacity: 1, rotationX: 0, y: 0, duration: 0.9, ease: EASE });
    },
    hide(el) { gsap.to(el, { opacity: 0, duration: 0.25 }); },
  },
  "phone-in": {
    show(el) {
      gsap.fromTo(el, { opacity: 0, y: 80, rotation: 3 }, { opacity: 1, y: 0, rotation: 0, duration: 1.0, ease: EASE });
      el.querySelector("video").currentTime = 0;
      el.querySelector("video").play().catch(() => {});
    },
    hide(el) { gsap.to(el, { opacity: 0, duration: 0.25 }); el.querySelector("video").pause(); },
  },
};

function lightNode(i) {
  document.querySelectorAll(".s-intro .node").forEach((n, k) => n.classList.toggle("on", k <= i));
}
function showPipe(step) {
  const imgs = document.querySelectorAll(".s-pipe .view img");
  imgs.forEach((im, k) => im.classList.toggle("on", String(k) === step.dataset.img));
  document.getElementById("pipe-cap").textContent = step.dataset.cap;
}

/* Signal diagrams: a top-down pen with seeded dots for each behaviour pattern. */
function rnd(seed) { let a = seed; return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function drawPen(svg) {
  const NS = "http://www.w3.org/2000/svg";
  const p = svg.dataset.pattern;
  const r = rnd(p.length * 97 + 13);
  const add = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); svg.appendChild(e); return e; };
  add("rect", { x: 4, y: 4, width: 292, height: 142, rx: 10, fill: "rgba(150,255,200,0.03)", stroke: "rgba(150,255,200,0.22)", "stroke-width": 1.5 });
  const dots = [];
  const pt = (x, y, c = "#cfe9dc") => dots.push(add("circle", { cx: x.toFixed(1), cy: y.toFixed(1), r: 5, fill: c, opacity: 0 }));
  const gauss = () => (r() + r() + r() - 1.5) / 1.5;
  if (p === "huddle") {
    add("circle", { cx: 150, cy: 75, r: 30, fill: "rgba(255,181,71,0.08)" });
    for (let i = 0; i < 30; i++) pt(150 + gauss() * 48, 75 + gauss() * 30);
  } else if (p === "spread") {
    for (let i = 0; i < 34; i++) pt(16 + r() * 268, 16 + r() * 118);
    for (let i = 0; i < 4; i++) add("path", { d: `M${40 + i * 70} 132 q 6 -8 12 0 q 6 8 12 0`, stroke: "#ff5b4a", fill: "none", "stroke-width": 1.4, opacity: 0.7 });
  } else if (p === "wall") {
    for (let i = 0; i < 34; i++) pt(150 + r() * 132, 16 + r() * 118);
    for (let i = 0; i < 3; i++) add("path", { d: `M14 ${40 + i * 35} h 50 l -8 -6 m 8 6 l -8 6`, stroke: "#ffb547", fill: "none", "stroke-width": 1.6 });
  } else if (p === "feeder") {
    add("circle", { cx: 150, cy: 75, r: 16, fill: "none", stroke: "#3ee08f", "stroke-width": 1.6 });
    for (let i = 0; i < 22; i++) { const a = (i / 22) * Math.PI * 2; pt(150 + Math.cos(a) * (28 + r() * 8), 75 + Math.sin(a) * (24 + r() * 6)); }
    for (let i = 0; i < 12; i++) pt(16 + r() * 268, 16 + r() * 118);
  } else if (p === "odd") {
    for (let i = 0; i < 33; i++) pt(16 + r() * 268, 16 + r() * 118);
    pt(214, 92, "#ff5b4a");
    add("rect", { x: 202, y: 80, width: 24, height: 24, fill: "none", stroke: "#ff5b4a", "stroke-width": 1.8, rx: 2 });
  }
  gsap.to(dots, { opacity: 1, duration: 0.4, stagger: 0.012, ease: "power2.out", delay: 0.2 });
  // Everyone but the odd bird keeps moving a little.
  if (p !== "huddle") dots.forEach((d) => { if (d.getAttribute("fill") !== "#ff5b4a") gsap.to(d, { attr: { cx: `+=${(r() - 0.5) * 14}`, cy: `+=${(r() - 0.5) * 10}` }, duration: 2 + r() * 2, yoyo: true, repeat: -1, ease: "sine.inOut" }); });
}

/* Fragments driven by GSAP start hidden (GSAP owns their opacity and transform). */
document.querySelectorAll('.fragment[data-fx="fault"], .fragment[data-fx="lay"], .fragment[data-fx="phone-in"]').forEach((el) => {
  el.classList.add("fx");
  gsap.set(el, { opacity: 0 });
});

deck.on("fragmentshown", (e) => {
  const el = e.fragment;
  FRAG_FX[el.dataset.fx]?.show?.(el);
  if (el.querySelector(".count") || el.classList.contains("count")) countUp(el);
});
deck.on("fragmenthidden", (e) => {
  const el = e.fragment;
  FRAG_FX[el.dataset.fx]?.hide?.(el);
  resetCounts(el);
});

deck.on("slidechanged", (e) => {
  leave(e.previousSlide);
  resetCounts(e.currentSlide);
  enter(e.currentSlide);
  updateHud(e.currentSlide);
  bg.goTo(e.currentSlide.dataset.cam, e.currentSlide.hasAttribute("data-dim"));
});

deck.on("ready", (e) => {
  const s = e.currentSlide;
  enter(s);
  updateHud(s);
  bg.goTo(s.dataset.cam, s.hasAttribute("data-dim"));
});
deck.initialize();
