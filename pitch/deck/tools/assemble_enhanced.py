"""Build enhanced.html, the "Enhanced tech slides" preview deck, without touching deck29.html.

  slides/enhanced-tech.html  new slides (intro, architecture, edge, control & safety), picked by data-key
  deck29.html                detector and fusion slides, copied with "where it was measured" tags added

Run from pitch/deck after tools/assemble29.py:  python tools/assemble_enhanced.py
"""
import re
from pathlib import Path

DECK = Path(__file__).resolve().parents[1]


def sections(text):
    return re.findall(r"(<section\b.*?</section>)", text, re.S)


def pick(secs, pattern):
    hits = [s for s in secs if re.search(pattern, s.split(">", 1)[0])]
    assert len(hits) == 1, f"{pattern}: {len(hits)} matches"
    return hits[0]


def edit(s, a, b):
    assert s.count(a) == 1, f"expected 1 match: {a[:70]!r}"
    return s.replace(a, b)


def main():
    d29 = (DECK / "deck29.html").read_text(encoding="utf-8")
    old = sections(d29)
    new = sections((DECK / "slides/enhanced-tech.html").read_text(encoding="utf-8"))
    N = lambda k: pick(new, rf'data-key="{k}"').replace(' data-key="', ' data-k="')

    det = pick(old, r'data-section="Part III — Detector"')
    det = edit(det, '<span class="small-mono">Unseen barn · ChickenDet F4</span>',
               '<span class="small-mono">Unseen barn · ChickenDet F4 <span class="chip b">PC · held out</span></span>')
    det = edit(det, '<span class="small-mono">Training</span>', '<span class="small-mono">Training <span class="chip b">PC</span></span>')

    fus = pick(old, r'data-section="Part III — Multi-camera fusion"')
    fus = edit(fus, '<aside class="notes">', '<p class="where" data-in><span class="chip b">PC</span>Real barn footage · 130 broilers · MVBroTrack</p>\n  <aside class="notes">')

    out = [N("intro"), N("arch"), det, fus, N("edge"), N("ctrl")]
    head, rest = d29.split('<div class="slides">', 1)
    tail = rest[rest.rindex("</section>") + len("</section>"):]
    tail = tail.replace('    import "/src/deck29.js";\n', '    import "/src/deck29.js";\n    import "/src/enhanced.css";\n')
    assert "enhanced.css" in tail
    head = head.replace("Pitch (29 slides)</title>", "Enhanced tech slides</title>")
    html = head + '<div class="slides">\n\n' + "\n\n".join("      " + s for s in out) + "\n" + tail
    (DECK / "enhanced.html").write_text(html, encoding="utf-8")
    print("enhanced.html:", len(out), "slides")


if __name__ == "__main__":
    main()
