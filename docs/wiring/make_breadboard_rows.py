"""Draws docs/wiring/breadboard_3v3_gnd_rows.svg: 3V3 and GND shared through two breadboard rows.

LilyGO T-Call 3V3 -> one row -> DHT22 + and LCD VCC; LilyGO GND -> another row -> DHT22 -, LCD GND, Pi pin 14.
Run: python docs/wiring/make_breadboard_rows.py, then render with headless Chrome (1500x980).
"""
from pathlib import Path

out = []
add = out.append


def mix(c, f):
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))


def spline(pts):
    d = f"M{pts[0][0]},{pts[0][1]}"
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]},{p2[1]}"
    return d


def female(x, y):   # black housing pushed onto a pin
    add(f'<rect x="{x - 7}" y="{y - 12}" width="14" height="24" rx="2" fill="#0b0b0b" stroke="#444"/>')


def male(x, y):     # male pin pushed into a breadboard hole
    add(f'<rect x="{x - 6}" y="{y - 26}" width="12" height="20" rx="2" fill="#0b0b0b" stroke="#444"/>'
        f'<rect x="{x - 2}" y="{y - 7}" width="4" height="8" fill="#d4d4d8"/>')


def wire(pts, col, a, b, dash=False, w=6):
    d = spline(pts)
    da = ' stroke-dasharray="10 7"' if dash else ""
    add(f'<path d="{d}" fill="none" stroke="{mix(col, .45)}" stroke-width="{w + 3}" stroke-linecap="round"{da}/>')
    add(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round"{da}/>')
    for p, k in ((pts[0], a), (pts[-1], b)):
        if k == "f":
            female(*p)
        elif k == "m":
            male(*p)


def txt(x, y, s, size=15, col="#0f172a", anchor="start", bold=False):
    add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{col}" text-anchor="{anchor}" '
        f'font-weight="{700 if bold else 400}">{s}</text>')


def tag(x, y, lines, col, w):
    h = 22 * len(lines) + 12
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#fff" stroke="{col}" stroke-width="3"/>')
    for i, s in enumerate(lines):
        txt(x + 12, y + 26 + 22 * i, s, 15, "#0f172a", bold=(i == 0))


W, H = 1500, 980
add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
    f'font-family="Segoe UI, Arial, sans-serif">')
add('<defs><pattern id="mat" width="40" height="40" patternUnits="userSpaceOnUse"><rect width="40" height="40" '
    'fill="#e8edf2"/><path d="M40,0 H0 V40" fill="none" stroke="#dbe2ea"/></pattern>'
    '<filter id="sh"><feDropShadow dx="3" dy="5" stdDeviation="4" flood-opacity=".35"/></filter></defs>')
add(f'<rect width="{W}" height="{H}" fill="url(#mat)"/>')
add('<rect width="1500" height="64" fill="#0f172a"/>')
txt(24, 42, "One 3V3 pin and one GND pin shared through two breadboard rows", 25, "#fff", bold=True)

PNK, BLK, GRN, BLU, YEL = "#ec4899", "#262626", "#22c55e", "#3b82f6", "#eab308"

# ------------------------------------------------------------ LilyGO T-Call (both headers)
add('<g filter="url(#sh)"><rect x="90" y="150" width="270" height="700" rx="10" fill="#111"/></g>')
txt(225, 470, "LILYGO", 26, "#e5e7eb", "middle", True)
txt(225, 498, "T-Call", 15, "#9ca3af", "middle")
right = ["3V3", "EN", "VP", "VN", "34", "35", "32", "33", "25", "26", "27", "14", "12", "GND", "13", "SD2", "SD3",
         "CMD", "5V-OUT", "SPK", "SPK"]
left = ["GND", "23", "22", "TX", "RX", "21", "GND", "19", "18", "5", "17", "16", "4", "0", "2", "15", "SD1", "SD0",
        "CLK", "MIC-", "MIC+"]
PY = {}
for i, (r, l) in enumerate(zip(right, left)):
    y = 185 + 31 * i
    for x, s, anchor, lx in ((340, r, "end", 328), (110, l, "start", 122)):
        hot = (x == 340 and s in ("3V3", "25", "26", "27")) or (x == 110 and i == 6)
        add(f'<rect x="{x - 5}" y="{y - 5}" width="10" height="10" fill="{"#fbbf24" if hot else "#a16207"}"/>')
        txt(lx, y + 5, s, 12, "#fde68a" if hot else "#9ca3af", anchor, hot)
    PY[("R", r)] = y
    PY[("L", l, i)] = y
y3v3, y25, y26, y27 = PY[("R", "3V3")], PY[("R", "25")], PY[("R", "26")], PY[("R", "27")]
ygnd = PY[("L", "GND", 6)]

# ------------------------------------------------------------ breadboard
BX, BY = 520, 150
add(f'<g filter="url(#sh)"><rect x="{BX}" y="{BY}" width="400" height="640" rx="10" fill="#f8fafc" stroke="#cbd5e1"/></g>')
add(f'<rect x="{BX + 196}" y="{BY + 40}" width="8" height="580" fill="#e2e8f0"/>')
cols = "abcde"
CX = {c: BX + 50 + 32 * i for i, c in enumerate(cols)}
CX.update({c: BX + 240 + 32 * i for i, c in enumerate("fghij")})
for c, x in CX.items():
    txt(x, BY + 32, c, 14, "#64748b", "middle", True)


def row_y(n):
    return BY + 60 + (n - 1) * 36


ROW_V, ROW_G = 5, 11
add(f'<rect x="{CX["a"] - 16}" y="{row_y(ROW_V) - 15}" width="{4 * 32 + 32}" height="30" rx="8" fill="{PNK}" fill-opacity=".28" stroke="{PNK}" stroke-width="2.5"/>')
add(f'<rect x="{CX["a"] - 16}" y="{row_y(ROW_G) - 15}" width="{4 * 32 + 32}" height="30" rx="8" fill="#64748b" fill-opacity=".28" stroke="#334155" stroke-width="2.5"/>')
for n in range(1, 17):
    y = row_y(n)
    txt(BX + 22, y + 5, str(n), 13, "#64748b", "middle")
    for x in CX.values():
        add(f'<rect x="{x - 5}" y="{y - 5}" width="10" height="10" rx="1.5" fill="#334155"/>')
yv, yg = row_y(ROW_V), row_y(ROW_G)

# ------------------------------------------------------------ DHT22 module, LCD backpack, Pi
add('<g filter="url(#sh)"><rect x="1100" y="120" width="170" height="230" rx="5" fill="#1d4ed8"/></g>')
add('<rect x="1115" y="132" width="140" height="160" rx="6" fill="#f5f5f4"/>')
for r in range(7):
    for c in range(5):
        add(f'<rect x="{1128 + c * 25}" y="{144 + r * 20}" width="16" height="11" rx="2" fill="#a8a29e"/>')
txt(1185, 286, "DHT22", 12, "#57534e", "middle")
DHT = {"+": 1145, "out": 1185, "−": 1225}
add('<rect x="1130" y="318" width="110" height="18" fill="#111"/>')
for s, x in DHT.items():
    add(f'<rect x="{x - 3}" y="324" width="6" height="6" fill="#d4a017"/>')
    txt(x, 312, s, 14, "#fde68a", "middle", True)
ydht = 340

add('<g filter="url(#sh)"><rect x="1080" y="470" width="380" height="140" rx="5" fill="#1f6f3a"/></g>')
add('<rect x="1160" y="490" width="285" height="100" rx="3" fill="#111"/><rect x="1172" y="502" width="261" height="76" fill="#b5d95a"/>')
txt(1180, 532, "T31.2C RH64%", 20, "#1a2e05")
txt(1180, 562, "fan 20  OK", 20, "#1a2e05")
add('<rect x="1084" y="480" width="34" height="120" rx="3" fill="#111"/>')
LCD = {"GND": 498, "VCC": 526, "SDA": 554, "SCL": 582}
for s, y in LCD.items():
    add(f'<rect x="1088" y="{y - 3}" width="8" height="6" fill="#d4a017"/>')
    txt(1122, y + 5, s, 12, "#fde68a", "start", True)

add('<g filter="url(#sh)"><rect x="1080" y="700" width="260" height="110" rx="10" fill="#1b8a3a"/></g>')
add('<rect x="1095" y="712" width="230" height="30" fill="#111"/>')
for k in range(12):
    for y in (720, 734):
        add(f'<rect x="{1103 + 19 * k - 3}" y="{y - 3}" width="6" height="6" fill="#d4a017"/>')
xp14 = 1103 + 19 * 6
add(f'<rect x="{xp14 - 5}" y="715" width="10" height="10" fill="none" stroke="#fff" stroke-width="2"/>')
txt(1210, 770, "Raspberry Pi header", 14, "#e5e7eb", "middle", True)
txt(1210, 792, "pin 14 = GND (7th pin, outer row)", 13, "#d1fae5", "middle")

# ------------------------------------------------------------ wires
# 3V3: board -> row 5 hole a; row 5 holes c, e -> DHT22 +, LCD VCC
wire([(340, y3v3), (420, y3v3 - 10), (480, yv - 60), (CX["a"], yv - 40), (CX["a"], yv)], PNK, "f", "m")
wire([(CX["c"], yv), (CX["c"], yv - 60), (900, 120), (1080, 380), (1145, ydht)], PNK, "m", "f")
wire([(CX["e"], yv), (CX["e"], yv - 50), (980, 330), (1040, 520), (1088, 526)], PNK, "m", "f")
# GND: board (left GND next to 19) -> row 11 hole a; holes b, c, d -> DHT -, LCD GND, Pi pin 14
wire([(110, ygnd), (70, ygnd + 20), (60, 880), (300, 905), (470, 860), (CX["a"], yg + 60), (CX["a"], yg)], BLK, "f", "m")
wire([(CX["b"], yg), (CX["b"], yg - 46), (760, yg - 110), (1000, 400), (1225, 380), (1225, ydht)], BLK, "m", "f")
wire([(CX["c"], yg), (CX["c"], yg - 36), (900, yg - 70), (1040, 498), (1088, 498)], BLK, "m", "f")
wire([(CX["d"], yg), (CX["d"], yg + 70), (900, 700), (xp14, 680), (xp14, 720)], BLK, "m", "f")
# signals go straight to the board (not through the rows)
wire([(1185, ydht), (1185, 400), (960, 845), (420, 880), (380, y27 + 40), (340, y27)], GRN, "f", "f", dash=True, w=4)
wire([(1088, 554), (1000, 620), (950, 830), (440, 860), (395, y25 + 30), (340, y25)], BLU, "f", "f", dash=True, w=4)
wire([(1088, 582), (1020, 650), (980, 845), (450, 870), (405, y26 + 30), (340, y26)], YEL, "f", "f", dash=True, w=4)

# ------------------------------------------------------------ explanations
tag(500, 800, ["Row 11 = GND: a ← board GND (next to 19),", "b → DHT22 −,  c → LCD GND,  d → Pi pin 14.",
                    "Inside, the 5 holes a–e of one row are joined", "by a metal clip: same row = connected."], "#334155", 440)
tag(25, 70 + 10, ["① 3V3 pin  →  row 5, hole a   (female on the pin, male in the hole)"], PNK, 620)
tag(700, 70 + 10, ["② row 5, holes c and e  →  DHT22 +  and  LCD VCC"], PNK, 520)
add(f'<path d="M{CX["e"] + 22},{yv} H905" stroke="{PNK}" stroke-width="2"/>')
txt(910, yv + 5, "row 5 = 3V3", 15, PNK, bold=True)
add(f'<path d="M{CX["e"] + 22},{yg} H905" stroke="#334155" stroke-width="2"/>')
txt(910, yg - 4, "row 11 = GND", 15, "#334155", bold=True)
tag(1080, 832, ["Dashed = straight to the board, not a row:", "DHT out → 27 · LCD SDA → 25 · SCL → 26"], "#64748b", 400)
tag(1080, 904, ["Never put 3V3 and GND in the same row;", "count the row numbers before plugging."], "#dc2626", 400)
add('</svg>')
Path(__file__).with_name("breadboard_3v3_gnd_rows.svg").write_text("\n".join(out), encoding="utf-8")
print("wrote breadboard_3v3_gnd_rows.svg")
