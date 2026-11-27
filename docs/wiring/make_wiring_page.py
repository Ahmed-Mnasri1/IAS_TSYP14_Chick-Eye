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
      "the battery divider and the buck converter; the buck's 5 V feeds the ESP32; the ESP32 reads the SHT31 and DHT22 "
      "on 3V3, drives the fan through an NPN, reads the tachometer and pack voltage, and talks to the Raspberry Pi over USB.")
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
o.box(250, 410, 150, 130, "Fan 12 V PWM", "4-pin, 80/92 mm", tx=260, ty=500)
o.pin(400, 440, "2 · +12V", "r"); o.pin(400, 470, "3 · TACH", "r"); o.pin(400, 515, "4 · PWM", "r")
o.pin(325, 540, "1 · GND", "b"); o.gnd(325, 540, 14)
# NPN
o.box(500, 495, 110, 60, "NPN", "BC547 / 2N2222", tx=555, ty=518, anchor="middle")
o.wire([(400, 515), (500, 515)], "wp"); o.txt(410, 507, "collector", "wl sm")
o.wire([(760, 380), (700, 380), (700, 515), (610, 515)], "wp")
o.txt(616, 507, "base", "wl sm")
o.gnd(555, 555, 12)
o.txt(708, 455, "1 kΩ in series", "wl sm"); o.txt(708, 470, "10 kΩ base → 3V3", "wl sm")
# tach
o.wire([(400, 470), (660, 470), (660, 330), (760, 330)], "wy")
o.txt(470, 462, "10 kΩ pull-up to 3V3", "wl sm")
# ESP32
o.box(760, 170, 200, 280, "ESP32-DevKitC V4", "safety controller", tx=860, ty=290, anchor="middle", kind="box mcu")
for y, l in [(200, "5V"), (250, "GPIO39"), (330, "GPIO34"), (380, "GPIO25"), (420, "GND")]:
    o.pin(760, y, l, "l")
for y, l in [(195, "3V3"), (225, "GPIO21"), (250, "GPIO22"), (370, "GPIO4")]:
    o.pin(960, y, l, "r")
o.pin(860, 450, "USB", "b")
o.wire([(760, 420), (735, 420)], "wg"); o.gnd(735, 420, 14)
# phone
o.box(790, 40, 160, 58, "Android phone", "SMS gateway (SMSGate)", kind="box opt")
o.wire([(860, 170), (860, 98)], "wu", dash=True); o.txt(868, 140, "Wi-Fi hotspot", "wl sm")
# sensors
o.box(1040, 170, 150, 125, "SHT31 · s1", "I²C 0x44|ADR → GND", tx=1110, ty=200)
for y, l in [(195, "VIN"), (225, "SDA"), (250, "SCL"), (275, "GND")]:
    o.pin(1040, y, l, "l")
o.box(1040, 320, 150, 95, "DHT22 · s2", "AM2302", tx=1110, ty=350)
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

# ---------------------------------------------------------------- power
p = S(1000, 400, "Power branch: three cells in series into the BMS balance pads; P+ through the 3 A fuse to the 12 V bus "
      "and the buck; P− to the common ground block that every ground wire returns to; the charger on P+ and P−.")
for i, (y, n) in enumerate([(40, 3), (120, 2), (200, 1)]):
    p.add(f'<rect class="cell" x="60" y="{y}" width="100" height="50" rx="8"/>')
    p.txt(110, y + 30, f"18650 #{n}", "t", "middle")
    p.txt(150, y + 14, "+", "pl strong", "middle"); p.txt(150, y + 45, "−", "pl strong", "middle")
p.wire([(110, 90), (110, 120)], "wt"); p.dot(110, 105, "wt")
p.wire([(110, 170), (110, 200)], "wt"); p.dot(110, 185, "wt")
p.wire([(110, 105), (300, 105)], "wt"); p.wire([(110, 185), (300, 185)], "wt")
p.wire([(110, 40), (110, 22), (240, 22), (240, 50), (300, 50)], "wr")
p.wire([(110, 250), (110, 268), (240, 268), (240, 255), (300, 255)], "wg")
p.txt(60, 300, "same model, same batch,", "wl sm"); p.txt(60, 314, "same charge before assembly", "wl sm")
p.box(300, 30, 150, 245, "BMS 3S", "with balancing|10 A or more", tx=375, ty=140, anchor="middle")
for y, l in [(50, "B+"), (105, "B2"), (185, "B1"), (255, "B−")]:
    p.pin(300, y, l, "l")
p.pin(450, 80, "P+", "r"); p.pin(450, 225, "P−", "r")
p.box(500, 64, 90, 32, "Fuse 3 A", tx=545, ty=85, anchor="middle")
p.wire([(450, 80), (500, 80)], "wr"); p.wire([(590, 80), (700, 80)], "wr")
p.dot(480, 80, "wr"); p.dot(640, 80, "wr")
p.wire([(640, 80), (640, 150)], "wr"); p.txt(648, 146, "12 V bus → fan pin 2,", "wl red"); p.txt(648, 160, "pack sense 47 kΩ", "wl red")
p.box(700, 50, 170, 90, "Buck 12 → 5 V", "turn the screw to 5.0 V|with nothing connected")
p.pin(700, 80, "IN+", "l"); p.pin(870, 80, "OUT+", "r"); p.pin(870, 115, "OUT−", "r")
p.wire([(870, 80), (905, 80)], "wo"); p.txt(910, 84, "→ ESP32 5V", "wl org")
p.wire([(870, 115), (905, 115)], "wg"); p.txt(910, 119, "→ GND block", "wl")
p.box(540, 200, 150, 50, "Common GND", "Wago 221, 5-way", tx=555, ty=220)
p.wire([(450, 225), (540, 225)], "wg", hops=[(480, 225)]); p.dot(515, 225, "wg")
p.wire([(690, 225), (712, 225)], "wg")
p.wire([(712, 190), (712, 320)], "wg")
for i, l in enumerate(["buck IN− and OUT−", "fan pin 1", "ESP32 GND (sensors return here)",
                       "pack sense 10 kΩ + 100 nF", "NPN emitter", "Pi ground: not needed (USB carries it)"]):
    y = 190 + i * 26
    p.wire([(712, y), (740, y)], "wg"); p.dot(712, y, "wg")
    p.txt(746, y + 4, l, "wl")
p.box(430, 320, 200, 55, "Charger 3S 12.6 V CC/CV", "1–2 A · never a lead-acid charger", tx=440, ty=340, kind="box opt")
p.wire([(480, 80), (480, 320)], "wr", dash=True); p.wire([(515, 225), (515, 320)], "wg", dash=True)
p.txt(305, 296, "never take ground from B−", "wl red")
power = p.render()

# ---------------------------------------------------------------- sensors
s = S(820, 380, "Sensor branch: SHT31 on I2C (SDA GPIO21, SCL GPIO22) and DHT22 data on GPIO4 with a 10 kilo-ohm pull-up, "
      "both powered from the ESP32 3V3 pin, never 5 V.")
s.box(40, 40, 180, 300, "ESP32", "DevKitC V4", tx=60, ty=200, kind="box mcu")
for y, l in [(70, "3V3"), (100, "GPIO21"), (130, "GPIO22"), (280, "GPIO4"), (320, "GND")]:
    s.pin(220, y, l, "r")
s.box(560, 40, 220, 170, "SHT31 module (GY-SHT31-D)", "s1, control probe at chick level|address 0x44", tx=640, ty=70)
for y, l in [(70, "VIN"), (100, "SDA"), (130, "SCL"), (160, "GND"), (190, "ADR")]:
    s.pin(560, y, l, "l")
s.box(560, 230, 220, 100, "DHT22 / AM2302", "s2, second probe|fused with s1", tx=640, ty=260)
for y, l in [(250, "VCC"), (280, "DATA"), (310, "GND")]:
    s.pin(560, y, l, "l")
s.wire([(220, 70), (560, 70)], "wk")
s.wire([(440, 70), (440, 250), (560, 250)], "wk"); s.dot(440, 70, "wk")
s.wire([(220, 100), (560, 100)], "wsd", hops=[(440, 100)])
s.wire([(220, 130), (560, 130)], "wy", hops=[(440, 130)])
s.wire([(220, 280), (560, 280)], "wgr")
s.wire([(500, 250), (500, 280)], "wk"); s.dot(500, 250, "wk"); s.dot(500, 280, "wgr")
s.res(500, 265, True, "10 kΩ", lx=470, ly=244, anchor="end")
s.txt(470, 230, "often already on the module", "wl sm", "end")
s.wire([(560, 160), (530, 160), (530, 205)], "wg"); s.wire([(560, 190), (530, 190)], "wg"); s.dot(530, 190, "wg")
s.gnd(530, 205, 6)
s.wire([(560, 310), (530, 310)], "wg"); s.gnd(530, 310, 10)
s.wire([(220, 320), (250, 320)], "wg"); s.gnd(250, 320, 10)
s.txt(232, 62, "3V3 rail (pink): never the 5 V pin", "wl pink")
s.txt(232, 94, "SDA", "wl blue"); s.txt(232, 124, "SCL", "wl amber"); s.txt(232, 274, "DATA", "wl green")
s.txt(232, 168, "I²C 100 kHz · cable 1 m at most", "wl sm")
sensors = s.render()

# ---------------------------------------------------------------- fan
f = S(880, 360, "Fan branch: GPIO25 drives an NPN transistor through 1 kilo-ohm, with 10 kilo-ohm from base to 3V3; "
      "the collector pulls the fan PWM pin to ground. The fan takes 12 V after the fuse. The tachometer goes to GPIO34 with "
      "a 10 kilo-ohm pull-up to 3V3.")
f.box(40, 60, 170, 260, "ESP32", "DevKitC V4", tx=60, ty=230, kind="box mcu")
for y, l in [(90, "3V3"), (180, "GPIO25"), (270, "GPIO34"), (300, "GND")]:
    f.pin(210, y, l, "r")
f.wire([(210, 90), (540, 90)], "wk"); f.txt(222, 82, "3V3", "wl pink")
f.wire([(210, 180), (380, 180)], "wp"); f.res(285, 180, False, "1 kΩ")
f.wire([(345, 90), (345, 180)], "wk"); f.dot(345, 90, "wk"); f.dot(345, 180, "wp")
f.res(345, 128, True, "10 kΩ", lx=330, ly=124, anchor="end")
f.box(380, 150, 100, 60, "NPN", "BC547 / 2N2222", tx=440, ty=172, anchor="middle")
f.pin(380, 180, "B", "l"); f.pin(430, 150, "C", "t"); f.pin(430, 210, "E", "b")
f.gnd(430, 210, 12)
f.wire([(430, 150), (430, 130), (680, 130)], "wp", hops=[(520, 130), (620, 130)])
f.txt(440, 122, "pulls PWM to GND", "wl sm")
f.wire([(540, 90), (520, 90), (520, 270)], "wk")
f.res(520, 205, True, "10 kΩ", lx=532, ly=209)
f.wire([(680, 240), (560, 240), (560, 270), (210, 270)], "wy"); f.dot(520, 270, "wy")
f.txt(222, 264, "TACH", "wl amber")
f.wire([(620, 25), (620, 170), (680, 170)], "wr"); f.txt(628, 30, "+12 V after the 3 A fuse", "wl red")
f.box(680, 70, 160, 230, "Fan 12 V PWM", "identify wires by|connector position,|not colour", tx=700, ty=210, kind="box")
for y, l in [(130, "4 · PWM"), (170, "2 · +12V"), (240, "3 · TACH"), (280, "1 · GND")]:
    f.pin(680, y, l, "l")
f.wire([(680, 280), (650, 280)], "wg"); f.gnd(650, 280, 10)
f.wire([(210, 300), (240, 300)], "wg"); f.gnd(240, 300, 10)
f.txt(40, 345, "25 kHz PWM, inverted logic: the firmware writes 100 − duty (SPG_HW_FAN_PWM_INVERTED=1)", "wl sm")
fan = f.render()

# ---------------------------------------------------------------- battery sense
b = S(760, 330, "Pack voltage branch: 47 kilo-ohm from P+ after the fuse to GPIO39, 10 kilo-ohm and 100 nF from GPIO39 to ground. "
      "12.6 V full gives 2.21 V at the pin.")
b.wire([(60, 50), (300, 50), (300, 95)], "wr"); b.txt(60, 40, "P+ after the 3 A fuse (12 V bus)", "wl red")
b.res(300, 110, True, "47 kΩ", lx=315, ly=114)
b.wire([(300, 125), (300, 195)], "wb"); b.dot(300, 160, "wb")
b.res(300, 210, True, "10 kΩ", lx=262, ly=214, anchor="end")
b.wire([(300, 225), (300, 260)], "wg"); b.gnd(300, 260, 8)
b.wire([(300, 160), (380, 160), (380, 200)], "wb"); b.dot(380, 160, "wb")
b.add('<path class="w wb" d="M 366 200 L 394 200 M 366 210 L 394 210"/>')
b.txt(400, 209, "100 nF", "pl strong")
b.wire([(380, 210), (380, 260), (300, 260)], "wg"); b.dot(300, 260, "wg")
b.wire([(380, 160), (540, 160)], "wb")
b.box(540, 120, 170, 80, "ESP32", "ADC1 input", tx=600, ty=150, kind="box mcu")
b.pin(540, 160, "GPIO39", "l")
b.txt(408, 150, "midpoint", "wl sm")
b.txt(60, 300, "Before connecting GPIO39, measure the midpoint: ≈ 2.2 V with a full pack, never above 2.6 V.", "wl")
b.box(470, 230, 250, 72, "What the firmware does", "11.1 V → battery_low|10.5 V → battery_critical + SMS|under 6 V → power_loss", tx=482, ty=250, kind="box opt")
batt = b.render()

# ---------------------------------------------------------------- Pi
q = S(900, 330, "Raspberry Pi branch: its own USB-C power bank, a 5 V case fan on header pins 4 and 6, the camera, "
      "and a USB data cable to the ESP32 micro-USB port.")
q.box(40, 40, 180, 70, "Power bank", "USB-C PD 5 V / 3 A|20,000 mAh, recharge daily")
q.box(320, 40, 260, 200, "Raspberry Pi 4B 8 GB", "Mosquitto, edge agent, API,|Firebase bridge, vision (D4)", tx=340, ty=150, kind="box mcu")
q.pin(320, 75, "USB-C", "l"); q.pin(580, 75, "pin 4 · 5V", "r"); q.pin(580, 105, "pin 6 · GND", "r")
q.pin(450, 240, "USB-A", "b"); q.pin(320, 205, "USB / CSI", "l")
q.wire([(220, 75), (320, 75)], "wu thick"); q.txt(228, 67, "USB-C", "wl sm")
q.box(680, 50, 160, 70, "Case fan 5 V", "on the Pi, keep it outside|the heated box", tx=690, ty=70, kind="box")
q.wire([(580, 75), (680, 75)], "wr"); q.wire([(580, 105), (680, 105)], "wg")
q.txt(600, 140, "pin 1 (3.3 V) instead of pin 4 = quieter", "wl sm")
q.box(40, 170, 180, 70, "Camera", "USB UVC or CSI ribbon|≈ 50 cm", kind="box opt")
q.wire([(220, 205), (320, 205)], "wu thick")
q.box(620, 220, 220, 80, "ESP32-DevKitC V4", "micro-USB · /dev/ttyUSB0|115200 8N1", tx=640, ty=245, kind="box mcu")
q.wire([(450, 240), (450, 270), (620, 270)], "wu thick"); q.txt(460, 262, "USB data cable", "wl sm")
q.txt(40, 300, "The Pi keeps its own supply. Check vcgencmd get_throttled = 0x0 and vcgencmd measure_temp under 70 °C.", "wl")
pi = q.render()

tpl = (HERE / "wiring_page_template.html").read_text(encoding="utf-8")
html = (tpl.replace("{{OVERVIEW}}", overview).replace("{{POWER}}", power).replace("{{SENSORS}}", sensors)
        .replace("{{FAN}}", fan).replace("{{BATT}}", batt).replace("{{PI}}", pi))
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
