"""Draws docs/wiring/final_wiring_real.svg: a top-view, real-looking picture of the jury exhibit's wiring.

Same circuit as final_circuit.svg (the schematic); this one shows the parts as they look on the table.
Run: python docs/wiring/make_real_wiring.py, then render the PNG with headless Chrome (see the end).
"""
import math
from pathlib import Path

W, H = 1800, 1200
out = []
add = out.append


def mix(c, f):
    """Darken a #rrggbb colour by factor f (0..1)."""
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))


def spline(pts):
    """Catmull-Rom through the points, as an SVG path."""
    d = f"M{pts[0][0]},{pts[0][1]}"
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]},{p2[1]}"
    return d, c2


def end_cap(p, frm, kind):
    ang = math.degrees(math.atan2(p[1] - frm[1], p[0] - frm[0]))
    x, y = p
    if kind == "dupont":   # female jumper housing on a header pin
        add(f'<g transform="translate({x},{y}) rotate({ang:.1f})"><rect x="-17" y="-5.5" width="19" height="11" rx="1.5" '
            f'fill="#0b0b0b" stroke="#3a3a3a" stroke-width="1"/><rect x="-3" y="-2" width="4" height="4" fill="#555"/></g>')
    elif kind == "ferrule":  # bare/ferrule end in a screw terminal or a lever connector
        add(f'<g transform="translate({x},{y}) rotate({ang:.1f})"><rect x="-9" y="-3" width="10" height="6" rx="1" '
            f'fill="#d4d4d8" stroke="#71717a" stroke-width="0.8"/></g>')


def wire(pts, col, a="ferrule", b="ferrule", w=5.5):
    d, c2 = spline(pts)
    add(f'<path d="{d}" fill="none" stroke="{mix(col, 0.45)}" stroke-width="{w + 3}" stroke-linecap="round"/>')
    add(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round"/>')
    add(f'<path d="{d}" fill="none" stroke="#fff" stroke-opacity="0.28" stroke-width="1.4" stroke-linecap="round" '
        f'transform="translate(-0.8,-1.2)"/>')
    end_cap(pts[0], pts[1], a)
    end_cap(pts[-1], c2, b)


def tag(x, y, lines, anchor="middle", size=14, col="#0f172a", bg="#ffffff", bold_first=True):
    if isinstance(lines, str):
        lines = [lines]
    lh = size + 4
    wpx = max(len(s) for s in lines) * size * 0.54 + 16
    hpx = lh * len(lines) + 8
    x0 = {"middle": x - wpx / 2, "start": x, "end": x - wpx}[anchor]
    add(f'<rect x="{x0:.0f}" y="{y - size - 2:.0f}" width="{wpx:.0f}" height="{hpx}" rx="6" fill="{bg}" fill-opacity="0.94" '
        f'stroke="#0f172a" stroke-opacity="0.25"/>')
    for i, s in enumerate(lines):
        fw = "700" if (i == 0 and bold_first) else "400"
        add(f'<text x="{x0 + wpx / 2:.0f}" y="{y + i * lh:.0f}" font-size="{size}" font-weight="{fw}" fill="{col}" '
            f'text-anchor="middle">{s}</text>')


def pinlabel(x, y, s, anchor="start", col="#f8fafc"):
    add(f'<text x="{x}" y="{y + 3.5}" font-size="10.5" font-family="Consolas,monospace" fill="{col}" '
        f'text-anchor="{anchor}">{s}</text>')


# ---------------------------------------------------------------- defs, table, title
add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
    f'font-family="Segoe UI, Arial, sans-serif">')
add('''<defs>
 <pattern id="mat" width="40" height="40" patternUnits="userSpaceOnUse">
  <rect width="40" height="40" fill="#24463d"/><path d="M40,0 H0 V40" fill="none" stroke="#2f5a4e" stroke-width="1"/></pattern>
 <linearGradient id="cell" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5aa9f0"/><stop offset=".45" stop-color="#1e6fd0"/><stop offset="1" stop-color="#0b3a7a"/></linearGradient>
 <linearGradient id="metal" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f1f5f9"/><stop offset=".5" stop-color="#b8c0cc"/><stop offset="1" stop-color="#e2e8f0"/></linearGradient>
 <linearGradient id="relay" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3b82f6"/><stop offset="1" stop-color="#1e40af"/></linearGradient>
 <linearGradient id="lcd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c5e86c"/><stop offset="1" stop-color="#8fbf3a"/></linearGradient>
 <radialGradient id="lens"><stop offset="0" stop-color="#4b5563"/><stop offset=".6" stop-color="#111"/><stop offset="1" stop-color="#000"/></radialGradient>
 <filter id="sh" x="-10%" y="-10%" width="130%" height="130%"><feDropShadow dx="4" dy="6" stdDeviation="5" flood-opacity=".45"/></filter>
</defs>''')
add(f'<rect width="{W}" height="{H}" fill="url(#mat)"/>')
add('<rect width="1800" height="70" fill="#0f172a"/>')
add('<text x="30" y="44" font-size="26" font-weight="800" fill="#fff">Chick-Eye: how the jury exhibit is wired (top view)</text>')
add('<text x="1770" y="44" font-size="14" fill="#cbd5e1" text-anchor="end">illustration matching final_circuit.png · '
    'wire colours = the schematic</text>')

# ---------------------------------------------------------------- 3S pack (no BMS)
add('<g filter="url(#sh)"><rect x="60" y="120" width="262" height="200" rx="10" fill="#1a1a1a"/></g>')
for i, cy in enumerate((160, 220, 280)):
    add(f'<rect x="78" y="{cy - 23}" width="226" height="46" rx="22" fill="url(#cell)"/>')
    nub = 304 if i % 2 == 0 else 72
    add(f'<rect x="{nub}" y="{cy - 9}" width="8" height="18" rx="2" fill="url(#metal)"/>')
    add(f'<text x="190" y="{cy + 5}" font-size="13" fill="#e0f2fe" text-anchor="middle" font-weight="600">'
        f'18650  3.7 V</text>')
# no BMS: the holder's own + and − leads
for y, s, c in ((150, "+", "#dc2626"), (290, "−", "#111")):
    add(f'<rect x="314" y="{y - 8}" width="14" height="16" rx="2" fill="url(#metal)" stroke="#555"/>')
    add(f'<text x="300" y="{y + 6}" font-size="18" font-weight="800" fill="{"#fca5a5" if s == "+" else "#e5e7eb"}" text-anchor="end">{s}</text>')

# ---------------------------------------------------------------- fuse + lever connectors
add('<g filter="url(#sh)"><rect x="440" y="134" width="92" height="34" rx="12" fill="#111"/></g>')
add('<rect x="470" y="138" width="32" height="26" rx="3" fill="#ef4444" stroke="#7f1d1d"/>')
add('<text x="486" y="157" font-size="14" font-weight="800" fill="#fff" text-anchor="middle">3</text>')


def wago(x, y, n, up):
    add(f'<g filter="url(#sh)"><rect x="{x}" y="{y}" width="{21 * n + 6}" height="44" rx="5" fill="#cbd5e1" '
        f'stroke="#94a3b8"/></g>')
    for k in range(n):
        lx = x + 4 + 21 * k
        ly = y + 4 if not up else y + 22
        add(f'<rect x="{lx}" y="{ly}" width="19" height="18" rx="3" fill="#f97316" stroke="#c2410c"/>')
        hy = y + 38 if not up else y + 6
        add(f'<circle cx="{lx + 9.5}" cy="{hy}" r="4.5" fill="#475569"/>')


wago(555, 92, 3, False)    # +12 V: entries at the bottom (y 130)
wago(555, 330, 3, True)    # GND: entries at the top (y 336)

# ---------------------------------------------------------------- buck LM2596
add('<g filter="url(#sh)"><rect x="700" y="112" width="200" height="124" rx="5" fill="#1d4ed8"/></g>')
add('<circle cx="792" cy="174" r="34" fill="#2d2d2d"/><circle cx="792" cy="174" r="24" fill="#b87333"/>'
    '<circle cx="792" cy="174" r="11" fill="#2d2d2d"/><text x="792" y="214" font-size="9" fill="#e5e7eb" '
    'text-anchor="middle">330</text>')
add('<circle cx="740" cy="146" r="17" fill="#111"/><path d="M730,146 H750 M740,136 V156" stroke="#9ca3af" stroke-width="2"/>')
add('<circle cx="852" cy="200" r="15" fill="#111"/><path d="M843,200 H861 M852,191 V209" stroke="#9ca3af" stroke-width="2"/>')
add('<rect x="836" y="128" width="26" height="26" rx="3" fill="#2563eb" stroke="#bfdbfe"/>'
    '<circle cx="849" cy="141" r="7" fill="#d4a017"/><path d="M845,141 H853" stroke="#7c5a00" stroke-width="2"/>')
add('<rect x="728" y="196" width="30" height="20" fill="#111"/><text x="743" y="230" font-size="9" fill="#e5e7eb" '
    'text-anchor="middle">LM2596</text>')
for (x, y, s, an) in ((712, 128, "IN+", "start"), (712, 222, "IN−", "start"), (888, 128, "OUT+", "end"), (888, 222, "OUT−", "end")):
    add(f'<circle cx="{x}" cy="{y}" r="6.5" fill="url(#metal)" stroke="#444"/>')
    pinlabel(x + (10 if an == "start" else -10), y + (14 if y > 200 else -10), s, an)

# ---------------------------------------------------------------- relay module
add('<g filter="url(#sh)"><rect x="1040" y="105" width="210" height="150" rx="5" fill="#1e3a8a"/></g>')
add('<rect x="1088" y="118" width="104" height="104" rx="4" fill="url(#relay)" stroke="#1e3a8a"/>')
for i, s in enumerate(("SONGLE", "SRD-05VDC-SL-C", "10A 250VAC")):
    add(f'<text x="1140" y="{150 + 18 * i}" font-size="{11 if i else 13}" fill="#fff" text-anchor="middle" '
        f'font-weight="{700 if i == 0 else 400}">{s}</text>')
add('<rect x="1204" y="116" width="42" height="116" rx="3" fill="#2563eb" stroke="#1e3a8a"/>')
for y in (135, 175, 215):
    add(f'<circle cx="1225" cy="{y}" r="9" fill="url(#metal)" stroke="#555"/><path d="M1219,{y} H1231" stroke="#555" stroke-width="2"/>')
for y, s in ((135, "NO"), (175, "COM"), (215, "NC")):
    pinlabel(1200, y, s, "end")
add('<rect x="1044" y="140" width="14" height="80" fill="#111"/>')
for y, s in ((150, "VCC"), (180, "GND"), (210, "IN")):
    add(f'<rect x="1048" y="{y - 3}" width="6" height="6" fill="#d4a017"/>')
    pinlabel(1062, y, s)
add('<circle cx="1070" cy="240" r="4" fill="#f87171"/>')
add('<text x="1196" y="249" font-size="10" fill="#cbd5e1" text-anchor="end">NC: empty</text>')

# ---------------------------------------------------------------- fan 80 mm
fx, fy = 1530, 200
add(f'<g filter="url(#sh)"><rect x="{fx - 100}" y="{fy - 100}" width="200" height="200" rx="16" fill="#161616"/></g>')
add(f'<circle cx="{fx}" cy="{fy}" r="92" fill="#070707"/>')
for k in range(7):
    add(f'<path transform="translate({fx},{fy}) rotate({k * 360 / 7:.1f})" d="M0,-30 C34,-40 62,-66 44,-88 '
        f'C22,-82 6,-58 0,-30 Z" fill="#2b2b2b" stroke="#3f3f3f"/>')
add(f'<circle cx="{fx}" cy="{fy}" r="32" fill="#1f1f1f"/><circle cx="{fx}" cy="{fy}" r="24" fill="#cbd5e1"/>')
add(f'<text x="{fx}" y="{fy - 2}" font-size="9" text-anchor="middle" fill="#111" font-weight="700">DC 12V</text>'
    f'<text x="{fx}" y="{fy + 10}" font-size="8" text-anchor="middle" fill="#111">0.15 A</text>')
for dx in (-82, 82):
    for dy in (-82, 82):
        add(f'<circle cx="{fx + dx}" cy="{fy + dy}" r="7" fill="#24463d" stroke="#333"/>')
# the fan's own two leads, from the hub along the strut to the corner, then down
add('<path d="M1512,226 L1446,288 C1440,300 1462,330 1466,392" fill="none" stroke="#dc2626" stroke-width="3.2"/>')
add('<path d="M1518,232 L1454,294 C1452,306 1500,330 1506,392" fill="none" stroke="#111" stroke-width="3.2"/>')
# 1N4007 soldered across the leads, stripe on +
add('<path d="M1464,368 H1508" stroke="#c0c4cc" stroke-width="2"/>')
add('<rect x="1474" y="362" width="24" height="12" rx="3" fill="#1a1a1a"/><rect x="1475" y="362" width="5" height="12" fill="#d4d4d8"/>')
# heat-shrink joints to the extension wires
for x in (1466, 1506):
    add(f'<rect x="{x - 6}" y="392" width="12" height="20" rx="3" fill="#0b0b0b" stroke="#3a3a3a"/>')

# ---------------------------------------------------------------- ESP32 (LilyGO)
add('<g filter="url(#sh)"><rect x="650" y="480" width="250" height="310" rx="8" fill="#121212"/></g>')
add('<rect x="702" y="490" width="146" height="34" fill="#16243d"/>'
    '<path d="M712,516 v-18 h12 v18 h12 v-18 h12 v18 h12 v-18 h12 v18 h12 v-18 h12 v18" fill="none" stroke="#d4a017" stroke-width="2"/>')
add('<rect x="702" y="524" width="146" height="100" rx="3" fill="url(#metal)" stroke="#64748b"/>')
add('<text x="775" y="566" font-size="12" font-weight="700" fill="#334155" text-anchor="middle">ESP32-WROVER-E</text>'
    '<text x="775" y="584" font-size="10" fill="#475569" text-anchor="middle">Wi-Fi · BT</text>')
add('<text x="775" y="665" font-size="15" font-weight="800" fill="#e5e7eb" text-anchor="middle">LILYGO</text>')
add('<rect x="740" y="700" width="14" height="10" fill="#555"/><rect x="796" y="700" width="14" height="10" fill="#555"/>'
    '<text x="747" y="724" font-size="8" fill="#9ca3af" text-anchor="middle">EN</text><text x="803" y="724" font-size="8" '
    'fill="#9ca3af" text-anchor="middle">BOOT</text>')
add('<rect x="757" y="778" width="36" height="16" rx="4" fill="url(#metal)" stroke="#555"/>')
for y in range(520, 781, 20):
    for x in (666, 884):
        add(f'<rect x="{x - 4}" y="{y - 4}" width="8" height="8" fill="#d4a017" stroke="#6b5200" stroke-width=".8"/>')
L = {"5V": 600, "GND": 620, "3V3": 640, "IO27": 680, "IO25": 700, "IO26": 720}
R = {"IO32": 600, "IO13 RX": 640, "IO33 TX": 660, "GND ": 700, "GND  ": 720}
for s, y in L.items():
    pinlabel(676, y, s.strip(), "start", "#fde68a")
for s, y in R.items():
    pinlabel(874, y, s.strip(), "end", "#fde68a")
# Wi-Fi to the gateway phone
for r in (14, 24, 34):
    add(f'<path d="M{775 - r * .7:.0f},{482 - r * .7:.0f} A{r},{r} 0 0 1 {775 + r * .7:.0f},{482 - r * .7:.0f}" '
        f'fill="none" stroke="#e2e8f0" stroke-width="2.5" stroke-linecap="round"/>')

# ---------------------------------------------------------------- DHT22 3-pin module (pull-up on board)
add('<g filter="url(#sh)"><rect x="108" y="430" width="144" height="208" rx="5" fill="#1d4ed8"/></g>')
add('<rect x="120" y="440" width="120" height="150" rx="6" fill="#f5f5f4"/>')
for r in range(7):
    for c in range(5):
        add(f'<rect x="{134 + c * 20}" y="{452 + r * 17}" width="13" height="10" rx="2" fill="#a8a29e"/>')
add('<text x="180" y="582" font-size="10" fill="#57534e" text-anchor="middle">DHT22</text>')
add('<rect x="140" y="612" width="80" height="16" fill="#111"/>')
for x, t in ((150, "+"), (180, "out"), (210, "−")):
    add(f'<rect x="{x - 3}" y="{617}" width="6" height="6" fill="#d4a017"/>')
    add(f'<text x="{x}" y="607" font-size="11" fill="#fde68a" text-anchor="middle" font-family="Consolas,monospace">{t}</text>')

# ---------------------------------------------------------------- LCD 20x2 + I2C backpack
add('<g filter="url(#sh)"><rect x="80" y="860" width="420" height="132" rx="5" fill="#1f6f3a"/></g>')
add('<rect x="100" y="878" width="380" height="96" rx="3" fill="#111"/><rect x="112" y="890" width="356" height="72" fill="url(#lcd)"/>')
add('<text x="122" y="919" font-size="21" font-family="Consolas,monospace" fill="#1a2e05">T31.2C RH64% fan 20</text>'
    '<text x="122" y="950" font-size="21" font-family="Consolas,monospace" fill="#1a2e05">OK  SMS on  12.4V</text>')
add('<rect x="500" y="872" width="30" height="86" rx="3" fill="#111"/>')
LCDP = {"GND": 885, "VCC": 905, "SDA": 925, "SCL": 945}
for s, y in LCDP.items():
    add(f'<rect x="518" y="{y - 3}" width="10" height="6" fill="#d4a017"/>')
    pinlabel(513, y, s, "end", "#fde68a")

# ---------------------------------------------------------------- Raspberry Pi 4B
add('<g filter="url(#sh)"><rect x="1150" y="510" width="410" height="280" rx="14" fill="#1b8a3a"/></g>')
for (x, y) in ((1166, 526), (1166, 774), (1366, 526), (1366, 774)):
    add(f'<circle cx="{x}" cy="{y}" r="7" fill="#c9a227" stroke="#7c6410"/>')
add('<rect x="1176" y="518" width="364" height="38" fill="#111"/>')
for k in range(20):
    for y in (527, 545):
        add(f'<rect x="{1185 + 18 * k - 3.5}" y="{y - 3.5}" width="7" height="7" fill="#d4a017"/>')
add('<text x="1185" y="570" font-size="9" fill="#e5e7eb" text-anchor="middle">1</text>')
add('<rect x="1265" y="610" width="78" height="78" rx="4" fill="url(#metal)" stroke="#64748b"/>'
    '<text x="1304" y="653" font-size="11" fill="#334155" text-anchor="middle" font-weight="700">BCM2711</text>')
add('<rect x="1370" y="620" width="70" height="55" rx="3" fill="#111"/><text x="1405" y="652" font-size="10" fill="#9ca3af" '
    'text-anchor="middle">8 GB</text>')
add('<rect x="1478" y="528" width="104" height="70" rx="3" fill="url(#metal)" stroke="#555"/><rect x="1500" y="545" width="60" height="36" fill="#222"/>')
add('<rect x="1486" y="606" width="96" height="66" rx="3" fill="url(#metal)" stroke="#555"/><rect x="1500" y="616" width="70" height="16" fill="#111"/><rect x="1500" y="646" width="70" height="16" fill="#111"/>')
add('<rect x="1486" y="680" width="96" height="66" rx="3" fill="url(#metal)" stroke="#555"/><rect x="1500" y="690" width="70" height="16" fill="#1d4ed8"/><rect x="1500" y="720" width="70" height="16" fill="#1d4ed8"/>')
add('<path d="M1490,612 L1578,742 M1578,612 L1490,742" stroke="#ef4444" stroke-width="6" stroke-linecap="round" opacity=".9"/>')
for x, w in ((1190, 30), (1248, 22), (1292, 22), (1372, 18)):
    add(f'<rect x="{x - w / 2}" y="778" width="{w}" height="18" rx="3" fill="url(#metal)" stroke="#555"/>')
add('<rect x="1408" y="736" width="46" height="12" fill="#f5f5f4" stroke="#999"/>')
add('<text x="1225" y="590" font-size="12" fill="#e5e7eb" font-weight="700">Raspberry Pi 4 Model B</text>')

# camera on its ribbon
add('<path d="M1431,748 C1440,830 1560,820 1645,858" fill="none" stroke="#c99a5b" stroke-width="22"/>')
add('<g filter="url(#sh)"><rect x="1600" y="858" width="90" height="90" rx="5" fill="#15803d"/></g>'
    '<circle cx="1645" cy="903" r="22" fill="#111"/><circle cx="1645" cy="903" r="14" fill="url(#lens)"/>')
# power bank to the Pi's USB-C
add('<path d="M1190,796 C1190,840 1210,860 1210,892" fill="none" stroke="#2b2b2b" stroke-width="8"/>')
add('<g filter="url(#sh)"><rect x="1120" y="892" width="190" height="96" rx="14" fill="#374151"/></g>'
    '<text x="1215" y="946" font-size="14" fill="#e5e7eb" text-anchor="middle" font-weight="700">POWER BANK 5 V 3 A</text>')
# gateway phone
add('<g filter="url(#sh)"><rect x="960" y="880" width="88" height="170" rx="14" fill="#0f0f0f"/></g>'
    '<rect x="968" y="896" width="72" height="136" rx="4" fill="#1e293b"/>')
for r in (10, 18, 26):
    add(f'<path d="M{1004 - r * .7:.0f},{950 - r * .7:.0f} A{r},{r} 0 0 1 {1004 + r * .7:.0f},{950 - r * .7:.0f}" '
        f'fill="none" stroke="#38bdf8" stroke-width="2.5" stroke-linecap="round"/>')
add('<text x="1004" y="985" font-size="11" fill="#e2e8f0" text-anchor="middle">SMS</text>'
    '<text x="1004" y="1000" font-size="11" fill="#e2e8f0" text-anchor="middle">Gateway</text>')

# ---------------------------------------------------------------- wires
RED, BLK, ORG, PNK = "#e02424", "#262626", "#f97316", "#ec4899"
GRN, BLU, YEL, PUR, CYA, TEA = "#22c55e", "#3b82f6", "#eab308", "#a855f7", "#06b6d4", "#14b8a6"
# 12 V: P+ -> fuse -> Wago +12 V -> buck IN+ and relay COM
wire([(328, 150), (390, 151), (440, 151)], RED, None, None, 6.5)
wire([(532, 151), (552, 152), (569, 136)], RED, None, "ferrule", 6.5)
wire([(590, 136), (598, 168), (650, 160), (712, 128)], RED, "ferrule", "ferrule", 6.5)
wire([(611, 136), (632, 205), (720, 262), (1000, 272), (1272, 252), (1280, 192), (1225, 175)], RED, "ferrule", "ferrule", 6.5)
# fan + from relay NO
wire([(1225, 135), (1282, 128), (1318, 240), (1350, 385), (1466, 422), (1466, 412)], RED, "ferrule", None, 6.5)
# grounds into the Wago GND: P-, buck IN-, fan -
wire([(328, 290), (470, 300), (545, 312), (569, 336)], BLK, None, "ferrule", 6.5)
wire([(712, 222), (690, 270), (612, 290), (590, 336)], BLK, "ferrule", "ferrule", 6.5)
wire([(1506, 412), (1506, 430), (1300, 428), (900, 425), (680, 410), (626, 382), (611, 342)], BLK, None, "ferrule", 6.5)
# buck 5 V -> ESP32 5V and relay VCC; buck OUT- -> ESP32 GND and relay GND
wire([(888, 128), (930, 150), (935, 300), (760, 345), (640, 450), (612, 570), (630, 600), (666, 600)], ORG, "ferrule", "dupont")
wire([(888, 128), (960, 112), (1010, 150), (1051, 150)], ORG, "ferrule", "dupont")
wire([(888, 222), (942, 262), (860, 355), (660, 460), (600, 590), (620, 618), (666, 620)], BLK, "ferrule", "dupont")
wire([(888, 222), (975, 205), (1051, 180)], BLK, "ferrule", "dupont")
# relay IN from GPIO32
wire([(884, 600), (935, 585), (985, 420), (995, 250), (1018, 212), (1051, 210)], PUR, "dupont", "dupont")
# Pi <-> ESP32 jumpers
wire([(1239, 527), (1236, 488), (1110, 470), (965, 520), (930, 630), (884, 640)], CYA, "dupont", "dupont")
wire([(1257, 527), (1255, 478), (1118, 458), (978, 508), (944, 652), (884, 660)], TEA, "dupont", "dupont")
wire([(1293, 527), (1290, 468), (1126, 446), (992, 496), (958, 690), (884, 700)], BLK, "dupont", "dupont")
# DHT22 and LCD: 3V3 and GND joined in Y-splices, then one jumper each into the ESP32
wire([(150, 620), (150, 690), (400, 682), (560, 655), (598, 648)], PNK, "dupont", None)
wire([(522, 905), (562, 898), (578, 760), (590, 690), (598, 650)], PNK, "dupont", None)
wire([(608, 646), (636, 641), (666, 640)], PNK, None, "dupont")
wire([(180, 620), (182, 705), (420, 722), (600, 688), (666, 680)], GRN, "dupont", "dupont")
wire([(210, 620), (250, 760), (450, 790), (594, 800)], BLK, "dupont", None)
wire([(522, 885), (570, 868), (596, 806)], BLK, "dupont", None)
wire([(608, 802), (720, 818), (880, 814), (930, 780), (922, 726), (884, 720)], BLK, None, "dupont")
wire([(522, 925), (592, 925), (618, 765), (630, 708), (666, 700)], BLU, "dupont", "dupont")
wire([(522, 945), (612, 945), (642, 772), (646, 726), (666, 720)], YEL, "dupont", "dupont")
for (x, y) in ((603, 647), (601, 802)):   # heat-shrink over the splices
    add(f'<rect x="{x - 9}" y="{y - 9}" width="18" height="18" rx="4" fill="#0b0b0b" fill-opacity=".85" stroke="#4b5563"/>')

# ---------------------------------------------------------------- labels
tag(190, 352, ["3 × 18650 in series, no BMS", "12.6 V full · pack − is the ground"])
tag(486, 205, "FUSE 3 A")
tag(590, 88, "+12 V (after the fuse)", size=12)
tag(590, 402, "GND (common)", size=12)
tag(800, 100, ["Buck LM2596: 12 V → 5.0 V", "set to 5.0 V before wiring"], size=13)
tag(1145, 98, ["Relay module", "5 V coil · IN active HIGH"], size=13)
tag(1530, 86, "12 V fan, 2 wires")
tag(1640, 352, ["1N4007 across the fan", "stripe (cathode) on fan +"], size=13)
tag(1640, 452, ["fan + ← relay NO", "fan − → GND → pack −"], size=13)
tag(775, 448, ["LilyGO ESP32", "5 V from the buck · USB only to flash"], size=13)
tag(180, 404, ["DHT22 3-pin module (one only)", "+ → 3V3 · out → GPIO27 · − → GND", "pull-up already on the module"], size=13)
tag(560, 1030, ["LCD 20×2 + I²C backpack", "on 3V3 (not 5 V)"], size=13)
tag(470, 640, "3V3 Y-splice", size=12)
tag(470, 830, "GND Y-splice", size=12)
tag(1352, 846, ["3 jumpers to the ESP32 (no USB):", "pin 8 TXD → GPIO13 · pin 10 RXD ← GPIO33", "pin 14 GND → GND"], size=12)
tag(1534, 772, "USB ports not used", size=12, bg="#fee2e2")
tag(1645, 975, "Pi Camera (CSI)", size=13)
tag(1215, 1012, "Pi's own power", size=12)
tag(1004, 1078, ["Gateway phone", "ESP32 posts the SMS over its Wi-Fi"], size=12)

# answer box
add('<rect x="1330" y="1030" width="445" height="150" rx="10" fill="#0f172a" fill-opacity=".92" stroke="#f8fafc" stroke-opacity=".4"/>')
for i, s in enumerate((
        "Fan −  →  GND lever connector  →  pack −. Yes.",
        "Fan +  →  relay NO;  relay COM  →  +12 V after the fuse.",
        "The relay cuts the + side; the fan − stays on ground.",
        "Same GND: pack −, buck IN−/OUT−, relay GND, ESP32, Pi pin 14.",
        "No BMS: charge each cell alone; stop under 10.5 V.")):
    add(f'<text x="1348" y="{1060 + 26 * i}" font-size="{15 if i < 2 else 13.5}" fill="{"#fde68a" if i < 2 else "#e2e8f0"}" '
        f'font-weight="{700 if i < 2 else 400}">{s}</text>')

# colour key
add('<rect x="30" y="1060" width="420" height="120" rx="10" fill="#0f172a" fill-opacity=".92"/>')
keys = [(RED, "+12 V"), (BLK, "GND"), (ORG, "5 V"), (PNK, "3V3"), (GRN, "DHT data"), (BLU, "SDA"),
        (YEL, "SCL"), (PUR, "relay IN"), (CYA, "Pi TX → ESP RX"), (TEA, "ESP TX → Pi RX")]
for i, (c, s) in enumerate(keys):
    x, y = 48 + (i % 3) * 135, 1088 + (i // 3) * 26
    add(f'<line x1="{x}" y1="{y}" x2="{x + 28}" y2="{y}" stroke="{mix(c, .45)}" stroke-width="8" stroke-linecap="round"/>'
        f'<line x1="{x}" y1="{y}" x2="{x + 28}" y2="{y}" stroke="{c}" stroke-width="5" stroke-linecap="round"/>'
        f'<text x="{x + 36}" y="{y + 5}" font-size="13" fill="#e2e8f0">{s}</text>')

add('</svg>')
Path(__file__).with_name("final_wiring_real.svg").write_text("\n".join(out), encoding="utf-8")
print("wrote final_wiring_real.svg")
