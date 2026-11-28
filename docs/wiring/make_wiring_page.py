"""Builds docs/wiring/pilot_wiring.html: the whole pilot circuit and one diagram per branch, as inline SVG.

Drawn from guide.md and firmware/include/spg_hardware.h. The page text is in wiring_page_template.html;
this script draws the six diagrams and puts them in. Run: edge/.venv/Scripts/python docs/wiring/make_wiring_page.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent


class S:
    def __init__(self, w, h, label):
        self.w, self.h, self.label, self.p = w, h, label, []

    def add(self, s):
        self.p.append(s)

    def box(self, x, y, w, h, title, sub=None, tx=None, ty=None, anchor="start", kind="box"):
        self.add(f'<rect class="{kind}" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>')
        tx = x + 10 if tx is None else tx
        ty = y + 20 if ty is None else ty
        self.add(f'<text class="t" x="{tx}" y="{ty}" text-anchor="{anchor}">{title}</text>')
        if sub:
            for i, line in enumerate(sub.split("|")):
                self.add(f'<text class="s" x="{tx}" y="{ty + 16 + 14 * i}" text-anchor="{anchor}">{line}</text>')

    def pin(self, x, y, label, side):
        self.add(f'<circle class="pn" cx="{x}" cy="{y}" r="3.2"/>')
        if side == "l":
            self.add(f'<text class="pl" x="{x + 8}" y="{y + 4}">{label}</text>')
        elif side == "r":
            self.add(f'<text class="pl" x="{x - 8}" y="{y + 4}" text-anchor="end">{label}</text>')
        elif side == "b":
            self.add(f'<text class="pl" x="{x}" y="{y - 8}" text-anchor="middle">{label}</text>')
        elif side == "t":
            self.add(f'<text class="pl" x="{x}" y="{y + 15}" text-anchor="middle">{label}</text>')

    def wire(self, pts, cls, hops=(), dash=False, front=False):
        d = f"M {pts[0][0]} {pts[0][1]}"
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if y1 == y2:
                sgn = 1 if x2 > x1 else -1
                hs = sorted([hx for hx, hy in hops if hy == y1 and min(x1, x2) < hx < max(x1, x2)],
                            key=lambda v: v * sgn)
                for hx in hs:
                    sweep = 1 if sgn > 0 else 0
                    d += f" L {hx - 6 * sgn} {y1} A 6 6 0 0 {sweep} {hx + 6 * sgn} {y1}"
            d += f" L {x2} {y2}"
        extra = " dash" if dash else ""
        self.add(f'<path class="w {cls}{extra}" d="{d}"/>')

    def dot(self, x, y, cls):
        self.add(f'<circle class="jd {cls}f" cx="{x}" cy="{y}" r="4"/>')

    def gnd(self, x, y, stub=10):
        self.add(f'<path class="w wg" d="M {x} {y} L {x} {y + stub}"/>')
        y2 = y + stub
        self.add(f'<path class="w wg g" d="M {x-11} {y2} L {x+11} {y2} M {x-7} {y2+5} L {x+7} {y2+5} M {x-3} {y2+10} L {x+3} {y2+10}"/>')

    def res(self, x, y, vertical, label, lx=None, ly=None, anchor="start"):
        # resistor body centred at (x, y), 30 long
        if vertical:
            self.add(f'<rect class="rz" x="{x-6}" y="{y-15}" width="12" height="30" rx="2"/>')
            lx = x + 12 if lx is None else lx
            ly = y + 4 if ly is None else ly
        else:
            self.add(f'<rect class="rz" x="{x-15}" y="{y-6}" width="30" height="12" rx="2"/>')
            lx = x if lx is None else lx
            ly = y - 12 if ly is None else ly
            anchor = "middle" if anchor == "start" else anchor
        self.add(f'<text class="pl strong" x="{lx}" y="{ly}" text-anchor="{anchor}">{label}</text>')

    def txt(self, x, y, s, cls="wl", anchor="start"):
        self.add(f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{anchor}">{s}</text>')

    def render(self):
        body = "\n".join(self.p)
        return (f'<svg viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{self.label}" '
                f'style="min-width:{int(self.w * 0.62)}px">\n{body}\n</svg>')


# ---------------------------------------------------------------- overview
o = S(1340, 705, "Complete pilot circuit: battery pack and BMS through a 3 A fuse to a 12 V bus feeding the fan, "
      "the battery divider and the buck converter; the buck's 5 V feeds the ESP32; the ESP32 reads the DHT22 "
      "and drives the LCD on 3V3, switches the 2-wire fan through an NPN, reads the pack voltage, and talks to the Raspberry Pi over USB.")
# pack + charger
o.box(40, 40, 190, 100, "Li-ion pack 3S + BMS", "3 × 18650, 12.6 V full|BMS with balancing, 10 A")
o.pin(230, 70, "P+", "r"); o.pin(230, 115, "P−", "r")
o.box(40, 205, 190, 62, "Charger 3S 12.6 V", "CC/CV, 1–2 A, on P+ / P−", kind="box opt")
o.wire([(90, 205), (90, 140)], "wr", dash=True); o.wire([(180, 205), (180, 140)], "wg", dash=True)
o.txt(98, 178, "while charging", "wl sm")
o.wire([(230, 115), (252, 115)], "wg"); o.gnd(252, 115, 14)
# fuse + 12 V bus
o.box(280, 55, 90, 30, "Fuse 3 A", tx=325, ty=75, anchor="middle")
o.wire([(230, 70), (280, 70)], "wr"); o.wire([(370, 70), (470, 70)], "wr")
o.wire([(430, 70), (430, 440), (400, 440)], "wr")
o.dot(430, 70, "wr"); o.dot(430, 235, "wr")
o.txt(378, 58, "12 V bus", "wl red")
# buck
o.box(470, 40, 170, 70, "Buck converter", "LM2596 / XL4015|set to 5.0 V first")
o.pin(470, 70, "", "l"); o.pin(640, 70, "", "r")
o.pin(520, 110, "IN−", "b"); o.pin(605, 110, "OUT−", "b")
o.gnd(520, 110, 14); o.gnd(605, 110, 14)
o.wire([(640, 70), (700, 70), (700, 200), (760, 200)], "wo")
o.txt(648, 60, "5.0 V", "wl org")
# divider
o.box(480, 215, 130, 70, "Pack sense", "47 kΩ / 10 kΩ|+ 100 nF")
o.wire([(430, 235), (480, 235)], "wr")
o.pin(610, 250, "", "r"); o.pin(545, 285, "", "t")
o.wire([(610, 250), (760, 250)], "wb"); o.txt(620, 243, "≈ 2.2 V max", "wl sm")
o.gnd(545, 285, 14)
# fan
o.box(250, 410, 150, 130, "Fan 12 V", "2 wires", tx=260, ty=480)
o.pin(400, 440, "red +", "r"); o.pin(400, 515, "black −", "r")
o.txt(250, 566, "1N4007 across the fan, stripe on +", "wl sm")
# NPN
o.box(500, 495, 110, 60, "NPN", "2N2222", tx=555, ty=518, anchor="middle")
o.wire([(400, 515), (500, 515)], "wg"); o.txt(410, 507, "collector", "wl sm")
o.wire([(760, 380), (700, 380), (700, 515), (610, 515)], "wp")
o.txt(616, 507, "base", "wl sm")
o.gnd(555, 555, 12)
o.txt(708, 455, "330 Ω in series", "wl sm")
# ESP32
o.box(760, 170, 200, 280, "ESP32-DevKitC V4", "safety controller", tx=860, ty=290, anchor="middle", kind="box mcu")
for y, l in [(200, "5V"), (250, "GPIO39"), (380, "GPIO25"), (420, "GND")]:
    o.pin(760, y, l, "l")
for y, l in [(195, "3V3"), (225, "GPIO21"), (250, "GPIO22"), (370, "GPIO4")]:
    o.pin(960, y, l, "r")
o.pin(860, 450, "USB", "b")
o.wire([(760, 420), (735, 420)], "wg"); o.gnd(735, 420, 14)
# phone
o.box(790, 40, 160, 58, "Android phone", "SMS gateway (SMSGate)", kind="box opt")
o.wire([(860, 170), (860, 98)], "wu", dash=True); o.txt(868, 140, "Wi-Fi hotspot", "wl sm")
# sensors
o.box(1040, 170, 150, 125, "LCD 20×2", "I²C · 0x27", tx=1100, ty=200)
for y, l in [(195, "VCC"), (225, "SDA"), (250, "SCL"), (275, "GND")]:
    o.pin(1040, y, l, "l")
o.box(1040, 320, 150, 95, "DHT22 · s1", "AM2302, the probe", tx=1110, ty=350)
for y, l in [(345, "VCC"), (370, "DATA"), (395, "GND")]:
    o.pin(1040, y, l, "l")
o.wire([(960, 195), (1040, 195)], "wk")
o.wire([(1000, 195), (1000, 345), (1040, 345)], "wk"); o.dot(1000, 195, "wk")
o.wire([(960, 225), (1040, 225)], "wsd", hops=[(1000, 225)])
o.wire([(960, 250), (1040, 250)], "wy", hops=[(1000, 250)])
o.wire([(960, 370), (1040, 370)], "wgr"); o.txt(968, 386, "10 kΩ → 3V3", "wl sm")
o.wire([(1040, 275), (1022, 275)], "wg"); o.gnd(1022, 275, 10)
o.wire([(1040, 395), (1022, 395)], "wg"); o.gnd(1022, 395, 10)
o.txt(968, 186, "3V3 only", "wl pink")
# Pi
o.wire([(860, 450), (860, 530), (980, 530)], "wu thick")
o.txt(868, 522, "USB data cable · 115200", "wl sm")
o.box(980, 480, 210, 100, "Raspberry Pi 4B 8 GB", "agent, MQTT broker, API,|cloud bridge, camera stream", tx=1000, ty=505, kind="box mcu")
o.box(1000, 625, 170, 52, "Power bank", "USB-C PD, 5 V / 3 A", tx=1085, ty=645, anchor="middle")
o.wire([(1085, 625), (1085, 580)], "wu thick")
o.txt(1093, 607, "own 5 V, never joined to the buck", "wl sm")
o.box(1225, 495, 100, 70, "Camera", "USB UVC|or CSI", tx=1275, ty=520, anchor="middle", kind="box opt")
o.wire([(1225, 530), (1190, 530)], "wu thick")
# ground legend
o.gnd(60, 625, 0); o.txt(80, 638, "every ground symbol is one wire to the common GND block (Wago 221), taken from the BMS P−, never B−", "wl")
overview = o.render()

# ---------------------------------------------------------------- bench scenes
import sys
sys.path.insert(0, str(HERE))
import wiring_scenes as ws

scenes = {
    "{{POWER}}": ws.power_scene(),
    "{{SIGNAL}}": ws.signal_scene(None, "Complete signal board: ESP32-DevKitC, the mini breadboard with every resistor, "
                                  "the transistor and the capacitor in its exact holes, the DHT22, the LCD, the fan and "
                                  "the two Wago blocks."),
    "{{SENSORS}}": ws.signal_scene({"sensors"}, "Probe and screen: DHT22 and LCD take 3V3 from breadboard row 2 "
                                   "(C2 and D2), their grounds from the two GND pins on the ESP32's right header; DHT22 out "
                                   "to GPIO4, LCD SDA to GPIO21, SCL to GPIO22."),
    "{{FAN}}": ws.signal_scene({"fan"}, "Fan stage on the breadboard: R1 1 kilo-ohm B12 to B14, R2 10 kilo-ohm D10 to D14, "
                               "the NPN in C13, C14, C15, R3 10 kilo-ohm B2 to B6; fan pin 3 to D6, pin 4 to E13."),
    "{{BATT}}": ws.signal_scene({"divider"}, "Pack voltage divider on the left half: R4 47 kilo-ohm G4 to G8, R5 10 "
                                "kilo-ohm H4 to H6, C1 100 nF I4 to I6; 12 V into J8, ground into J6, GPIO39 from F4."),
    "{{PI}}": ws.pi_scene(),
}

# ---------------------------------------------------------------- the status screen, 20 x 2 characters
LCD_PAGES = [
    ("1 · climate", "T 31.2C  RH 62%  D07", "Set 32.0C  AUTO", False),
    ("2 · fan", "Fan 45%   no tach", "Min 20%", False),
    ("3 · battery and SMS", "Batt 11.8V   ok", "SMS ok  sent 3m", False),
    ("4 · link", "Pi link ok", "Alarms: none", False),
    ("alarm · heat_emergency", "!! heat_emergency", "T 37.4C   Fan 100%", True),
    ("alarm · battery_low", "!! battery_low", "Batt 11.0V  SMS on", True),
]


def lcd_card(cap, l1, l2, alarm):
    rows = []
    for line in (l1, l2):
        assert len(line) <= 20, line
        cells = "".join(f"<span>{'&nbsp;' if ch == ' ' else ch}</span>" for ch in line.ljust(20))
        rows.append(f'<div class="lcd-row">{cells}</div>')
    glass = "lcd-glass alarm" if alarm else "lcd-glass"
    return (f'<div class="lcd-card"><div class="lcd"><div class="{glass}" role="img" '
            f'aria-label="{l1.strip()} / {l2.strip()}">{"".join(rows)}</div></div>'
            f'<span class="cap">{cap}</span></div>')


scenes["{{LCD_PAGES}}"] = "".join(lcd_card(*p) for p in LCD_PAGES)

tpl = (HERE / "wiring_page_template.html").read_text(encoding="utf-8")
html = tpl.replace("{{OVERVIEW}}", overview)
for key, svg in scenes.items():
    html = html.replace(key, svg)
assert "{{" not in html, "a placeholder was left in the template"
if len(sys.argv) > 1:   # the page alone, without <html>/<head>, for publishing as an artifact
    Path(sys.argv[1]).write_text(html, encoding="utf-8")
HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>body{margin:0}img{max-width:100%}</style>
</head>
<body>
"""
html = HEAD + html + "\n</body>\n</html>\n"
(HERE / "pilot_wiring.html").write_text(html, encoding="utf-8")
print("wrote", HERE / "pilot_wiring.html")
