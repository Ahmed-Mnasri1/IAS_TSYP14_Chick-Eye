# 🎤 Chick-Eye · final pitch (Phase 3)

The final is **5 minutes of pitch + 5 minutes of Q&A**. The deck is `deck/final5.html`, with 15 slides in
four parts. Speaker notes on every slide give the words to say, the timing and the source of each number.

## ▶️ Present it

```powershell
npm --prefix pitch/deck install
npm --prefix pitch/deck run dev
```

Then open `http://localhost:5181/final5.html`. Keys: **→ / space** next build, **S** speaker notes, **F** full screen.
Everything is local (fonts, icons, 3D models, videos), so it works offline.

One offline file to share (images and videos inlined):

```powershell
cd pitch/deck; npx vite build --config vite.final5.config.js; python tools/embed_media.py dist_final5/final5.html ../share/Chick-Eye_final5.html
```

## 🗂️ The 15 slides

| # | Slide | What it shows |
|---:|---|---|
| 1–2 | Cover · Hook | The demo box; a farmer cannot watch thousands of birds |
| 3–4 | Industrial relevance · Problem and gap | Why air temperature alone fails the birds |
| 5–7 | Solution loop · Architecture · Key results | See → explain → act → check; measured numbers |
| 8–9 | Phase 3 · Built on the bench | ESP32 safety layer, Pi ↔ ESP32 link, SMS with no internet, fallen chick |
| 10 | **The Pi crashes** | A cheap backup PC takes over in seconds (measured on the bench) |
| 11 | **Time to danger** | The house's digital twin: minutes left if the fan, heater or power failed now (simulation, tested in E7) |
| 12 | Proposed enhancements | Water meter, weight from camera, air quality, night vision, pilot |
| 13–14 | Business · Impact | Kit + subscription, payback, energy and welfare |
| 15 | Thank you + Q&A loop | The demo video loops behind the questions |

Every number carries its label: **Real** (hardware or farm data), **Sim** (our code on a house model not yet
fitted to a real house) or **Est** (estimate).

## 🛠️ How it is built

* **Stack:** Reveal.js (slides), GSAP (builds), Three.js (3D background and camera network), Chart.js (cost).
* **Code:** `deck/src/main.js` (shared engine); `deck29.*` and `first10.css` (shared slide styles);
  `final5.css` and `final5.js` (this deck's slides and the crash animation).
* **3D assets:** made in Blender by `blender/make_assets.py` and `blender/make_hub_and_hero.py`.
* **Multi-camera video:** made with HyperFrames in `video/`. It shows real 4-camera barn footage, then our
  detections, the fused floor map and a 3D twin of the flock. Render it with
  `cd pitch/video; npx hyperframes@0.9.16 render -o renders/chickeye_multicam_demo.mp4 -w 2`.
* **Q&A loop:** the video behind the Q&A, in `qna_loop/`.

`deck/index.html` and `deck/deck29.html` are the earlier, longer decks (34 and 29 slides). They are kept
for the Q&A, when a jury member asks for detail.
