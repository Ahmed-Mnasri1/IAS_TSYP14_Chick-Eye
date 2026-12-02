// Effects of the combined 29-slide deck (deck29.html), keyed by each slide's data-k.
// Loaded after main.js, which owns Reveal (window.deck) and GSAP (window.gsap).
const deck = window.deck;
const gsap = window.gsap;
const EASE = "expo.out";

let timers = [];
const later = (ms, fn) => timers.push(setTimeout(fn, ms));
const clearLater = () => { timers.forEach(clearTimeout); timers = []; };
let live = []; // tweens to kill when leaving a slide
const keep = (t) => (live.push(t), t);
const killLive = () => { live.forEach((t) => t.kill()); live = []; };

const FX = {
  // 2 · The three lines appear together; the click (fragment hook29) swaps them for the camera line.
  hook(slide) {
    const big = slide.querySelector(".line.big");
    if (big.classList.contains("visible")) return HOOK.show(big, true);
    const trio = slide.querySelectorAll(".trio .line");
    gsap.set([big, slide.querySelector(".sub")], { opacity: 0 });
    keep(gsap.fromTo(trio, { opacity: 0, y: 24, filter: "blur(6px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.9, ease: "power3.out", delay: 0.5 }));
  },

  // 7 · Click 1: the other segments beep red. Click 2: they calm down and the target beeps green.
  market(slide) { marketState(slide); },

  // 12 · A dot runs round the loop and lights each step; after the first lap, "System in a loop".
  loop(slide) {
    const arc = slide.querySelector("#loop-arc");
    const comet = slide.querySelector("#loop-comet");
    const nodes = [...slide.querySelectorAll(".node")]; // Observe (top), Understand, Respond, Inform
    const sys = slide.querySelector(".sys");
    sys.classList.remove("beat");
    gsap.set(sys, { opacity: 0, scale: 0.9 });
    gsap.killTweensOf(comet);
    gsap.set(comet, { opacity: 1, x: 0, y: 0 }); // main.js moved it with a transform; we move cx / cy
    const LAP = 3.6;
    const state = { p: 0 };
    let lit = -1;
    keep(gsap.to(state, {
      p: 1, duration: LAP, ease: "none", repeat: -1, delay: 0.6,
      onUpdate() {
        const pt = arc.getPointAtLength(state.p * arc.getTotalLength());
        comet.setAttribute("cx", pt.x); comet.setAttribute("cy", pt.y);
        const k = Math.floor((state.p + 0.06) * 4) % 4;
        if (k !== lit) { lit = k; nodes.forEach((n, i) => n.classList.toggle("on", i === k)); }
      },
    }));
    keep(gsap.to(sys, { opacity: 1, scale: 1, duration: 0.9, ease: EASE, delay: 0.6 + LAP, onComplete: () => sys.classList.add("beat") }));
  },

  // 13 · Only the dots move along the pipe, over and over.
  how(slide) {
    slide.querySelectorAll(".pulse").forEach((p, i) => {
      keep(gsap.fromTo(p, { attr: { cx: -20 } }, { attr: { cx: 1660 }, duration: 4.2, ease: "none", repeat: -1, delay: i * 2.1 }));
    });
  },

  // 14 · One caption per click of the network.
  net(slide) { netCaption(slide); },

  // 23 · When the video ends, the farmer's phone slides in.
  video(slide) {
    const player = slide.querySelector(".player");
    const v = slide.querySelector("video");
    player.classList.remove("end");
    v.onended = () => showEnding(player);
  },
};

const HOOK = {
  show(big, instant) {
    const slide = big.closest("section");
    const trio = [...slide.querySelectorAll(".trio .line")];
    const sub = slide.querySelector(".sub");
    const lock = slide.querySelector("#lock");
    lock.classList.add("alert");
    if (instant) {
      gsap.set(trio, { opacity: 0 });
      gsap.set([big, sub], { opacity: 1, y: 0 });
      return;
    }
    keep(gsap.timeline()
      .to(trio, { opacity: 0, y: -16, filter: "blur(8px)", duration: 0.5, ease: "power2.in" })
      .fromTo(big, { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.9, ease: EASE })
      .fromTo(lock, { scale: 1.15 }, { scale: 1, duration: 0.8, ease: "elastic.out(1, 0.5)" }, "<")
      .fromTo(sub, { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: 0.6, ease: "power3.out" }, "<0.3"));
  },
  hide(big) {
    const slide = big.closest("section");
    slide.querySelector("#lock").classList.remove("alert");
    gsap.to([big, slide.querySelector(".sub")], { opacity: 0, duration: 0.3 });
    gsap.to(slide.querySelectorAll(".trio .line"), { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.6, delay: 0.2 });
  },
};

function showEnding(player) {
  player.classList.add("end");
  const phone = player.querySelector(".phone");
  const push = player.querySelector(".push");
  keep(gsap.timeline()
    .fromTo(player.querySelector(".say"), { opacity: 0, x: -40 }, { opacity: 1, x: 0, duration: 0.9, ease: EASE }, 0.2)
    .fromTo(phone, { opacity: 0, y: 120, rotation: 3 }, { opacity: 1, y: 0, rotation: 0, duration: 1.0, ease: EASE }, 0.1)
    .fromTo(push, { opacity: 0, y: -60 }, { opacity: 1, y: 0, duration: 0.7, ease: "back.out(1.6)" }, 1.0));
}

function marketState(slide) {
  const red = slide.querySelector('.fragment[data-fx="mk-red"]')?.classList.contains("visible");
  const green = slide.querySelector('.fragment[data-fx="mk-green"]')?.classList.contains("visible");
  const on = slide.querySelector(".seg.on");
  slide.querySelectorAll(".seg").forEach((s) => s.classList.toggle("no", !!red && !green && s !== on));
  on.classList.toggle("shine", !!green);
}

function netCaption(slide) {
  const n = slide.querySelectorAll('.fragment.visible[data-fx="net"]').length;
  slide.querySelectorAll(".netcap p").forEach((p, i) => p.classList.toggle("on", i === n));
}

/* 6 · The gap: one click wipes the evidence away and writes the gap, with beeping warning signs. */
function splitWords(p) {
  if (p.dataset.split) return;
  p.dataset.split = "1";
  const walk = (node) => {
    [...node.childNodes].forEach((c) => {
      if (c.nodeType === 3) {
        const frag = document.createDocumentFragment();
        c.textContent.split(/(\s+)/).forEach((w) => {
          if (!w) return;
          if (/^\s+$/.test(w)) frag.appendChild(document.createTextNode(w));
          else { const s = document.createElement("span"); s.className = "w"; s.textContent = w; frag.appendChild(s); }
        });
        c.replaceWith(frag);
      } else walk(c);
    });
  };
  walk(p);
}
const GAP = {
  show(el, instant) {
    const slide = el.closest("section");
    const before = slide.querySelector(".before");
    const title = el.querySelector(".gtitle span");
    const warns = el.querySelectorAll(".warn");
    const text = el.querySelector(".gtext");
    splitWords(text);
    const words = text.querySelectorAll(".w");
    el.classList.add("on");
    if (instant) {
      gsap.set(before, { opacity: 0, clipPath: "inset(0 0 0 100%)" });
      gsap.set([title, ...warns, ...words], { opacity: 1, yPercent: 0, y: 0, scale: 1, filter: "none" });
      warns.forEach((w) => w.classList.add("beep"));
      return;
    }
    keep(gsap.timeline()
      .to(before.children, { clipPath: "inset(0 0 0 100%)", opacity: 0, duration: 0.7, ease: "power3.inOut", stagger: 0.12 })
      .set(before, { opacity: 0 })
      .fromTo(title, { yPercent: 110, opacity: 1 }, { yPercent: 0, duration: 0.9, ease: EASE }, "-=0.1")
      .fromTo(warns, { opacity: 0, scale: 0.3 }, { opacity: 1, scale: 1, duration: 0.7, ease: "back.out(2.4)", stagger: 0.12 }, "<0.25")
      .add(() => warns.forEach((w) => w.classList.add("beep")))
      .fromTo(words, { opacity: 0, y: 14, filter: "blur(6px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.45, ease: "power2.out", stagger: 0.045 }, "+=0.1"));
  },
  hide(el) {
    const slide = el.closest("section");
    const before = slide.querySelector(".before");
    killLive();
    el.classList.remove("on");
    el.querySelectorAll(".warn").forEach((w) => w.classList.remove("beep"));
    // the instant show (arriving back on the slide) clipped the table itself, not only its rows
    gsap.set(before, { opacity: 1, clipPath: "none" });
    gsap.fromTo(before.children, { clipPath: "inset(0 0 0 100%)", opacity: 0 }, { clipPath: "inset(0 0 0 0%)", opacity: 1, duration: 0.6, ease: "power3.out", stagger: 0.1 });
  },
};

function enter(slide) {
  clearLater();
  killLive();
  FX[slide.dataset.k]?.(slide);
  const gap = slide.querySelector('.fragment[data-fx="gap29"]');
  if (gap) {
    if (gap.classList.contains("visible")) GAP.show(gap, true);
    else { gap.classList.remove("on"); gsap.set(slide.querySelector(".before"), { opacity: 1, clipPath: "none" }); gsap.set(slide.querySelector(".before").children, { clipPath: "inset(0 0 0 0%)", opacity: 1 }); }
  }
}

deck.on("slidechanged", (e) => {
  if (e.previousSlide?.dataset.k === "video") e.previousSlide.querySelector(".player").classList.remove("end");
  enter(e.currentSlide);
});
deck.on("fragmentshown", (e) => {
  if (e.fragment.dataset.fx?.startsWith("mk-")) marketState(e.fragment.closest("section"));
  if (e.fragment.dataset.fx === "gap29") GAP.show(e.fragment);
  if (e.fragment.dataset.fx === "hook29") HOOK.show(e.fragment);
  if (e.fragment.dataset.fx === "net") netCaption(e.fragment.closest("section"));
});
deck.on("fragmenthidden", (e) => {
  if (e.fragment.dataset.fx?.startsWith("mk-")) marketState(e.fragment.closest("section"));
  if (e.fragment.dataset.fx === "gap29") GAP.hide(e.fragment);
  if (e.fragment.dataset.fx === "hook29") HOOK.hide(e.fragment);
  if (e.fragment.dataset.fx === "net") netCaption(e.fragment.closest("section"));
});
if (deck.isReady()) enter(deck.getCurrentSlide());
else deck.on("ready", (e) => enter(e.currentSlide));
