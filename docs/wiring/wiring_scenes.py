"""Realistic bench scenes for pilot_wiring.html: the parts as they look on the bench, every wire to its
exact pin or breadboard hole. Imported by make_wiring_page.py.

One mini breadboard (170 points, like the team's) carries the whole signal side. Its halves are drawn
as on the real board: J I H G F | groove | E D C B A, rows 1 to 17. Each 5-hole half-row is one metal
strip; the strips are drawn faintly under the holes so the joins are visible.

Row map (also printed as a table on the page):
  right half (A side faces the ESP32)
    row 2   3V3      A2 ESP32 3V3 · C2 to DHT22 + · D2 to LCD VCC
    row 12  GPIO25   A12 ESP32 GPIO25 · B12 R1
    row 13  C        C13 Q1 collector · E13 fan black (−)
    row 14  B        C14 Q1 base · B14 R1
    row 15  GND      A15 ESP32 GND · C15 Q1 emitter · E15 to Wago GND
  left half
    row 4   midpoint F4 ESP32 GPIO39 · G4 R4 · H4 R5 · I4 C1
    row 6   GND      H6 R5 · I6 C1 · J6 Wago GND
    row 8   12 V     G8 R4 · J8 Wago +12 V
"""

import math

MAT = "#ffffff"
INK = "#1c2530"
MUTED = "#566472"
NET = {  # jumper colours, the same as the page legend
    "12v": "#d6372d", "5v": "#e8842a", "3v3": "#e0559a", "gnd": "#26292e", "sda": "#2d6fd8",
    "scl": "#d9ad00", "tach": "#d9ad00", "pwm": "#5b4fd6", "data": "#2f9e4f", "sense": "#8a5a2b",
    "usb": "#7d8791",
}
BAND = {0: "#1b1b1b", 1: "#7a4a22", 2: "#d0342c", 3: "#ef7d1a", 4: "#f2cf1d", 5: "#2f9e4f", 6: "#2f6fd6",
        7: "#7b4fd1", 8: "#8c8c8c", 9: "#f4f4f4", "g": "#c9a227"}


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Scene:
    def __init__(self, w, h, label):
        self.w, self.h, self.label, self.p = w, h, label, []

    def add(self, s):
        self.p.append(s)

    def text(self, x, y, s, size=12, fill=INK, anchor="start", weight=400, mono=False, halo=None):
        fam = "var(--mono)" if mono else "var(--body)"
        extra = (f' paint-order="stroke" stroke="{halo}" stroke-width="4" stroke-linejoin="round"'
                 if halo else "")
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
                 f'font-weight="{weight}" style="font-family:{fam}"{extra}>{esc(s)}</text>')

    def tag(self, x, y, s, color, anchor="start"):
        """A small label chip, used to name a wire end."""
        wd = 6.6 * len(s) + 12
        x0 = x if anchor == "start" else x - wd if anchor == "end" else x - wd / 2
        self.add(f'<rect x="{x0:.1f}" y="{y - 12}" width="{wd:.1f}" height="18" rx="4" fill="#ffffff" '
                 f'stroke="{color}" stroke-width="1.6"/>')
        self.text(x0 + wd / 2, y + 1, s, 11, INK, "middle", 600, True)

    def chip(self, cx, cy, name):
        """A part name printed on the part, like a silkscreen tag."""
        self.add(f'<rect x="{cx - 9}" y="{cy - 6.5}" width="18" height="13" rx="3" fill="#ffffff" '
                 f'stroke="#1c2530" stroke-width="1"/>')
        self.text(cx, cy + 3.5, name, 8.5, INK, "middle", 700, True)

    def legend(self, x, y, rows, title="Parts on the breadboard"):
        """rows: (name, value, colour code text)."""
        h = 30 + 20 * len(rows)
        self.add(f'<rect x="{x}" y="{y}" width="272" height="{h}" rx="8" fill="#ffffff" stroke="#b9c3cb"/>')
        self.text(x + 12, y + 20, title, 12, INK, "start", 700)
        for i, (n, v, code) in enumerate(rows):
            yy = y + 42 + 20 * i
            self.text(x + 12, yy, n, 11, INK, "start", 700, True)
            self.text(x + 44, yy, v, 11, INK, "start", 500, True)
            self.text(x + 112, yy, code, 10.5, MUTED, "start", 400, True)

    def render(self):
        body = "\n".join(self.p)
        return (f'<svg viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{esc(self.label)}" '
                f'style="min-width:{int(self.w * 0.7)}px">\n'
                f'<rect x="0" y="0" width="{self.w}" height="{self.h}" rx="10" fill="{MAT}"/>\n{body}\n</svg>')

    # ---------------------------------------------------------------- wires
    def wire(self, pts, net, end_a="pin", end_b="pin", width=4.6, color=None):
        """A dupont jumper through the waypoints (Catmull-Rom smoothed). Ends: 'pin' (into a hole),
        'dupont' (female housing on a header pin), None."""
        c = color or NET[net]
        d = smooth(pts)
        self.add(f'<path d="{d}" fill="none" stroke="#0b0f14" stroke-opacity="0.35" stroke-width="{width + 2.4}" '
                 f'stroke-linecap="round" stroke-linejoin="round"/>')
        self.add(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{width}" stroke-linecap="round" '
                 f'stroke-linejoin="round"/>')
        for (x, y), kind in ((pts[0], end_a), (pts[-1], end_b)):
            if kind == "pin":
                self.add(f'<circle cx="{x}" cy="{y}" r="3.4" fill="#c9ced3" stroke="#3b4148" stroke-width="1.2"/>')
            elif kind == "dupont":
                self.add(f'<rect x="{x - 5.5}" y="{y - 5.5}" width="11" height="11" rx="2" fill="#15181c"/>')

    def jumper(self, p1, p2, net):
        """A short pre-cut breadboard jumper lying flat on the board."""
        self.add(f'<line x1="{p1[0]}" y1="{p1[1]}" x2="{p2[0]}" y2="{p2[1]}" stroke="#0b0f14" '
                 f'stroke-opacity="0.35" stroke-width="7" stroke-linecap="round"/>')
        self.add(f'<line x1="{p1[0]}" y1="{p1[1]}" x2="{p2[0]}" y2="{p2[1]}" stroke="{NET[net]}" '
                 f'stroke-width="4.6" stroke-linecap="round"/>')
        for x, y in (p1, p2):
            self.add(f'<circle cx="{x}" cy="{y}" r="3.4" fill="#c9ced3" stroke="#3b4148" stroke-width="1.2"/>')

    # ---------------------------------------------------------------- passives
    def resistor(self, p1, p2, digits, name, value, label_side="right"):
        """Through-hole resistor standing between two holes (vertical). digits: (d1, d2, multiplier)."""
        (x1, y1), (x2, y2) = p1, p2
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#9aa3ab" stroke-width="2.2"/>')
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        ln = min(34, abs(y2 - y1) - 12)
        self.add(f'<rect x="{cx - 6.5}" y="{cy - ln / 2}" width="13" height="{ln}" rx="5" fill="#e6cf9f" '
                 f'stroke="#8a6d3b" stroke-width="1"/>')
        for i, b in enumerate(list(digits) + ["g"]):
            yy = cy - ln / 2 + 5 + i * (ln - 10) / 3 if i < 3 else cy + ln / 2 - 6
            self.add(f'<rect x="{cx - 6.5}" y="{yy - 1.6:.1f}" width="13" height="3.2" fill="{BAND[b]}"/>')
        for x, y in (p1, p2):
            self.add(f'<circle cx="{x}" cy="{y}" r="2.6" fill="#b8bfc6" stroke="#5b636b" stroke-width="1"/>')
        self.chip(cx, cy, name)

    def ceramic(self, p1, p2, name, value):
        (x1, y1), (x2, y2) = p1, p2
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#9aa3ab" stroke-width="2"/>')
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        self.add(f'<ellipse cx="{cx}" cy="{cy}" rx="8" ry="10" fill="#e39b3c" stroke="#a5621a" stroke-width="1"/>')
        for x, y in (p1, p2):
            self.add(f'<circle cx="{x}" cy="{y}" r="2.6" fill="#b8bfc6" stroke="#5b636b" stroke-width="1"/>')
        self.chip(cx, cy, name)

    def npn(self, pc, pb, pe, name="Q1"):
        """TO-92 seen from above, legs in one column: C, B, E from top to bottom."""
        x = pc[0]
        top, bot = pc[1] - 11, pe[1] + 11
        self.add(f'<path d="M {x - 7} {top} L {x - 7} {bot} L {x + 3} {bot} A 13 {(bot - top) / 2} 0 0 0 '
                 f'{x + 3} {top} Z" fill="#1d1f22" stroke="#000" stroke-width="1"/>')
        for (px, py), lab in ((pc, "C"), (pb, "B"), (pe, "E")):
            self.add(f'<circle cx="{px}" cy="{py}" r="2.6" fill="#b8bfc6" stroke="#5b636b" stroke-width="1"/>')
            self.text(px + 9, py + 4, lab, 10, "#ffffff", "middle", 700, True)
        self.chip(x - 20, pb[1], name)


def smooth(pts):
    if len(pts) == 2:
        return f"M {pts[0][0]} {pts[0][1]} L {pts[1][0]} {pts[1][1]}"
    d = f"M {pts[0][0]} {pts[0][1]}"
    p = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C {c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]} {p2[1]}"
    return d


# ==================================================================== breadboard
class Breadboard:
    """Mini 170-point board: J I H G F | groove | E D C B A, rows 1..17, 20 px pitch."""
    COLS = {"J": 30, "I": 50, "H": 70, "G": 90, "F": 110, "E": 160, "D": 180, "C": 200, "B": 220, "A": 240}

    def __init__(self, sc, bx, by):
        self.sc, self.bx, self.by = sc, bx, by

    def hole(self, name):
        col, row = name[0], int(name[1:])
        return (self.bx + self.COLS[col], self.by + 40 + (row - 1) * 20)

    def draw(self, bands=()):
        sc, bx, by = self.sc, self.bx, self.by
        sc.add(f'<rect x="{bx}" y="{by}" width="270" height="385" rx="6" fill="#f5f2ea" stroke="#c9c1ad" '
               f'stroke-width="1.5"/>')
        sc.add(f'<rect x="{bx + 122}" y="{by + 4}" width="26" height="377" fill="#e7e0cc"/>')
        for row, half, net in bands:   # coloured band = this half-row carries that net
            x0 = bx + (22 if half == "L" else 152)
            y = by + 40 + (row - 1) * 20
            sc.add(f'<rect x="{x0}" y="{y - 8}" width="96" height="16" rx="5" fill="{NET[net]}" '
                   f'fill-opacity="0.26"/>')
        for r in range(1, 18):
            y = by + 40 + (r - 1) * 20
            for x0 in (bx + 26, bx + 156):   # the metal strip under each half-row
                sc.add(f'<rect x="{x0}" y="{y - 2}" width="88" height="4" rx="2" fill="#aab3bb" fill-opacity="0.45"/>')
            for col in self.COLS.values():
                sc.add(f'<rect x="{bx + col - 3}" y="{y - 3}" width="6" height="6" rx="1" fill="#3a3d42"/>')
            sc.text(bx + 12, y + 4, str(r), 10, MUTED, "middle", 500, True)
            sc.text(bx + 258, y + 4, str(r), 10, MUTED, "middle", 500, True)
        for col, x in self.COLS.items():
            sc.text(bx + x, by + 22, col, 11, MUTED, "middle", 700, True)
            sc.text(bx + x, by + 376, col, 11, MUTED, "middle", 700, True)


# ==================================================================== modules
DEVKIT_LEFT = ["3V3", "EN", "VP 36", "VN 39", "34", "35", "32", "33", "25", "26", "27", "14", "12", "GND",
               "13", "D2", "D3", "CMD", "5V"]
DEVKIT_RIGHT = ["GND", "23", "22", "TX", "RX", "21", "GND", "19", "18", "5", "17", "16", "4", "0", "2", "15",
                "D1", "D0", "CLK"]


def devkit(sc, ex, ey, used_left=(), used_right=()):
    """ESP32-DevKitC V4 from above, antenna up, USB down. Pin k of each header at y = ey + 110 + 20k.
    Returns (left_pin(k), right_pin(k))."""
    sc.add(f'<rect x="{ex}" y="{ey}" width="200" height="520" rx="8" fill="#1c1f24" stroke="#000" stroke-width="1"/>')
    sc.add(f'<rect x="{ex + 58}" y="{ey + 10}" width="84" height="22" rx="2" fill="#2a2f36"/>')
    sc.add(f'<path d="M {ex + 64} {ey + 26} l 8 -10 l 8 10 l 8 -10 l 8 10 l 8 -10 l 8 10 l 8 -10 l 8 10" '
           f'fill="none" stroke="#c9a227" stroke-width="1.6"/>')
    sc.add(f'<rect x="{ex + 58}" y="{ey + 34}" width="84" height="64" rx="3" fill="#c8cdd2" stroke="#8b9297" stroke-width="1"/>')
    sc.text(ex + 100, ey + 62, "ESP32-WROOM", 9.5, "#2b3036", "middle", 700, True)
    sc.text(ex + 100, ey + 76, "-32E", 9.5, "#2b3036", "middle", 700, True)
    lx, rx = ex + 14, ex + 186
    for k, lab in enumerate(DEVKIT_LEFT):
        y = ey + 110 + 20 * k
        ring = "#ffd34d" if k in used_left else "#8a7a3a"
        sc.add(f'<rect x="{lx - 5}" y="{y - 5}" width="10" height="10" fill="#0d0f12" stroke="{ring}" stroke-width="1.6"/>')
        sc.text(lx + 11, y + 4, lab, 10, "#ffffff" if k in used_left else "#9aa6b1", "start",
                700 if k in used_left else 400, True)
    for k, lab in enumerate(DEVKIT_RIGHT):
        y = ey + 110 + 20 * k
        ring = "#ffd34d" if k in used_right else "#8a7a3a"
        sc.add(f'<rect x="{rx - 5}" y="{y - 5}" width="10" height="10" fill="#0d0f12" stroke="{ring}" stroke-width="1.6"/>')
        sc.text(rx - 11, y + 4, lab, 10, "#ffffff" if k in used_right else "#9aa6b1", "end",
                700 if k in used_right else 400, True)
    sc.text(ex + 100, ey + 495, "ESP32-DevKitC V4", 11, "#ffffff", "middle", 700)
    sc.add(f'<rect x="{ex + 84}" y="{ey + 506}" width="32" height="18" rx="3" fill="#a9b0b7" stroke="#6b737b"/>')
    for bx_, lab in ((ex + 40, "EN"), (ex + 160, "BOOT")):
        sc.add(f'<rect x="{bx_ - 8}" y="{ey + 500}" width="16" height="12" rx="2" fill="#d9dde1"/>')
        sc.text(bx_, ey + 490, lab, 8.5, "#9aa6b1", "middle", 500, True)
    return (lambda k: (lx, ey + 110 + 20 * k)), (lambda k: (rx, ey + 110 + 20 * k))


def dht22(sc, x, y, pins=("+", "out", "−")):
    """DHT22 module, header on its left edge. Returns {label: (x, y)}."""
    sc.add(f'<rect x="{x}" y="{y}" width="120" height="96" rx="6" fill="#1f5fa8" stroke="#0f3c70"/>')
    sc.add(f'<rect x="{x + 42}" y="{y + 8}" width="70" height="80" rx="5" fill="#f1f1f1" stroke="#c4c4c4"/>')
    for i in range(6):
        sc.add(f'<rect x="{x + 50}" y="{y + 16 + i * 12}" width="54" height="5" rx="2" fill="#cfcfcf"/>')
    out = {}
    for i, lab in enumerate(pins):
        py = y + 24 + i * 24
        sc.add(f'<rect x="{x - 12}" y="{py - 3}" width="14" height="6" fill="#d4a63a"/>')
        sc.text(x + 6, py + 4, lab, 11, "#ffffff", "start", 700, True)
        out[lab] = (x - 12, py)
    sc.text(x + 60, y + 114, "DHT22 module", 12, INK, "middle", 700)
    return out


def lcd20x2(sc, x, y, line1, line2):
    """20x2 LCD with its I2C backpack; the backpack header sticks out on the left. Returns pin dict."""
    sc.add(f'<rect x="{x}" y="{y}" width="330" height="140" rx="7" fill="#2e8b3a" stroke="#1b5e24"/>')
    sc.add(f'<rect x="{x + 34}" y="{y + 20}" width="276" height="100" rx="5" fill="#141518"/>')
    sc.add(f'<rect x="{x + 46}" y="{y + 32}" width="252" height="76" rx="3" fill="#3b5bd0"/>')
    for i, line in enumerate((line1, line2)):
        sc.add(f'<text x="{x + 54}" y="{y + 62 + i * 30}" font-size="18.5" fill="#eef2ff" textLength="236" '
               f'lengthAdjust="spacingAndGlyphs" style="font-family:var(--mono);white-space:pre">{esc(line)}</text>')
    out = {}
    for i, lab in enumerate(("GND", "VCC", "SDA", "SCL")):
        py = y + 40 + i * 20
        sc.add(f'<rect x="{x - 16}" y="{py - 3}" width="18" height="6" fill="#d4a63a"/>')
        sc.text(x + 5, py + 4, lab, 10.5, "#ffffff", "start", 700, True)
        out[lab] = (x - 16, py)
    sc.text(x + 165, y + 158, "LCD 20×2 + I2C backpack (PCF8574, 0x27)", 12, INK, "middle", 700)
    return out


def fan(sc, x, y):
    """2-wire 12 V fan (red +, black −) with the 1N4007 across its leads. Returns {"+": .., "-": ..},
    the free ends of the two leads after the diode."""
    sc.add(f'<rect x="{x}" y="{y}" width="150" height="150" rx="14" fill="#2b2f35" stroke="#111"/>')
    cx, cy = x + 75, y + 75
    sc.add(f'<circle cx="{cx}" cy="{cy}" r="64" fill="#3a3f46"/>')
    for i in range(7):
        a = i * 2 * math.pi / 7
        x1, y1 = cx + 22 * math.cos(a), cy + 22 * math.sin(a)
        x2, y2 = cx + 60 * math.cos(a + 0.5), cy + 60 * math.sin(a + 0.5)
        sc.add(f'<path d="M {x1:.1f} {y1:.1f} Q {cx + 50 * math.cos(a - 0.2):.1f} {cy + 50 * math.sin(a - 0.2):.1f} '
               f'{x2:.1f} {y2:.1f}" fill="none" stroke="#5a616a" stroke-width="10" stroke-linecap="round"/>')
    sc.add(f'<circle cx="{cx}" cy="{cy}" r="22" fill="#1d2025"/>')
    sc.text(cx, cy + 4, "12 V", 11, "#c9ced3", "middle", 700, True)
    for i in range(4):
        hx, hy = x + 12 + (i % 2) * 126, y + 12 + (i // 2) * 126
        sc.add(f'<circle cx="{hx}" cy="{hy}" r="5" fill="{MAT}"/>')
    # the two leads, then the diode across them (stripe on the + side)
    dx, yp, yn = x + 200, y + 40, y + 100
    sc.add(f'<path d="{smooth([(x + 150, y + 66), (x + 175, y + 60), (dx, yp)])}" fill="none" stroke="#d6372d" stroke-width="3.4"/>')
    sc.add(f'<path d="{smooth([(x + 150, y + 82), (x + 175, y + 90), (dx, yn)])}" fill="none" stroke="#1b1b1b" stroke-width="3.4"/>')
    sc.add(f'<line x1="{dx}" y1="{yp}" x2="{dx}" y2="{yn}" stroke="#9aa3ab" stroke-width="2"/>')
    sc.add(f'<rect x="{dx - 6}" y="{yp + 16}" width="12" height="28" rx="2" fill="#1d1f22"/>')
    sc.add(f'<rect x="{dx - 6}" y="{yp + 17}" width="12" height="5" fill="#d9dde1"/>')
    sc.chip(dx + 22, yp + 30, "D1")
    sc.text(x + 75, y + 172, "Fan 12 V, 2 wires", 12, INK, "middle", 700)
    return {"+": (dx, yp), "-": (dx, yn)}


def wago(sc, x, y, title, n=5):
    """Wago 221 lever block, wire entries on its left side. Returns entry points list."""
    sc.add(f'<rect x="{x}" y="{y}" width="56" height="{n * 20 + 10}" rx="5" fill="#dfe4e8" stroke="#8d969e"/>')
    out = []
    for i in range(n):
        py = y + 15 + i * 20
        sc.add(f'<rect x="{x + 24}" y="{py - 7}" width="28" height="14" rx="3" fill="#f07c1b" stroke="#a54d06"/>')
        sc.add(f'<circle cx="{x + 10}" cy="{py}" r="5" fill="#b9c0c6" stroke="#6b737b"/>')
        out.append((x + 10, py))
    sc.text(x + 28, y - 8, title, 11.5, INK, "middle", 700)
    return out


# ==================================================================== signal board scenes
def signal_scene(depts, title_label):
    """The ESP32 + mini breadboard scene, with only the parts of `depts` drawn
    (subset of 'sensors', 'fan', 'divider')."""
    allp = {"sensors", "fan", "divider"}
    d = set(depts) if depts else allp
    sc = Scene(1320, 820, title_label)
    bb = Breadboard(sc, 300, 150)
    H = bb.hole

    bands = []
    if "sensors" in d:
        bands.append((2, "R", "3v3"))
    if "fan" in d:
        bands += [(12, "R", "pwm"), (13, "R", "gnd"), (15, "R", "gnd")]
    if "divider" in d:
        bands += [(4, "L", "sense"), (6, "L", "gnd"), (8, "L", "12v"), (15, "R", "gnd")]
    bb.draw(bands)

    used_l = set()
    used_r = set()
    if "sensors" in d:
        used_l.add(0)
    if "fan" in d:
        used_l |= {8, 13}
    if "divider" in d:
        used_l |= {3, 13}
    if "sensors" in d:
        used_r |= {0, 2, 5, 6, 12}
    L, R = devkit(sc, 640, 100, used_l, used_r)

    # wires from the ESP32's left header into column A / F
    if "sensors" in d:
        sc.wire([L(0), H("A2")], "3v3", "dupont", "pin")
    if "fan" in d:
        sc.wire([L(8), (610, 372), (575, 404), H("A12")], "pwm", "dupont", "pin")
    if d & {"fan", "divider"}:
        sc.wire([L(13), H("A15")], "gnd", "dupont", "pin")
    if "divider" in d:
        sc.wire([L(3), (610, 262), (560, 228), (470, 226), (425, 236), H("F4")], "sense", "dupont", "pin")

    # parts on the board
    if "fan" in d:
        sc.resistor(H("B12"), H("B14"), (3, 3, 1), "R1", "330 Ω")
        sc.npn(H("C13"), H("C14"), H("C15"))
    if "divider" in d:
        sc.resistor(H("G4"), H("G8"), (4, 7, 3), "R4", "47 kΩ")
        sc.resistor(H("H4"), H("H6"), (1, 0, 3), "R5", "10 kΩ", "left")
        sc.ceramic(H("I4"), H("I6"), "C1", "100 nF")

    # wires to the two Wago blocks (drawn in the power picture) end in a tag; the fan sits bottom left
    if d & {"fan", "divider"}:
        sc.wire([H("E15"), (478, 520), (500, 566)], "gnd", "pin", None)
        sc.tag(500, 590, "to GND Wago", NET["gnd"], "middle")
    if "fan" in d:
        fp = fan(sc, 40, 620)
        sc.wire([fp["+"], (280, 640), (320, 630)], "12v", None, None)
        sc.tag(326, 634, "to +12 V Wago", NET["12v"])
        sc.wire([fp["-"], (330, 716), (436, 690), (440, 560), (446, 460), H("E13")], "gnd", None, "pin")
    if "divider" in d:
        sc.wire([(240, 290), H("J6")], "gnd", None, "pin")
        sc.tag(236, 294, "from GND Wago", NET["gnd"], "end")
        sc.wire([(240, 330), H("J8")], "12v", None, "pin")
        sc.tag(236, 334, "from +12 V Wago", NET["12v"], "end")

    # 5 V from the buck
    if d & {"fan", "divider"} or not depts:
        sc.wire([L(18), (626, 600), (650, 660), (700, 690)], "5v", "dupont", None)
        sc.tag(706, 694, "5.0 V from buck OUT+", NET["5v"])

    # sensors and screen, right of the ESP32
    if "sensors" in d:
        lp = lcd20x2(sc, 950, 110, "T 31.2C  RH 62%  D07", "Set 32.0C  AUTO")
        dp = dht22(sc, 1000, 470, ("−", "out", "+"))
        sc.wire([H("D2"), (480, 120), (560, 60), (880, 50), (910, 120), lp["VCC"]], "3v3", "pin", "dupont")
        sc.wire([H("C2"), (500, 110), (590, 74), (900, 70), (925, 300), (930, 520), dp["+"]], "3v3", "pin", "dupont")
        sc.wire([R(0), (880, 210), lp["GND"]], "gnd", "dupont", "dupont")
        sc.wire([R(2), (870, 250), (900, 200), lp["SCL"]], "scl", "dupont", "dupont")
        sc.wire([R(5), (870, 310), (905, 180), lp["SDA"]], "sda", "dupont", "dupont")
        sc.wire([R(6), (900, 340), (960, 494), dp["−"]], "gnd", "dupont", "dupont")
        sc.wire([R(12), (920, 460), dp["out"]], "data", "dupont", "dupont")

    # captions on the mat
    rows = []
    if "fan" in d:
        rows += [("R1", "330 Ω", "orange orange brown"), ("Q1", "2N2222", "NPN, not a BC547"),
                 ("D1", "1N4007", "stripe on the + side")]
    if "divider" in d:
        rows += [("R4", "47 kΩ", "yellow violet orange"), ("R5", "10 kΩ", "brown black orange"),
                 ("C1", "100 nF", "ceramic, marked 104")]
    if rows:
        sc.legend(16, 16, rows)
    if "divider" in d:
        sc.tag(16, 60 + 20 * len(rows) + 20, "row 4 to row 6 ≤ 2.6 V", NET["sense"])
    sc.text(435, 140, "groove", 10, MUTED, "middle", 500, True)
    return sc.render()


# ==================================================================== power scene
def power_scene():
    sc = Scene(1320, 560, "Power department: 3S 18650 holder into the BMS balance pads, BMS P+ through the 3 A "
               "blade fuse into the +12 V Wago, BMS P− into the GND Wago; the buck converter, the fan, the "
               "breadboard and the ESP32 take their 12 V and ground from those two Wagos.")
    # cell holder
    x, y = 40, 70
    sc.add(f'<rect x="{x}" y="{y}" width="250" height="190" rx="10" fill="#202327" stroke="#000"/>')
    for i in range(3):
        cy = y + 35 + i * 60
        sc.add(f'<rect x="{x + 22}" y="{cy - 20}" width="206" height="40" rx="12" fill="#2f63b8" stroke="#163c7a"/>')
        sc.add(f'<rect x="{x + 212}" y="{cy - 9}" width="12" height="18" rx="3" fill="#c9ced3"/>')
        sc.text(x + 110, cy + 5, f"18650 #{3 - i}", 13, "#ffffff", "middle", 700, True)
        sc.text(x + 34, cy + 5, "−", 15, "#ffffff", "middle", 700)
        sc.text(x + 200, cy + 5, "+", 15, "#ffffff", "middle", 700)
    sc.text(x + 125, y + 215, "3S series holder: #1 − is the pack −, #3 + is the pack +", 12, INK, "middle", 700)
    sc.text(x + 125, y + 231, "same model, same batch, same charge", 11, MUTED, "middle", 500, True)
    # BMS
    bx, by = 400, 80
    sc.add(f'<rect x="{bx}" y="{by}" width="170" height="170" rx="6" fill="#1e7a4a" stroke="#0f4d2c"/>')
    sc.text(bx + 95, by + 84, "BMS 3S", 15, "#ffffff", "middle", 700)
    sc.text(bx + 95, by + 128, "balancing", 10.5, "#d6f0e1", "middle", 500, True)
    sc.text(bx + 95, by + 142, "10 A+", 10.5, "#d6f0e1", "middle", 500, True)
    pads_l = {"B+": by + 25, "B2": by + 65, "B1": by + 105, "B−": by + 145}
    for lab, py in pads_l.items():
        sc.add(f'<rect x="{bx - 2}" y="{py - 8}" width="22" height="16" rx="2" fill="#d9b44a"/>')
        sc.text(bx + 26, py + 4, lab, 11, "#ffffff", "start", 700, True)
    pads_r = {"P+": by + 45, "P−": by + 125}
    for lab, py in pads_r.items():
        sc.add(f'<rect x="{bx + 150}" y="{py - 8}" width="22" height="16" rx="2" fill="#d9b44a"/>')
        sc.text(bx + 144, py + 4, lab, 11, "#ffffff", "end", 700, True)
    # balance and main wires (cells in series: #1 − is B−, #1+/#2− is B1, #2+/#3− is B2, #3 + is B+)
    c = [(x + 218, y + 35), (x + 218, y + 95), (x + 218, y + 155)]
    sc.wire([c[0], (330, 105), (bx + 9, pads_l["B+"])], "12v", None, "pin")
    sc.wire([(x + 34, y + 155), (20, 240), (20, 300), (330, 300), (370, 230), (bx + 9, pads_l["B−"])], "gnd", None, "pin")
    sc.wire([c[1], (330, 160), (bx + 9, pads_l["B2"])], "usb", None, "pin", 3.2, "#e6e6e6")
    sc.wire([c[2], (340, 190), (bx + 9, pads_l["B1"])], "usb", None, "pin", 3.2, "#e6e6e6")
    sc.text(300, 330, "white: balance taps B1, B2 (to the cell joints)", 11, MUTED, "start", 500, True)
    # fuse
    fx, fy = 640, 105
    sc.add(f'<rect x="{fx}" y="{fy}" width="80" height="40" rx="8" fill="#b72a24" stroke="#701410"/>')
    sc.add(f'<rect x="{fx + 22}" y="{fy + 8}" width="36" height="24" rx="3" fill="#8f5bd6" stroke="#4c2a86"/>')
    sc.text(fx + 40, fy + 25, "3 A", 11, "#ffffff", "middle", 700, True)
    sc.text(fx + 40, fy - 10, "blade fuse 3 A", 12, INK, "middle", 700)
    sc.wire([(bx + 161, pads_r["P+"]), (600, 125), (fx, 125)], "12v", "pin", None)
    # Wagos
    wp = wago(sc, 800, 70, "Wago +12 V", 4)
    wg = wago(sc, 800, 250, "Wago GND", 5)
    sc.wire([(fx + 80, 125), (760, 110), wp[0]], "12v", None, "pin")
    sc.wire([(bx + 161, pads_r["P−"]), (650, 215), (760, 265), wg[0]], "gnd", "pin", "pin")
    # buck
    kx, ky = 1000, 60
    sc.add(f'<rect x="{kx}" y="{ky}" width="190" height="120" rx="6" fill="#1f5fa8" stroke="#0f3c70"/>')
    sc.add(f'<rect x="{kx + 62}" y="{ky + 24}" width="56" height="56" rx="10" fill="#26292e"/>')
    sc.text(kx + 90, ky + 57, "330", 11, "#c9ced3", "middle", 700, True)
    sc.add(f'<circle cx="{kx + 36}" cy="{ky + 52}" r="16" fill="#2b2f35" stroke="#8d969e"/>')
    sc.add(f'<circle cx="{kx + 150}" cy="{ky + 52}" r="16" fill="#2b2f35" stroke="#8d969e"/>')
    sc.add(f'<rect x="{kx + 130}" y="{ky + 86}" width="22" height="22" rx="2" fill="#3e7fd6" stroke="#fff"/>')
    sc.text(kx + 141, ky + 101, "+", 13, "#ffffff", "middle", 700)
    for lab, (px, py) in {"IN+": (kx + 10, ky + 20), "IN−": (kx + 10, ky + 100), "OUT+": (kx + 180, ky + 20),
                          "OUT−": (kx + 180, ky + 100)}.items():
        sc.add(f'<rect x="{px - 7}" y="{py - 7}" width="14" height="14" rx="2" fill="#d9b44a"/>')
    sc.text(kx + 95, ky + 152, "Buck LM2596: 12 V → 5.0 V", 12, INK, "middle", 700)
    sc.text(kx + 95, ky + 168, "turn the screw to 5.0 V before connecting", 11, MUTED, "middle", 500, True)
    sc.text(kx + 6, ky - 6, "IN+", 10, INK, "start", 700, True)
    sc.text(kx + 6, ky + 128, "IN−", 10, INK, "start", 700, True)
    sc.text(kx + 186, ky - 6, "OUT+", 10, INK, "end", 700, True)
    sc.text(kx + 186, ky + 128, "OUT−", 10, INK, "end", 700, True)
    sc.wire([wp[1], (900, 60), (kx + 10, ky + 20)], "12v", "pin", "pin")
    sc.wire([wg[1], (930, 190), (kx + 10, ky + 100)], "gnd", "pin", "pin")
    sc.wire([(kx + 180, ky + 20), (1250, 90), (1270, 200), (1270, 240)], "5v", "pin", None)
    sc.tag(1180, 262, "to ESP32 5V", NET["5v"])
    # outputs to the rest of the system
    outs_p = [(wp[2], "to fan red (+)"), (wp[3], "to breadboard J8")]
    for i, ((px, py), lab) in enumerate(outs_p):
        sc.wire([(px, py), (720, py + 30 + i * 6), (700, 400 + i * 30)], "12v", "pin", None)
        sc.tag(694, 404 + i * 30, lab, NET["12v"], "end")
    outs_g = [(wg[2], "to breadboard E15 (ESP32 GND)"), (wg[3], "to breadboard J6 (divider GND)")]
    for i, ((px, py), lab) in enumerate(outs_g):
        sc.wire([(px, py), (930, py + 60), (940, 400 + i * 30)], "gnd", "pin", None)
        sc.tag(950, 404 + i * 30, lab, NET["gnd"], "start")
    # charger
    sc.add(f'<rect x="{40}" y="{400}" width="200" height="70" rx="10" fill="#3b4148" stroke="#1e2227"/>')
    sc.text(140, 430, "3S charger 12.6 V", 13, "#ffffff", "middle", 700)
    sc.text(140, 448, "CC/CV · 1–2 A", 11, "#c9ced3", "middle", 500, True)
    sc.add(f'<path d="{smooth([(240, 428), (420, 420), (600, 380), (612, 200), (600, 150), (bx + 172, pads_r["P+"] + 6)])}" '
           f'fill="none" stroke="#d6372d" stroke-width="2.4" stroke-dasharray="7 5"/>')
    sc.add(f'<path d="{smooth([(240, 452), (440, 446), (620, 400), (630, 250), (bx + 172, pads_r["P−"] + 6)])}" '
           f'fill="none" stroke="#26292e" stroke-width="2.4" stroke-dasharray="7 5"/>')
    sc.text(140, 490, "dashed: only while charging, on P+ / P−", 11, MUTED, "middle", 500, True)
    sc.tag(330, 530, "never take ground from B−: every ground goes to the GND Wago from P−", NET["gnd"], "start")
    return sc.render()


# ==================================================================== Pi scene
def pi_scene():
    sc = Scene(1320, 540, "Raspberry Pi department: the power bank feeds the Pi's USB-C; the case fan sits on "
               "header pins 4 and 6; the camera on a USB port; one USB-A to micro-USB data cable goes to the ESP32.")
    # power bank
    sc.add('<rect x="40" y="90" width="190" height="110" rx="16" fill="#2b2f35" stroke="#111"/>')
    sc.text(135, 140, "Power bank", 14, "#ffffff", "middle", 700)
    sc.text(135, 160, "20,000 mAh · PD 5 V / 3 A", 10.5, "#c9ced3", "middle", 500, True)
    sc.add('<rect x="222" y="138" width="14" height="22" rx="3" fill="#a9b0b7"/>')
    # Pi
    px, py = 380, 80
    sc.add(f'<rect x="{px}" y="{py}" width="400" height="265" rx="12" fill="#2f8f45" stroke="#185c28"/>')
    for i in range(20):
        for j in range(2):
            hx, hy = px + 60 + i * 14, py + 16 + j * 14
            fill = "#ffd34d" if (j == 0 and i in (1, 2)) else "#15181c"
            sc.add(f'<rect x="{hx - 5}" y="{hy - 5}" width="10" height="10" fill="{fill}" stroke="#8a7a3a"/>')
    sc.text(px + 60, py + 52, "pin 1 · 3", 9.5, "#e9f5ea", "middle", 500, True)
    sc.text(px + 110, py + 52, "fan on pin 4 (5 V) and pin 6 (GND)", 9.5, "#e9f5ea", "start", 700, True)
    sc.add(f'<rect x="{px + 150}" y="{py + 95}" width="90" height="90" rx="4" fill="#b9bec4" stroke="#7d848b"/>')
    sc.text(px + 195, py + 145, "BCM2711", 11, "#2b3036", "middle", 700, True)
    sc.add(f'<rect x="{px - 8}" y="{py + 210}" width="26" height="20" rx="4" fill="#a9b0b7"/>')
    sc.text(px + 30, py + 224, "USB-C power", 10.5, "#e9f5ea", "start", 700, True)
    for i in range(2):
        sc.add(f'<rect x="{px + 340}" y="{py + 60 + i * 60}" width="72" height="50" rx="4" fill="#c4c9ce" stroke="#7d848b"/>')
        sc.text(px + 376, py + 90 + i * 60, "USB-A", 10.5, "#2b3036", "middle", 700, True)
    sc.add(f'<rect x="{px + 340}" y="{py + 185}" width="72" height="60" rx="4" fill="#c4c9ce" stroke="#7d848b"/>')
    sc.text(px + 376, py + 220, "Ethernet", 10.5, "#2b3036", "middle", 700, True)
    sc.text(px + 170, py + 290, "Raspberry Pi 4B 8 GB (heatsinks on CPU, RAM, USB chip)", 12, INK, "middle", 700)
    sc.wire([(236, 149), (300, 180), (330, 300), (px - 8, py + 220)], "usb", None, None, 7)
    sc.tag(250, 262, "USB-C", NET["usb"])
    # case fan
    sc.add('<rect x="860" y="20" width="90" height="90" rx="10" fill="#2b2f35" stroke="#111"/>')
    sc.add('<circle cx="905" cy="65" r="36" fill="#3a3f46"/>')
    sc.add('<circle cx="905" cy="65" r="12" fill="#1d2025"/>')
    sc.text(905, 128, "case fan 5 V", 11.5, INK, "middle", 700)
    sc.wire([(px + 74, py + 16), (600, 40), (840, 50), (860, 60)], "12v", "dupont", None, 3.4)
    sc.wire([(px + 88, py + 16), (620, 60), (840, 72), (860, 74)], "gnd", "dupont", None, 3.4)
    sc.text(980, 60, "red → pin 4 (5 V), black → pin 6 (GND)", 11, MUTED, "start", 500, True)
    sc.text(980, 76, "pin 1 (3.3 V) instead of 4 = quieter", 11, MUTED, "start", 500, True)
    # ESP32 small
    ex, ey = 1040, 250
    sc.add(f'<rect x="{ex}" y="{ey}" width="110" height="200" rx="6" fill="#1c1f24"/>')
    sc.add(f'<rect x="{ex + 25}" y="{ey + 14}" width="60" height="50" rx="3" fill="#c8cdd2"/>')
    sc.text(ex + 55, ey + 120, "ESP32", 12, "#ffffff", "middle", 700)
    sc.text(ex + 55, ey + 136, "DevKitC V4", 10, "#9aa6b1", "middle", 500, True)
    sc.add(f'<rect x="{ex + 40}" y="{ey + 192}" width="30" height="14" rx="3" fill="#a9b0b7"/>')
    sc.wire([(px + 412, py + 85), (930, 170), (960, 480), (ex + 55, 490), (ex + 55, ey + 206)], "usb", None, None, 7)
    sc.tag(980, 516, "USB-A → micro-USB, data cable", NET["usb"])
    # camera
    sc.add('<rect x="830" y="330" width="80" height="60" rx="6" fill="#2b2f35"/>')
    sc.add('<circle cx="870" cy="360" r="18" fill="#111" stroke="#8d969e" stroke-width="3"/>')
    sc.text(870, 408, "USB camera", 11.5, INK, "middle", 700)
    sc.wire([(px + 412, py + 145), (815, 250), (840, 300), (850, 330)], "usb", None, None, 6)
    sc.text(40, 470, "The Pi has its own power bank: never join it to the buck's 5 V. "
            "Check vcgencmd get_throttled = 0x0 and the temperature under 70 °C.", 12, INK, "start", 500)
    return sc.render()
