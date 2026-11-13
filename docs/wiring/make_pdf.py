"""Builds docs/wiring/guide.pdf from guide.md with headless Chrome (A4, vector diagrams).

    pip install markdown
    python docs/wiring/make_pdf.py
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

import markdown

HERE = Path(__file__).parent
CHROME = next(p for p in (Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
                          Path("/usr/bin/google-chrome"), Path("/usr/bin/chromium")) if p.exists())

CSS = """
@page { size: A4; margin: 15mm 14mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10.5pt; line-height: 1.42; color: #16202a; }
h1 { font-size: 22pt; margin: 0 0 8pt; color: #0f5c55; }
h2 { font-size: 15pt; margin: 18pt 0 6pt; color: #0f5c55; border-bottom: 1.5pt solid #0f766e; padding-bottom: 2pt; break-after: avoid; }
h3 { font-size: 12pt; margin: 13pt 0 4pt; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
img { display: block; width: 100%; margin: 6pt 0; break-inside: avoid; }
table { width: 100%; border-collapse: collapse; font-size: 9pt; margin: 6pt 0; }
th, td { border: 0.6pt solid #9aa7b0; padding: 2.5pt 4pt; text-align: left; vertical-align: top; }
th { background: #dcefe9; }
tr { break-inside: avoid; }
thead { display: table-header-group; }
pre { background: #f1f4f6; border: 0.6pt solid #c5ced5; padding: 5pt 7pt; font-size: 8.8pt; white-space: pre-wrap; break-inside: avoid; }
code { font-family: Consolas, monospace; font-size: 92%; }
blockquote { background: #fde4e1; border: 1.6pt solid #c62222; border-left-width: 6pt; margin: 8pt 0; padding: 5pt 10pt; break-inside: avoid; }
blockquote p:first-child { margin-top: 0; }
blockquote ul { margin-bottom: 2pt; padding-left: 15pt; }
a { color: inherit; text-decoration: none; }
"""


def main() -> None:
    text = (HERE / "guide.md").read_text(encoding="utf-8")
    text = re.sub(r"\((\d\d_[a-z_]+)\.png\)", r"(\1.svg)", text)     # vector drawings print sharper
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    page = f'<!doctype html><html lang="fr"><meta charset="utf-8"><title>Guide de câblage</title><style>{CSS}</style><body>{body}</body></html>'
    html = HERE / "_guide_print.html"
    html.write_text(page, encoding="utf-8")
    try:
        with tempfile.TemporaryDirectory() as profile:
            subprocess.run([str(CHROME), "--headless=new", "--disable-gpu", f"--user-data-dir={profile}",
                            "--no-pdf-header-footer", f"--print-to-pdf={HERE / 'guide.pdf'}", html.resolve().as_uri()],
                           check=True, capture_output=True, timeout=120)
    finally:
        html.unlink(missing_ok=True)
    print("written", HERE / "guide.pdf")


if __name__ == "__main__":
    main()
