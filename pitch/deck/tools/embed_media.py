"""Inline every media/... file referenced by a built deck as a data: URI, so the HTML works on its own.
Run from pitch/deck:  python tools/embed_media.py dist29/deck29.html ../share/Chick-Eye_deck29.html
"""
import base64, mimetypes, re, sys
from pathlib import Path

DECK = Path(__file__).resolve().parents[1]
src, dst = Path(sys.argv[1]), Path(sys.argv[2])
html = src.read_text(encoding="utf-8")
seen = {}

def uri(m):
    rel = m.group(2)
    if rel not in seen:
        f = DECK / "public" / rel
        mime = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        seen[rel] = f"data:{mime};base64," + base64.b64encode(f.read_bytes()).decode()
    return m.group(1) + seen[rel]

html = re.sub(r'((?:src|href)=")(media/[^"]+)', uri, html)
html = re.sub(r"(url\(['\"]?)(media/[^'\")]+)", uri, html)
# Icon-font SVG fallbacks are never used (woff2 and ttf are inlined) and would be a broken external file.
html = re.sub(r',url\(\./[^)]+\.svg#[^)]*\)format\("svg"\)', "", html)
left = re.findall(r'["\'(]media/[^"\')]+', html)
dst.parent.mkdir(parents=True, exist_ok=True)
dst.write_text(html, encoding="utf-8")
print(f"{len(seen)} media files inlined, {len(left)} references left, {dst.stat().st_size/1e6:.1f} MB -> {dst}")
