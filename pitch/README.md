# Chick-Eye · Phase 3 pitch (first draft)

Two parts: the animated deck and the 30 s multi-camera video it plays on slide 9.

## Present the deck

```powershell
npm --prefix pitch/deck install
npm --prefix pitch/deck run present
```

To share it: `npm --prefix pitch/deck run build` writes `pitch/deck/dist/`, a version that opens by double-clicking
`index.html` (JS, fonts and 3D models inlined; videos and images in `dist/media/`). The zipped copy for sharing is
`pitch/share/Chick-Eye-Pitch.zip` (not committed: rebuild it from `dist/`).

Opens a local page (works offline: fonts, icons, models and libraries are local). Keys: → / space next build,
**S** speaker notes (script and sources for every slide), **F** full screen. Clicks reveal content inside a
slide before moving on. No timers: the length is open, filter slides later.

**Timed cuts for the final** (the full deck stays the default, for Q&A):

| URL | Slides | Script |
|---|---:|---|
| `http://localhost:5181/?cut=5` | 13 | [`SCRIPT_5MIN.md`](SCRIPT_5MIN.md): the format in the challenge rules (5 min + 5 min Q&A), with Q&A answers |
| `http://localhost:5181/?cut=8` | 19 | [`SCRIPT_8MIN.md`](SCRIPT_8MIN.md): only if the organisers confirm a longer slot |

34 slides in seven parts:

| Part | Slides |
|---|---|
| Prologue | Cover (Blender render of the demo box) · Hook |
| I · The problem | Divider · Problem · Why today's systems fail · What birds tell us (5 behaviour signals) |
| II · The solution | Divider · Smart Poultry Guardian loop · How it works · What's different |
| III · Under the hood | Divider · **Camera network (3D, 4 clicks)** · Vision pipeline · Detector accuracy · Multi-camera fusion · Edge (Pi) · Control & safety layers |
| IV · One sick chicken | Divider · Per-bird digital twin · What our tests say · Camera to phone (7 hops + phone) · App screens (3 phones) |
| V · Proof | Divider · **Live demo** · Failure scenarios · **Video demo** |
| VI · Business | Divider · Cost · Business model canvas |
| VII · What's next | Divider · Limitations · Impact & vision · Roadmap · Thank you |

Stack: Reveal.js (frame), GSAP (builds, ScrambleText labels, masked headlines), Three.js (floating cameras,
camera-network scene with bloom, demo box), Chart.js (cost, detector accuracy, Pi speed).
Type: Hubot Sans (expanded display), Mona Sans (body), Martian Mono (HUD), all open source.
3D assets: `pitch/blender/make_assets.py` (camera, chicken) and `make_hub_and_hero.py` (Pi hub, ESP32, cover render).
Slide sources: existing slides live in `deck/index.html`; second-pass slides in `deck/slides/new-sections.html`,
merged by `deck/tools/assemble.py` (it also sets the part order).

The phone screens on slides 21–22 are recreated in HTML from the Flutter app's code (texts, colours, Manrope);
the clip on them is our detector's real output on barn footage.

## The video (`pitch/video`, HyperFrames)

Real 4-camera barn footage (MVBroTrack sample 1) → our detections → fused floor map (197 boxes →
104 birds) → a 3D digital twin driven by the dataset's ground-truth tracks, flagging bird #026
(−78 % activity vs the flock). The per-bird risk scores are a **concept preview**, labelled as such.

```powershell
cd pitch/video; npx hyperframes@0.9.16 render -o renders/chickeye_multicam_demo.mp4 -w 2
```

Then copy the MP4 to `pitch/deck/public/media/demo.mp4`. Data prep scripts are in `pitch/video/tools`
(`prep_twin.py`, `chicken_geo.py`, `build_three.sh`). 3D assets: `pitch/blender/make_assets.py`.

## Still to decide (team)

- Hook wording (doc says "not settled").
- Real prices for slide 10 (all current figures are placeholders).
- Live demo: our crowding code reads a centre gathering as "cold"; agree how to explain the fan reacting.

## The 29-slide deck (`deck29.html`)

The combined deck: the 34-slide deck and the 10-slide v2 (`deck/first10.html`) merged per the team's
slide spec. `deck/tools/assemble29.py` builds `deck/deck29.html` from `index.html`, `first10.html` and the
new slides in `deck/slides/deck29-new.html`, applying each listed edit (it stops if an edit no longer matches).
Styles: `deck/src/first10.css`, `deck/src/deck29.css`. Slides marked `data-static` have no animation.
Effects of this deck only (hook sequence, gap reveal, market flash, loop, video ending): `deck/src/deck29.js`.
`deck/src/net3d.js` draws a calmer network when the page body has `data-deck="29"`. The video slide plays
`media/demo_fast.mp4` (demo.mp4 at 3.5-34 s, 1.2x, no title or end card; ends on the twin card).

```powershell
python pitch/deck/tools/assemble29.py
npm --prefix pitch/deck run dev            # then http://localhost:5181/deck29.html
```

One offline file for sharing (images, logos and video inlined, about 22 MB):

```powershell
cd pitch/deck; npx vite build --config vite.deck29.config.js; python tools/embed_media.py dist29/deck29.html ../share/Chick-Eye_deck29.html
```

`pitch/share/Chick-Eye_deck29.pdf` is a 30-page capture (slide 6 twice: before and after the gap click) of that file (all builds shown). Slide 18's
one-chicken example comes from `cv-feasibility/scripts/one_bird_quality.py` (the Pi's own logged tracks).
