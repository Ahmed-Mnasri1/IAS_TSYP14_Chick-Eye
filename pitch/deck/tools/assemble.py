"""Merge slides/new-sections.html into index.html in the deck's part order (second pass).

Existing slides are kept by their s-* class; new ones come from <!--@name--> blocks.
Also: removes the pitch timers, moves the business model canvas to its own slide,
and renames eyebrows / HUD sections to the seven parts. Safe to re-run: it rebuilds from
the slides it finds, in ORDER.
"""
import re
from pathlib import Path

root = Path(__file__).resolve().parent.parent
index = (root / "index.html").read_text(encoding="utf8")
new = (root / "slides" / "new-sections.html").read_text(encoding="utf8")

open_tag, close_tag = '<div class="slides">', "\n    </div>\n  </div>\n\n  <script"
head, rest = index.split(open_tag, 1)
body, tail = rest.split(close_tag, 1)
old = {m.group(1): m.group(0) for m in re.finditer(r'<section class="(s-[\w-]+)[^"]*".*?</section>', body, re.S)}
blocks = {m.group(1): m.group(2).strip() for m in re.finditer(r"<!--@([\w-]+)-->\s*(.*?</section>)", new, re.S)}

ORDER = ["cover", "s-hook", "div1", "s-problem", "s-trad", "signals",
         "div2", "s-intro", "s-how", "s-diff",
         "div3", "net", "pipe", "models", "fusion", "edge", "layers",
         "div4", "sick", "honest", "flow", "phones",
         "div5", "s-live", "s-fail", "s-video",
         "div6", "s-cost", "bmc",
         "div7", "s-lim", "s-impact", "road", "s-close"]
# Once assembled, new slides are also found by class on a re-run.
alias = {"cover": "s-cover", "signals": "s-signals", "net": "s-net", "pipe": "s-pipe", "models": "s-chart",
         "fusion": "s-fusion", "edge": "s-chart", "layers": "s-layers", "sick": "s-sick", "honest": "s-honest",
         "flow": "s-flow", "phones": "s-phones", "bmc": "s-bmc", "road": "s-road"}

out = []
for key in ORDER:
    s = blocks.get(key) or old.get(key)
    if s is None:
        raise SystemExit(f"missing slide: {key}")
    out.append("      " + s.strip())
slides = "\n\n".join(out)

# Timers: the live-demo countdown and the timing marks in the notes.
slides = re.sub(r'\s*<div class="timer">.*?Demo window</div></div></div>', "", slides, flags=re.S)
slides = re.sub(r"\[\d:\d\d–\d:\d\d\]\s*", "", slides)
slides = slides.replace("45 s max. ", "")
# The canvas now has its own slide.
cost = re.search(r'<section class="s-cost".*?</section>', slides, re.S).group(0)
if '<div class="bmc fragment"' in cost:
    a = cost.index('<div class="bmc fragment"')
    b = cost.index("\n        </div>\n        <aside")
    slides = slides.replace(cost, cost[:a].rstrip() + cost[b:])
slides = slides.replace("09 · Cost &amp; business model", "Part VI · Cost").replace(" (last click: business model canvas, one sentence: kit + subscription per house.)", "")

EYEBROWS = {
    "01 · The problem": "Part I · The problem",
    "02 · Why traditional systems aren't enough": "Part I · Why today's systems fail",
    "03 · Introducing": "Part II · Introducing",
    "04 · How the system works": "Part II · How it works",
    "05 · What makes our solution different": "Part II · What's different",
    "07 · Failure scenarios": "Part V · Failure scenarios",
    "08 · Watch it in action": "Part V · Watch it in action",
    "10 · Limitations": "Part VII · Limitations",
    "11 · Impact &amp; future vision": "Part VII · Impact &amp; vision",
}
SECTIONS = {
    "00 — Hook": "Prologue — Hook", "01 — The problem": "Part I — The problem",
    "02 — Why today's systems fail": "Part I — Today's systems", "03 — Our solution": "Part II — Our solution",
    "04 — How it works": "Part II — How it works", "05 — What makes us different": "Part II — What's different",
    "06 — Live demo": "Part V — Live demo", "07 — Failure scenarios": "Part V — Failure scenarios",
    "08 — Video demo": "Part V — Video demo", "09 — Cost & business model": "Part VI — Cost",
    "10 — Limitations": "Part VII — Limitations", "11 — Impact & vision": "Part VII — Impact",
    "12 — Thank you": "Chick-Eye — Thank you",
}
for a, b in EYEBROWS.items():
    slides = slides.replace(a, b)
for a, b in SECTIONS.items():
    slides = slides.replace(f'data-section="{a}"', f'data-section="{b}"')
slides = re.sub(r'(<div class="eyebrow[^"]*" )data-in>', r"\1data-in data-scramble>", slides)

# HUD: no pitch clock any more.
head = re.sub(r'<div class="rec">.*?</div>\n', '<div class="rec"><i></i><span>Live · 4 cameras</span></div>\n', head, flags=re.S)

(root / "index.html").write_text(head + open_tag + "\n\n" + slides + close_tag + tail, encoding="utf8")
print(len(ORDER), "slides")
