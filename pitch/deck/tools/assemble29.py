"""Build deck29.html, the combined 29-slide deck, from three sources:

  index.html              the 34-slide deck ("P1"), slides picked by their data-cam
  first10.html            the 10-slide v2 ("P2"), slides picked by their class
  slides/deck29-new.html  the new slides, picked by data-key

Each carried-over slide gets only the edits listed next to it; every edit must match exactly once, so a
change in a source file stops the build instead of silently skipping an edit.
Run from pitch/deck:  python tools/assemble29.py
"""
import re
from pathlib import Path

DECK = Path(__file__).resolve().parents[1]


def sections(text):
    return re.findall(r"(<section\b.*?</section>)", text, re.S)


def by_attr(secs, pattern):
    hits = [s for s in secs if re.search(pattern, s.split(">", 1)[0])]
    assert len(hits) == 1, f"{pattern}: {len(hits)} matches"
    return hits[0]


def edit(s, *pairs, count=1):
    for a, b in pairs:
        n = s.count(a)
        assert n == count or (count is None and n >= 1), f"edit expected {count} match(es), got {n}: {a[:70]!r}"
        s = s.replace(a, b)
    return s


def set_section(s, label=None, static=False, notes=None, key=None):
    head, rest = s.split(">", 1)
    if key:
        head += f' data-k="{key}"'
    if label:
        head = re.sub(r'data-section="[^"]*"', f'data-section="{label}"', head)
    if static and "data-static" not in head:
        head += " data-static"
    s = head + ">" + rest
    if notes is not None:
        if "<aside" in s:
            s = re.sub(r'<aside class="notes">.*?</aside>', f'<aside class="notes">{notes}</aside>', s, flags=re.S)
        else:
            s = s.replace("</section>", f'  <aside class="notes">{notes}</aside>\n</section>')
    return s


def real_counts(s):
    """Count-up spans start at their real value, so a static view or print never shows 0."""
    return re.sub(r'(<[^>]*class="count"[^>]*data-to="(\d+)"[^>]*>)0(</)', r"\g<1>\g<2>\g<3>", s)


def main():
    idx = (DECK / "index.html").read_text(encoding="utf-8")
    p1 = sections(idx)
    p2 = sections((DECK / "first10.html").read_text(encoding="utf-8"))
    new = sections((DECK / "slides/deck29-new.html").read_text(encoding="utf-8"))
    P1 = lambda cam: by_attr(p1, rf'data-cam="{cam}"')
    P2 = lambda cls: by_attr(p2, rf'class="{cls}"')
    N = lambda key: by_attr(new, rf'data-key="{key}"')
    TW = "TO WRITE."
    NET_NOTES = ("Four clicks, one layer of traffic each. "
                 "1: \"Each camera's video goes to YOLO11n, which finds every bird in every frame.\" "
                 "2: \"ByteTrack follows each bird from frame to frame with one ID. Boxes and IDs go to the Pi on one MQTT topic per camera. Cameras never talk to each other: the fusion service on the Pi links overlapping views into one floor map, so a bird seen twice is counted once.\" "
                 "3: \"Everything inside the dashed outline runs on the Raspberry Pi: detection, tracking, fusion and the agent with its three levels (L1 rules, L2 predictive, L3 behaviour in shadow mode). The Pi computes the flock indices. The temperature and humidity probes are wired to the ESP32, which sends T and RH to the agent. The agent picks a fan target with a reason, and the ESP32 drives the fan by PWM while reading its tachometer.\" "
                 "4: \"When one bird looks wrong, the Pi sends a health event with a ten-second clip; Firebase pushes it to the farmer's app. Critical alarms the farmer does not acknowledge go out as SMS to three numbers, sent by the ESP32 itself through a phone, with no Pi and no internet needed.\" "
                 "Sources: docs/system-overview.md (probes and tachometer on the ESP32, SMS gateway), docs/multi-camera.md (YOLO + ByteTrack per camera, fusion on the Pi), docs/architecture.md (120 s SMS escalation).")
    COST_NOTES = '"Our prototype costs about 810 dinars in parts. A kit for a 10,000-bird house is about 2,300 dinars. Such a house loses about 26,500 dinars of birds a year today. If deaths fall as much as in the published study, 16.5 %, that is about 4,400 dinars a year, so the kit pays back in about six months. Separately, putting the fans on variable speed saves about a third of fan electricity in our simulation." Prices are Tunisian retail estimates. Prototype parts: vision 575 + control and safety 172 + sensing 62 = 809 TND (enclosure, printed flock and fan left out of this count). Reference farm from docs/economics.md: 10,000 birds, ≈ 26,500 TND/yr lost, 16.5 % mortality cut (Daniel et al. 2024, a literature transfer, not a measurement) ≈ 4,400 TND/yr, payback 2,300 / 4,400 ≈ 6 months. −36 % kWh: E2 simulation, needs variable-speed drives.'
    APP_TECH = '''  <div class="apptech fragment" data-fx="apptech">
    <div class="at-card"><i class="ph-light ph-device-mobile"></i><b>Flutter</b><p>One code base for Android, iOS and the web. English and Arabic, right to left.</p></div>
    <div class="at-card"><i class="ph-light ph-fire"></i><b>Firebase</b><p>Sign-in with farmer roles, a live database, push alerts. Only the farmer can acknowledge or take control.</p></div>
    <div class="at-card"><i class="ph-light ph-cpu"></i><b>Fed by the Pi</b><p>The Pi mirrors its state every minute, with an offline queue. On the farm Wi-Fi, the camera streams straight from the Pi.</p></div>
    <div class="at-row"><span class="chip g"><span class="dot"></span>Live charts</span><span class="chip g"><span class="dot"></span>Alert clips</span><span class="chip g"><span class="dot"></span>Spoken Arabic answers</span><span class="chip g"><span class="dot"></span>177 automated tests</span></div>
  </div>'''

    out = []
    TOC = re.compile(r'\s*<div class="toc" data-in>.*?</div>(</div>)', re.S)

    # 1 · Cover (P2-1): grey subtitle out, IEEE logos in.
    s = P2("s-cover")
    s = edit(s, ('    <p class="tag" data-in>Smart Poultry Guardian: continuous monitoring and early warning for small and medium commercial poultry farms.</p>\n',
                 '    <div class="logos"><img src="media/logos/supcom_ieee_sb.png" alt="SUP\'COM IEEE Student Branch" /><img src="media/logos/ias_supcom.png" alt="IEEE IAS Sup\'Com Student Branch Chapter" /></div>\n'))
    out.append(set_section(s, static=True, notes=TW))

    # 2 · Hook (P1 02/34): the three lines appear together; one click swaps them for the camera line (src/deck29.js).
    s = P1("hook")
    s, n = re.subn(r'<p class="line" data-in>(.*?)</p>\s*<p class="line fragment">(.*?)</p>\s*<p class="line fragment">(.*?)</p>\s*<p class="line big fragment" data-fx="hook-turn">',
                   r'<div class="trio"><p class="line">\1</p><p class="line">\2</p><p class="line">\3</p></div>\n          <p class="line big fragment fx" data-fx="hook29">', s, flags=re.S)
    assert n == 1, n
    s = edit(s, ('<div class="sub fragment">', '<div class="sub">'))
    out.append(set_section(s, key="hook"))

    # 3 · Timeline (new, drawn as a scale).
    out.append(N("timeline"))

    # 4 · National industry (P2-3): bottom row and the sources line out.
    s = P2("s-x s-ind")
    s = re.sub(r'\s*<div class="strip" data-in>.*?</div>\n        </div>\n', "\n", s, count=1, flags=re.S)
    assert 'class="strip"' not in s
    s, n = re.subn(r'\s*<div class="src" data-in>Sources:.*?</div>', "", s)
    assert n == 1, n
    out.append(set_section(s, static=True, notes=TW))

    # 5 · Unseen. Unheard. Unconnected. (P2-4): new title, grey middle text out.
    s = P2("s-problem")
    s = re.sub(r'<h2 class="display d-m q".*?</h2>',
               '<h2 class="display d-l uuu">Unseen<em>.</em> Unheard<em>.</em> Unconnected<em>.</em></h2>', s, count=1, flags=re.S)
    s, n = re.subn(r"\n\s*<p>[^<]*</p>", "", s)
    assert n == 3, n
    out.append(set_section(s, static=True, notes=TW))

    # 6 · Research + gap (new markup; one click wipes the table and shows the gap).
    out.append(N("research"))

    # 7 · Target market (P2-8): grey footnote out, shorter card texts; the target lights up (src/deck29.js).
    s = P2("s-x s-market")
    s, n = re.subn(r'\s*<div class="src" data-in>Initial market.*?</div>', "", s)
    assert n == 1, n
    s = edit(s, ("<p>Manual watching, little infrastructure, small budget.</p>", "<p>Small budget, little infrastructure.</p>"),
             ("<p>Real production, basic fans and heaters, no smart monitoring, hard nights.</p>", "<p>Real production, no smart monitoring.</p>"),
             ("<p>Bigger losses if a problem is missed, more climate equipment.</p>", "<p>More equipment, bigger losses.</p>"),
             ("<p>Existing automation, multi-house, enterprise integration.</p>", "<p>Already automated.</p>"))
    s = s.replace("</section>", '  <span class="fragment fx" data-fx="mk-red"></span><span class="fragment fx" data-fx="mk-green"></span>\n</section>')
    out.append(set_section(s, static=True, notes=TW + " Two clicks: 1, the other segments beep red (not for now); 2, they calm down and our target beeps green. Segment ranges are our strategic segmentation, to be validated with farmer interviews (footnote removed from the slide).", key="market"))

    # 8 · Why not the others (new, simpler two halves).
    out.append(N("whynot"))

    # 9 · P1 05/34: the small grey subtitle in white.
    out.append(edit(P1("trad"), ('<div class="small-mono" style="margin-bottom:10px">What a classic controller does</div>',
                                 '<div class="small-mono" style="margin-bottom:10px;color:var(--ink)">What a classic controller does</div>')))

    # 10 · P1 06/34: grey text in the cards out.
    s = P1("signals")
    s, n = re.subn(r"<h4>([^<]*)</h4><p>[^<]*</p>", r"<h4>\1</h4>", s)
    assert n == 5, n
    out.append(s)

    # 11 · Divider "The solution" (07/34 style), chip list out.
    s, n = TOC.subn(r"\1", P1("div2"))
    assert n == 1
    out.append(s)

    # 12 · Smart Poultry Guardian (P1 08/34): a dot loops round the circle, then "System in a loop" (src/deck29.js).
    s = P1("intro")
    s = edit(s, ('<section class="s-intro"', '<section class="s-intro s-loop2"'),
             ('          <div class="eyebrow" data-in data-scramble>Part II · Introducing</div>\n', ""),
             ('<div class="center-label"><div class="small-mono">The camera starts the loop</div><div class="small-mono green" style="margin-top:8px">and checks it worked</div></div>',
              '<div class="center-label sys"><span>System</span><span>in a loop</span></div>'))
    s, n = re.subn(r"<p>[^<]*</p></div>", "</div>", s)
    assert n == 4, n
    s = re.sub(r'\s*<span class="fragment fx" data-fx="loop-\d"></span>', "", s)
    assert "loop-1" not in s
    out.append(set_section(s, key="loop"))

    # 13 · How it works (P1 09/34): no Why line, no chips, labels above the cards; only the dots move.
    s = P1("how")
    s, n = re.subn(r'\s*<div class="why fragment fx".*?</div>\s*</div>', "", s, flags=re.S)
    assert n == 1, n
    s, n = re.subn(r'\s*<div class="metric fragment">.*?</div>', "", s)
    assert n == 5, n
    s, n = re.subn(r'<div class="shell card"><div class="core"><span class="k">([^<]*)</span>', r'<div class="kt">\1</div><div class="shell card"><div class="core">', s)
    assert n == 5, n
    s = edit(s, ("M0 95 H1640", "M0 150 H1640"),
             ("<p>Several views fused into one floor map.</p>", "<p>Several views, one floor map.</p>"),
             ("<p>YOLO11n finds every bird on a Raspberry Pi.</p>", "<p>YOLO11n finds every bird.</p>"),
             ("<p>Behaviour + T + RH → one decision.</p>", "<p>Behaviour + T + RH.</p>"),
             ("<p>Drives the fan within hard safety limits.</p>", "<p>Fan within safe limits.</p>"),
             ('<p>Alerts, live status, clips, and "Why?".</p>', "<p>Alerts and live status.</p>"))
    s = edit(s, ('cy="95"', 'cy="150"'), count=2)
    out.append(set_section(s, static=True, key="how"))

    # 14 · Camera network (P1 12/34): one caption per click instead of labels on the links (src/net3d.js, deck29 mode).
    s = P1("net")
    s = edit(s, ("<span>Cameras that <em>talk to each other.</em></span>", "<span>Many eyes, <em>one decision.</em></span>"))
    s = edit(s, ('<div class="stage" id="net3d"></div>', '''<div class="stage" id="net3d"></div>
  <div class="netcap">
    <p class="on">Several cameras watch the pen, with overlapping views.</p>
    <p><b>1</b>Each camera's video goes to YOLO11n, which finds every bird.</p>
    <p><b>2</b>ByteTrack keeps each bird's ID; the Pi joins the views into one map.</p>
    <p><b>3</b>The ESP32 reads T and RH, the agent on the Pi decides, the ESP32 runs the fan.</p>
    <p><b>4</b>A clip goes to the farmer's app; with no answer, the ESP32 sends SMS.</p>
  </div>'''))
    out.append(set_section(s, key="net", notes=NET_NOTES))

    # 15 · Detector (P1 14/34): the caveat out, one white line that sums it up.
    s = P1("models")
    s = edit(s, ('<div class="fact fragment"><p class="note">Honest caveat: the angled-view jump (0.38 → 0.97) is on camera setups that were also in training. Next test: leave one setup out.</p></div>',
                 '<div class="fact fragment"><p class="sum">One 5.3 MB model, trained on farms in three countries. It holds <em>0.97</em> on a barn it never saw, and finds <em>99.8 %</em> of the birds in a held-out pen video.</p></div>'))
    s = edit(s, ("Source: cv-feasibility/multisource-retraining-report.md.</aside>",
                 "Source: cv-feasibility/multisource-retraining-report.md. Summary line: PIO (Panama), ChickenDet (USA), Big Broiler (Belgium); recall 0.851 → 0.998 on overhead clip 091 (a setup also in training), mAP50 0.97 on unseen house F4. Caveat moved here: the angled-view jump (0.38 → 0.97) is on camera setups that were also in training; next test: leave one setup out.</aside>"))
    out.append(s)

    # 16 · Multi-camera fusion (P1 15/34): "four" → "multiple" on this slide only.
    s = P1("fusion")
    s = edit(s, ("<span>Four views, <em>one count.</em></span>", "<span>Multiple views, <em>one count.</em></span>"),
             ("No blind spot with four cameras.", "No blind spot with multiple cameras."),
             ("On real four-camera footage", "On real multiple-camera footage"),
             ('alt="Four camera views and the fused floor map"', 'alt="Multiple camera views and the fused floor map"'))
    out.append(s)

    # 17 · Edge: one bird at four qualities (new, measured on the Pi).
    out.append(N("quality"))

    # 18 · Per-bird twin (P1 19/34): gate chips out, the hard part in clear white.
    s = P1("sick")
    s, n = re.subn(r'\s*<div class="gate fragment">.*?</div>', "", s)
    assert n == 1, n
    s = edit(s, ('<p class="gal-note fragment">The hard part: a sleeping or drinking bird can look like a sick one. That is why the farmer confirms every alert.</p>',
                 '<p class="hard fragment"><span class="chip r">The hard part</span>A sleeping or drinking bird can look like a sick one. <b>Each bird is compared with its own flock, so a resting flock raises no alarm</b>, and the farmer confirms every alert.</p>'))
    out.append(s)

    # 19 · Measurements (new, from existing reports).
    out.append(N("measures"))

    # 20 · App (P1 22/34): new title, footnote out, white captions (CSS).
    s = P1("phones")
    s = edit(s, ('<div class="eyebrow red" data-in data-scramble>Part IV · In the farmer\'s app</div>',
                 '<h2 class="display d-s" data-in>From the camera\'s eye <em>to the farmer\'s screen.</em></h2>'))
    s, n = re.subn(r'\s*<p class="foot small-mono">Screens recreated.*?</p>', "", s)
    assert n == 1, n
    s = s.replace("  <aside", APP_TECH + "\n  <aside", 1)
    s = set_section(s, notes='"These are our app\'s screens: the alert, the red box with its timeline, and the confirmed alert that becomes a label." (click) "How we built it: one Flutter code base for Android, iOS and the web, in English and Arabic. Firebase gives us sign-in with roles, the live database and push notifications. The Raspberry Pi mirrors its state to Firebase with an offline outbox, and on the farm Wi-Fi the app streams the camera straight from the Pi." Sources: app/pubspec.yaml (firebase_core, firebase_auth, cloud_firestore, firebase_messaging, fl_chart, video_player, flutter_tts), backend/bridge (Firestore mirror, outbox, FCM), config/farm.yaml cloud (state every 60 s), firebase rules tests, app tests (177).')
    out.append(s)

    # 21 · Divider "Proof" (P1 23/34), chip list out.
    s, n = TOC.subn(r"\1", P1("div5"))
    assert n == 1
    out.append(s)

    # 22 · Live demo: 24/34's box with three scenarios, animated like 25/34. 23 · Video (26/34), faster, phone ending.
    out.append(N("demo"))
    out.append(N("video"))

    # 24 · Divider "Business" (P1 27/34), chip list out. 25 · Cost (28/34).
    s, n = TOC.subn(r"\1", P1("div6"))
    assert n == 1
    out.append(s)
    # 25 · Cost scaled to the target: a 5,000-bird house, same model as docs/economics.md (losses scale with birds).
    s = P1("cost")
    s = edit(s, ("Cheap enough to pay for itself <em>in one season.</em>", "Cheap enough to pay for itself <em>in about six months.</em>"),
             ('Barn kit, 4 cameras</span><span class="num">≈ 2.3k', 'Kit for a 10,000-bird house</span><span class="num">≈ 2.3k'),
             ('<span class="count" data-to="960">0</span>', '<span class="count" data-to="810">0</span>'))
    s = set_section(s, notes=COST_NOTES)
    out.append(s)

    # 26 · Business model canvas (P1 29/34): new title, all at once, two boxes outlined in white.
    s = P1("bmc")
    s = edit(s, ("<span>Kit + subscription, <em>per poultry house.</em></span>",
                 "<span>Our business model: <em>a kit, then a subscription.</em></span>"),
             ("<p>Medium broiler farms (5k–30k birds) · integrators · breeders</p>",
              "<p>Small-to-medium broiler farms (1,000–5,000 birds) · next 5,000–10,000 · integrators</p>"))
    s, n = re.subn(r'(<div class="(?:kp|ka|vp|cr|cs|kr|ch|cost|rev)) fragment"', r'\1"', s)
    assert n == 9, n
    out.append(set_section(s, static=True))

    # 27 · Limitations · 28 · What's next · 29 · Thank you (new).
    out.append(N("lim"))
    out.append(N("next"))
    out.append(N("thanks"))

    assert len(out) == 29, len(out)
    body = "\n\n".join("      " + real_counts(s).replace(' data-key="', ' data-k="') for s in out)

    head, rest = idx.split('<div class="slides">', 1)
    tail = rest[rest.rindex("</section>") + len("</section>"):]
    tail = tail.replace('<script type="module" src="/src/main.js"></script>',
                        '<script type="module">\n    import "/src/main.js";\n    import "/src/first10.css";\n    import "/src/deck29.css";\n    import "/src/deck29.js";\n  </script>')
    head = head.replace("Pitch</title>", "Pitch (29 slides)</title>").replace("<body>", '<body data-deck="29">')
    html = head + '<div class="slides">\n\n' + body + "\n" + tail
    (DECK / "deck29.html").write_text(html, encoding="utf-8")
    print("deck29.html:", len(out), "slides")


if __name__ == "__main__":
    main()
