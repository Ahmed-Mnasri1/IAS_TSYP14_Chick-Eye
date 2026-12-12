# 🎤 Chick-Eye · final pitch (Phase 3)

The final is **5 minutes of pitch + 5 minutes of Q&A**. The deck is `deck/final5.html`, with 19 slides in
four parts and a 6-slide appendix for the Q&A. Speaker notes on every slide give the words to say, the timing and the source of each number.

## ▶️ Present it

```powershell
npm --prefix pitch/deck install
npm --prefix pitch/deck run dev
```

Then open `http://localhost:5181/final5.html`. Keys: **→ / space** next build, **S** speaker notes, **F** full screen.
Everything is local (fonts, icons, 3D models, videos), so it works offline.

`Chick-Eye_Final_Presentation/` is the same deck exported as one offline HTML file with its media (open
`Chick-Eye_Presentation.html`). One offline file to share (images and videos inlined):

```powershell
cd pitch/deck; npx vite build --config vite.final5.config.js; python tools/embed_media.py dist_final5/final5.html ../share/Chick-Eye_final5.html
```

## 🗂️ The 19 slides (+ appendix)

| # | Slide | What it shows |
|---:|---|---|
| 1–2 | Cover · Hook | The demo box; a farmer cannot watch thousands of birds |
| 3 | Contents | The four parts of the talk |
| 4–5 | Industrial relevance · Problem and gap | Why air temperature alone fails the birds |
| 6–7 | Solution loop · Architecture | See → explain → act → check |
| 8 | **Inside the edge** | Pi pipeline (decode, detect, track, fuse), the three agent layers L1 / L2 / L3, the ESP32 safety layer, Pi time per frame |
| 9 | Key results | Measured numbers |
| 10–11 | What Phase 3 improved · Built on the bench | ESP32 safety layer, Pi ↔ ESP32 link, SMS with no internet, fallen chick |
| 12–13 | **Live demo · Video demo** | The box in front of the jury (3 scenarios); real barn footage at 1.2× (`media/demo_fast_final.mp4`), bird #026 on the phone |
| 14 | **The Pi crashes** | A cheap backup PC takes over in seconds (measured on the bench) |
| 15 | **A digital twin that sees failures coming** | A 12 s X-ray loop with a camera tour (cameras, sensor cabinet, fan B) and three charts: temperature forecast, twin check, Pi heartbeat. Film: `film4/` → `media/twin_xray.mp4` |
| 16 | Proposed enhancements | Water meter, weight from camera, air quality, night vision, pilot |
| 17–18 | Business · Impact | Kit + subscription, payback, energy and welfare |
| 19 | Thank you + Q&A loop | The demo video loops behind the questions |
| A1–A6 | Appendix | Closing the gaps: limits and fixes, learning loop, pilot protocol, barn-ready hardware, go to market |

The live demo and video demo add about a minute: the timings in the speaker notes are those of the 15-slide version.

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
* **X-ray twin loop (slide 15):** `film4/`, 12 s, seamless. Render it with
  `cd pitch/film4; npx hyperframes@0.9.16 render -o renders/chickeye_xray_twin_loop.mp4 -w 2`, then copy it to
  `deck/public/media/twin_xray.mp4`.

`deck/index.html` and `deck/deck29.html` are the earlier, longer decks (34 and 29 slides). They are kept
for the Q&A, when a jury member asks for detail.
