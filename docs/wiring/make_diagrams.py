"""Draws the wiring diagrams of docs/wiring/guide.md as SVG and PNG.

    pip install matplotlib
    python docs/wiring/make_diagrams.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

OUT = Path(__file__).parent

RED, ORANGE, PINK, BROWN, BLACK = "#d11f1f", "#f07c00", "#e0559f", "#8a5a2b", "#1a1a1a"
BLUE, YELLOW, GREEN, PURPLE, GREY = "#1668c7", "#e3b505", "#1e9e3e", "#7a3fb5", "#7d7d7d"
MAINS_FILL, MAINS_EDGE = "#fde4e1", "#c62222"
PART_FILL, PART_EDGE, TEXT = "#eef3f6", "#44525c", "#16202a"
ESP_FILL, PSU_FILL, NOTE_FILL = "#dcefe9", "#fff3d9", "#fff9e6"
POWER = 3.4


class Sheet:
    def __init__(self, name: str, title: str, w: float = 140, h: float = 90):
        self.name, self.w, self.h = name, w, h
        self.fig, self.ax = plt.subplots(figsize=(w / 10, h / 10))
        self.ax.set_xlim(0, w)
        self.ax.set_ylim(0, h)
        self.ax.axis("off")
        self.fig.subplots_adjust(0, 0, 1, 1)
        self.ax.text(w / 2, h - 2.2, title, ha="center", va="top", fontsize=15, fontweight="bold", color=TEXT)

    def zone(self, x, y, w, h, label):
        self.ax.add_patch(Rectangle((x, y), w, h, fc=MAINS_FILL, ec=MAINS_EDGE, lw=2, ls="--", zorder=0))
        self.ax.text(x + w / 2, y + h - 1, label, ha="center", va="top", fontsize=10.5, fontweight="bold", color=MAINS_EDGE, zorder=1)

    def part(self, x, y, w, h, title, sub=None, fill=PART_FILL):
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.1", fc=fill, ec=PART_EDGE, lw=1.6, zorder=3))
        self.ax.text(x + w / 2, y + h - 1.1, title, ha="center", va="top", fontsize=10.5, fontweight="bold", color=TEXT, zorder=5)
        if sub:
            self.ax.text(x + w / 2, y + h - 3.7, sub, ha="center", va="top", fontsize=8.2, color=TEXT, zorder=5)

    def pin(self, x, y, label, side):
        """A pin on the edge of a part. side says where the label sits: l, r, u or d of the point."""
        self.ax.plot([x], [y], marker="s", ms=5.5, color=PART_EDGE, zorder=6)
        dx, dy, ha, va = {"l": (-1, 0, "right", "center"), "r": (1, 0, "left", "center"),
                          "u": (0, 1, "center", "bottom"), "d": (0, -1, "center", "top")}[side]
        if label:
            self.ax.text(x + dx, y + dy, label, ha=ha, va=va, fontsize=8.8, color=TEXT, zorder=6, fontweight="semibold")
        return x, y

    def wire(self, pts, color, label=None, at=0, lw=2.6, frac=0.5):
        xs, ys = zip(*pts)
        if color == YELLOW:
            self.ax.plot(xs, ys, color="#6b5600", lw=lw + 1.3, zorder=2, solid_capstyle="round", solid_joinstyle="round")
        self.ax.plot(xs, ys, color=color, lw=lw, zorder=2, solid_capstyle="round", solid_joinstyle="round")
        if label:
            (x1, y1), (x2, y2) = pts[at], pts[at + 1]
            self.tag(x1 + (x2 - x1) * frac, y1 + (y2 - y1) * frac, label, "#8f7200" if color == YELLOW else color)

    def tag(self, x, y, text, color=TEXT, size=8.4):
        self.ax.text(x, y, text, ha="center", va="center", fontsize=size, color=color, fontweight="bold", zorder=7,
                     bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.95))

    def dot(self, x, y, color):
        self.ax.plot([x], [y], marker="o", ms=7, color=color, zorder=4)

    def resistor(self, x, y, value):
        """A vertical resistor centred on (x, y), drawn over the wire that passes through it."""
        self.ax.add_patch(Rectangle((x - 1.2, y - 3.75), 2.4, 7.5, fc="white", ec=TEXT, lw=1.5, zorder=5))
        self.ax.text(x + 2.2, y, value, ha="left", va="center", fontsize=8.6, fontweight="bold", color=TEXT, zorder=6)

    def note(self, x, y, w, h, lines, size=9.0):
        self.ax.add_patch(Rectangle((x, y), w, h, fc=NOTE_FILL, ec="#c9a227", lw=1.2, zorder=3))
        self.ax.text(x + 1.2, y + h - 1.1, "\n".join(lines), ha="left", va="top", fontsize=size, color=TEXT, zorder=5, linespacing=1.35)

    def legend(self, x, y, items, step=20):
        for i, (color, text) in enumerate(items):
            cx = x + i * step
            self.wire([(cx, y), (cx + 4, y)], color, lw=3)
            self.ax.text(cx + 5, y, text, ha="left", va="center", fontsize=8.6, color=TEXT)

    def save(self):
        self.fig.savefig(OUT / f"{self.name}.svg", facecolor="white")
        self.fig.savefig(OUT / f"{self.name}.png", dpi=170, facecolor="white")
        plt.close(self.fig)


def overview():
    s = Sheet("01_vue_ensemble", "Vue d'ensemble du système")
    s.zone(3, 8, 18, 74, "230 V")
    s.part(5, 58, 14, 14, "Secteur", "L, N, terre", fill="#ffffff")
    s.wire([(19, 65), (30, 65), (30, 76), (34, 76)], BROWN, lw=POWER)
    s.wire([(19, 63), (27, 63), (27, 46), (34, 46)], BROWN, lw=POWER)
    s.wire([(19, 61), (24, 61), (24, 14), (34, 14)], BROWN, lw=POWER)
    s.part(34, 70, 17, 12, "LRS-35-12", "230 V > 12 V", fill=PSU_FILL)
    s.part(34, 40, 17, 12, "Module PC817", "détection 230 V", fill=PSU_FILL)
    s.part(34, 8, 17, 12, "Alim. Pi 15 W", "USB-C 5,1 V", fill=PSU_FILL)

    s.wire([(51, 76), (58, 76)], RED, "12 V", lw=POWER)
    s.part(58, 72, 10, 8, "Fusible", "2 A")
    s.wire([(68, 76), (118, 76)], RED, "+12 V protégé", frac=0.72, lw=POWER)
    s.wire([(72, 76), (72, 66)], RED, lw=POWER)
    s.dot(72, 76, RED)
    s.part(64, 56, 16, 10, "Buck", "12 V > 5,0 V")
    s.wire([(80, 61), (87, 61)], ORANGE, "5 V", lw=POWER)
    s.part(87, 56, 16, 10, "TP4056 + DW01", "charge, protection")
    s.wire([(95, 56), (95, 52)], BROWN, lw=POWER)
    s.part(87, 42, 16, 10, "2 × 18650", "en parallèle")
    s.part(64, 42, 16, 9, "MT3608", "réglé à 5,0 V")
    s.wire([(87, 58), (83.5, 58), (83.5, 46.5), (80, 46.5)], BROWN, "VBAT", at=1, lw=POWER)
    s.wire([(103, 61), (112, 61), (112, 37), (118, 37)], BROWN, "VBAT 3,7 à 4,2 V", at=1, frac=0.5, lw=POWER)
    s.wire([(72, 42), (72, 36)], ORANGE, "5 V", lw=POWER)

    s.part(58, 10, 26, 26, "ESP32-DevKitC-32E", "boucle de sécurité", fill=ESP_FILL)
    s.wire([(51, 46), (54, 46), (54, 30), (58, 30)], PURPLE, "GPIO33", at=1)
    s.part(34, 22, 17, 13, "Raspberry Pi 4", "agent, MQTT, cloud", fill=ESP_FILL)
    s.wire([(42.5, 20), (42.5, 22)], ORANGE, lw=POWER)
    s.wire([(51, 26), (55, 26), (55, 18), (58, 18)], BLACK, "USB", at=1, lw=4.5)

    s.part(118, 70, 19, 12, "Relais", "CH1, contact NO")
    s.part(118, 50, 19, 13, "Ventilateur 12 V", "4 fils, PWM + tachy")
    s.wire([(127.5, 70), (127.5, 63)], RED, "NO", lw=POWER)
    s.wire([(84, 32), (108, 32), (108, 73), (118, 73)], GREEN, "GPIO26", at=1, frac=0.8)
    s.wire([(84, 29), (105, 29), (105, 58), (118, 58)], BLUE, "PWM GPIO25", at=1, frac=0.25)
    s.wire([(84, 26), (115, 26), (115, 54), (118, 54)], YELLOW, "TACH GPIO34", at=1, frac=0.14)

    s.part(118, 26, 19, 14, "Module GSM", "SIM800L ou A7670\n+ 1000 µF")
    s.wire([(84, 20), (112, 20), (112, 30), (118, 30)], BLUE, "UART2 GPIO16, 17, RST 18", frac=0.45)

    s.part(88, 3, 22, 11, "SHT31 × 2", "I²C 0x44 et 0x45\nGPIO21, GPIO22")
    s.part(113, 3, 24, 11, "DS18B20", "1-Wire, référence")
    s.wire([(84, 11), (88, 11)], BLUE)
    s.wire([(84, 16), (125, 16), (125, 14)], YELLOW, "GPIO13", frac=0.75)
    s.note(3, 1.2, 80, 5.2, ["Tous les GND sont reliés entre eux (voir le schéma d'alimentation). La batterie secourt",
                             "seulement l'ESP32 et le GSM : le ventilateur et le Pi s'arrêtent pendant une coupure."], size=8.6)
    s.save()


def power():
    s = Sheet("02_alimentation", "Alimentation : 12 V, 5 V, batterie et masse commune")
    s.zone(3, 44, 29, 39, "230 V : personne qualifiée")
    s.part(5, 58, 9, 18, "Arrivée", fill="#ffffff")
    s.part(16, 58, 14, 18, "LRS-35-12", fill=PSU_FILL)
    a = s.pin(16, 71, "L", "r")
    b = s.pin(16, 67, "N", "r")
    c = s.pin(16, 63, "PE", "r")
    s.wire([(14, 71), a], BROWN, lw=POWER)
    s.wire([(14, 67), b], BLUE, lw=POWER)
    s.wire([(14, 63), c], GREEN, lw=POWER)
    vp = s.pin(30, 71, "V+", "l")
    vm = s.pin(30, 63, "V−", "l")
    s.ax.text(17.5, 51, "Régler la sortie à 12,0 V\nau potentiomètre V.ADJ", ha="center", va="center", fontsize=8.6, color=MAINS_EDGE)

    s.wire([vp, (34.5, 71), (34.5, 81), (36.5, 81)], RED, lw=POWER)
    s.tag(34.5, 85.5, "+12 V", RED)
    s.part(36.5, 77, 10, 8, "Fusible", "2 A")
    s.wire([(46.5, 81), (120, 81)], RED, "+12 V protégé (après le fusible)", frac=0.78, lw=POWER)
    s.part(120, 76, 17, 9, "Relais COM", "vers le ventilateur")

    s.part(50, 48, 17, 18, "Buck 12 V > 5 V", "LM2596 ou MP1584")
    ip = s.pin(50, 56, "IN+", "r")
    s.wire([(48.5, 81), (48.5, 56), ip], RED, lw=POWER)
    s.dot(48.5, 81, RED)
    im = s.pin(53, 48, "IN−", "u")
    bo = s.pin(67, 56, "OUT+", "l")
    bg = s.pin(64, 48, "OUT−", "u")
    s.part(79, 48, 20, 18, "TP4056 + DW01", "charge 18650")
    ti = s.pin(79, 56, "IN+", "r")
    tm = s.pin(82, 48, "IN−", "u")
    top = s.pin(99, 56, "OUT+", "l")
    tom = s.pin(96, 48, "OUT−", "u")
    s.wire([bo, ti], ORANGE, "5,0 V", lw=POWER)

    s.part(72, 69, 28, 9, "2 × 18650 en parallèle")
    b1 = s.pin(83, 69, "B+", "u")
    b2 = s.pin(92, 69, "B−", "u")
    s.wire([(83, 66), b1], BROWN, lw=POWER)
    s.wire([(92, 66), b2], BLACK, lw=POWER)
    s.pin(83, 66, "", "u")
    s.pin(92, 66, "", "u")
    s.tag(111, 72.5, "B− n'est PAS la masse commune", RED, 8.2)

    s.wire([top, (112, 56)], BROWN, lw=POWER)
    s.tag(106.5, 59.5, "VBAT", BROWN)
    s.dot(105, 56, BROWN)
    s.dot(108, 56, BROWN)
    s.part(112, 48, 25, 18, "Module GSM", "alimentation à part,\n2 A en pointe")
    s.pin(112, 56, "VBAT", "r")
    s.part(120, 34, 17, 8, "1000 µF", "(+) sur VBAT")
    s.wire([(108, 56), (108, 38), (120, 38)], BROWN, lw=POWER)
    s.wire([(128.5, 34), (128.5, 22)], BLACK, lw=POWER)
    s.tag(128.5, 28, "(−)", BLACK)

    s.part(66, 28, 20, 14, "MT3608", "réglé à 5,0 V")
    mi = s.pin(86, 33, "IN+", "l")
    mo = s.pin(66, 33, "OUT+", "r")
    mg = s.pin(76, 28, "GND", "u")
    s.wire([(105, 56), (105, 33), mi], BROWN, at=1, lw=POWER)

    s.part(36, 28, 18, 14, "ESP32 DevKitC", fill=ESP_FILL)
    ev = s.pin(54, 33, "5V", "l")
    eg = s.pin(36, 33, "GND", "r")
    s.wire([mo, ev], ORANGE, "5,0 V", frac=0.72, lw=POWER)
    s.part(36, 14, 18, 11, "Relais", fill=PART_FILL)
    rv = s.pin(54, 21, "VCC", "l")
    rg = s.pin(54, 17, "GND", "l")
    s.wire([(60, 33), (60, 21), rv], ORANGE, lw=POWER)
    s.dot(60, 33, ORANGE)

    gy = 9
    s.wire([(5, gy), (136, gy)], BLACK, "MASSE COMMUNE (bornier Wago)", frac=0.25, lw=5)
    s.wire([vm, (33, 63), (33, gy)], BLACK, lw=POWER)
    s.wire([eg, (33, 33)], BLACK, lw=POWER)
    s.dot(33, 33, BLACK)
    s.wire([im, (53, 45), (58, 45), (58, gy)], BLACK, lw=POWER)
    s.wire([bg, (64, 45), (58, 45)], BLACK, lw=POWER)
    s.dot(58, 45, BLACK)
    s.wire([rg, (57, 17), (57, gy)], BLACK, lw=POWER)
    s.wire([mg, (76, gy)], BLACK, lw=POWER)
    s.wire([tom, (96, gy)], BLACK, lw=POWER)
    s.wire([tm, (82, 45), (96, 45)], BLACK, lw=POWER)
    s.dot(96, 45, BLACK)
    s.part(100, 13, 15, 9, "Ventilateur", "fil noir")
    s.wire([(107.5, 13), (107.5, gy)], BLACK, lw=POWER)
    s.part(120, 13, 17, 9, "Module GSM", "GND")
    s.wire([(128.5, 13), (128.5, gy)], BLACK, lw=POWER)
    s.dot(33, gy, BLACK)
    s.note(3, 1.3, 134, 5.2, ["Avant de relier quoi que ce soit : régler le buck et le MT3608 à 5,0 V au multimètre (ils sortent souvent une autre tension).",
                              "IN− et OUT− du TP4056 sont reliés sur la carte : vérifie-le en continuité. Prends toujours la masse sur OUT−, jamais sur B−."], size=8.7)
    s.save()


def sht31():
    s = Sheet("03_sht31", "2 × SHT31 sur le bus I²C", h=72)
    s.part(8, 13, 30, 44, "ESP32 DevKitC", fill=ESP_FILL)
    v = s.pin(38, 46, "3V3", "l")
    g = s.pin(38, 40, "GND", "l")
    sda = s.pin(38, 30, "GPIO21 (SDA)", "l")
    scl = s.pin(38, 22, "GPIO22 (SCL)", "l")
    bus = {"v": 80, "g": 74, "d": 68, "c": 62}
    s.wire([v, (bus["v"], 46)], PINK, "3V3", frac=0.3)
    s.wire([g, (bus["g"], 40)], BLACK, "GND", frac=0.3)
    s.wire([sda, (bus["d"], 30)], BLUE, "SDA", frac=0.4)
    s.wire([scl, (bus["c"], 22)], YELLOW, "SCL", frac=0.45)
    for y0, title, sub in [(40, "SHT31 n°1, « s1 »", "adresse 0x44"), (9, "SHT31 n°2, « s2 »", "adresse 0x45")]:
        s.part(100, y0, 32, 22, title, sub)
        rows = [("VIN", 14, PINK, "v"), ("GND", 11, BLACK, "g"), ("SDA", 8, BLUE, "d"), ("SCL", 5, YELLOW, "c")]
        for name, dy, color, key in rows:
            p = s.pin(100, y0 + dy, name, "r")
            s.wire([(bus[key], p[1]), p], color)
            s.dot(bus[key], p[1], color)
        s.pin(100, y0 + 2, "ADR", "r")
    s.wire([(bus["v"], 11), (bus["v"], 54)], PINK)
    s.wire([(bus["g"], 20), (bus["g"], 51)], BLACK)
    s.wire([(bus["d"], 17), (bus["d"], 48)], BLUE)
    s.wire([(bus["c"], 14), (bus["c"], 45)], YELLOW)
    s.dot(bus["v"], 46, PINK)
    s.dot(bus["g"], 40, BLACK)
    s.dot(bus["d"], 30, BLUE)
    s.dot(bus["c"], 22, YELLOW)
    s.wire([(100, 42), (bus["g"], 42)], BLACK, "ADR à GND", frac=0.4, lw=2)
    s.dot(bus["g"], 42, BLACK)
    s.wire([(100, 11), (bus["v"], 11)], PINK, "ADR à VIN (3V3)", frac=0.5, lw=2)
    s.dot(bus["v"], 11, PINK)
    s.note(8, 1.5, 66, 6.5, ["Pas de résistance de tirage à ajouter : elles sont sur le module GY-SHT31-D.",
                             "Longueur maximale du câble : 1 m."], size=9)
    s.legend(8, 64, [(PINK, "3V3"), (BLACK, "GND"), (BLUE, "SDA"), (YELLOW, "SCL")], step=14)
    s.save()


def ds18b20():
    s = Sheet("04_ds18b20", "Sonde de référence DS18B20 (1-Wire)", h=62)
    s.part(8, 8, 30, 38, "ESP32 DevKitC", fill=ESP_FILL)
    v = s.pin(38, 38, "3V3", "l")
    d = s.pin(38, 27, "GPIO13", "l")
    g = s.pin(38, 15, "GND", "l")
    s.part(100, 8, 32, 38, "DS18B20 étanche", "hauteur des poussins")
    pv = s.pin(100, 38, "VCC (fil rouge)", "r")
    pd = s.pin(100, 27, "DATA (fil jaune)", "r")
    pg = s.pin(100, 15, "GND (fil noir)", "r")
    s.wire([v, pv], RED, "3V3", frac=0.17)
    s.wire([d, pd], YELLOW, "DATA", frac=0.17)
    s.wire([g, pg], BLACK, "GND", frac=0.17)
    s.wire([(70, 38), (70, 27)], RED)
    s.dot(70, 38, RED)
    s.dot(70, 27, YELLOW)
    s.ax.add_patch(Rectangle((68.8, 28.8), 2.4, 7.4, fc="white", ec=TEXT, lw=1.5, zorder=5))
    s.ax.text(73, 32.5, "4,7 kΩ", ha="left", va="center", fontsize=9, fontweight="bold", color=TEXT, zorder=6)
    s.note(8, 48.5, 124, 8, ["La résistance de 4,7 kΩ relie DATA au 3V3, une seule fois sur le bus.",
                             "Certaines sondes ont d'autres couleurs (bleu ou blanc pour DATA) : vérifie la fiche fournie.",
                             "Cette sonde sert aux indicateurs seulement : elle ne règle jamais le ventilateur."], size=8.8)
    s.save()


def fan():
    s = Sheet("05_ventilateur", "Ventilateur 12 V à 4 fils et relais sur le 12 V", h=92)
    s.part(6, 10, 30, 56, "ESP32 DevKitC", fill=ESP_FILL)
    v3 = s.pin(36, 56, "3V3", "l")
    v5 = s.pin(36, 49, "5V", "l")
    in1 = s.pin(36, 41, "GPIO26", "l")
    pw = s.pin(36, 31, "GPIO25 (PWM)", "l")
    ta = s.pin(36, 23, "GPIO34 (TACH)", "l")
    g = s.pin(36, 15, "GND", "l")

    s.part(62, 40, 30, 28, "Relais 5 V, canal CH1", "actif à l'état bas")
    rv = s.pin(62, 58, "VCC", "r")
    rin = s.pin(62, 52, "IN1", "r")
    rg = s.pin(62, 46, "GND", "r")
    com = s.pin(92, 61, "COM", "l")
    no = s.pin(92, 52, "NO", "l")
    s.pin(92, 44, "NC : libre", "l")

    s.wire([v5, (48, 49), (48, 58), rv], ORANGE, "5 V (MT3608)", at=1, frac=0.6)
    s.wire([in1, (52, 41), (52, 52), rin], GREEN, "IN1", at=2, frac=0.25)
    s.wire([(138, 61), com], RED, "+12 V, après le fusible 2 A", frac=0.45, lw=POWER)

    s.part(102, 8, 34, 34, "Ventilateur 80 mm", "4 fils, 12 V")
    fr = s.pin(102, 32, "+12 V (rouge)", "r")
    fg = s.pin(102, 27, "GND (noir)", "r")
    fp = s.pin(102, 19, "PWM (bleu)", "r")
    ft = s.pin(102, 13, "TACH (jaune)", "r")
    s.wire([no, (97, 52), (97, 32), fr], RED, "+12 V commuté", at=1, frac=0.72, lw=POWER)
    s.wire([pw, (55, 31), (55, 19), fp], BLUE, "PWM 25 kHz, 3,3 V", at=2, frac=0.55)
    s.wire([ta, (47, 23), (47, 13), ft], YELLOW, "TACH", at=2, frac=0.3)
    s.wire([g, (44, 15), (44, 5), (88, 5), (88, 27), fg], BLACK, "GND commun", at=2, frac=0.4, lw=POWER)
    s.wire([rg, (44, 46), (44, 15)], BLACK)
    s.dot(44, 15, BLACK)
    s.wire([(88, 5), (138, 5)], BLACK, "vers V− du LRS-35-12", frac=0.6, lw=POWER)
    s.dot(88, 5, BLACK)

    s.wire([v3, (59, 56), (59, 13)], PINK)
    s.dot(59, 13, YELLOW)
    s.resistor(59, 27, "10 kΩ")
    s.tag(59, 36, "3V3, jamais le 12 V", PINK)
    s.note(6, 74, 74, 9, ["Identifie les fils par leur place dans le connecteur, pas par la couleur :",
                             "broche 1 GND, 2 +12 V, 3 TACH, 4 PWM. Selon les marques, +12 V peut être jaune et",
                             "TACH vert. Ne mets jamais de 12 V sur GPIO25 ni sur GPIO34."], size=8.8)
    s.save()


def mains():
    s = Sheet("06_detection_secteur", "Détection du secteur 230 V (module optocoupleur)", h=62)
    s.zone(3, 8, 62, 46, "CÔTÉ 230 V : NE JAMAIS TOUCHER")
    s.part(8, 20, 16, 18, "Secteur", "en amont des\nalimentations", fill="#ffffff")
    s.part(42, 14, 46, 34, "Module PC817 230 V", "tout fait, sous boîtier isolé", fill=PSU_FILL)
    s.ax.plot([65, 65], [14, 41], color=MAINS_EDGE, lw=2, ls=":", zorder=5)
    s.ax.text(65, 15, "isolation", ha="center", va="bottom", fontsize=8.2, color=MAINS_EDGE, zorder=6, bbox=dict(fc=PSU_FILL, ec="none", pad=1))
    l = s.pin(42, 34, "L", "r")
    n = s.pin(42, 24, "N", "r")
    s.wire([(24, 34), l], BROWN, "Phase", lw=POWER)
    s.wire([(24, 24), n], BLUE, "Neutre", lw=POWER)
    v = s.pin(88, 36, "VCC", "l")
    o = s.pin(88, 28, "OUT", "l")
    g = s.pin(88, 20, "GND", "l")
    s.part(112, 12, 24, 32, "ESP32", fill=ESP_FILL)
    ev = s.pin(112, 36, "3V3", "r")
    eo = s.pin(112, 28, "GPIO33", "r")
    eg = s.pin(112, 20, "GND", "r")
    s.wire([v, ev], PINK, "3V3")
    s.wire([o, eo], PURPLE, "signal")
    s.wire([g, eg], BLACK, "GND")
    s.ax.text(101, 50, "Côté basse tension : 3,3 V", ha="center", va="center", fontsize=10.5, fontweight="bold", color=GREEN)
    s.note(8, 1.2, 128, 5.3, ["Le câblage du côté 230 V et sa vérification sont faits par une personne qualifiée, secteur coupé.",
                              "Le niveau de OUT dépend du module : le test « mains » montre s'il est stable ou s'il oscille à 50 Hz."], size=8.8)
    s.save()


def gsm():
    s = Sheet("07_gsm", "Module GSM : SIM800L ou A7670", h=92)
    variants = [
        (50, "SIM800L EVB (2G)", "Logique : la carte EVB accepte 3,3 V. Sur un SIM800L nu (2,8 V) :\n10 kΩ en série sur GPIO17 et 20 kΩ de RXD vers GND.", "VCC (3,4 à 4,4 V)", "antenne 2G"),
        (8, "A7670E (4G)", "Selon la carte : VBAT (3,4 à 4,2 V) ou entrée 5 V avec régulateur.\nLis la sérigraphie, et vérifie que l'UART accepte 3,3 V et le rôle de RST.", "VBAT ou VIN", "antenne LTE"),
    ]
    for y0, title, note, vcc, ant in variants:
        s.part(4, y0 + 4, 26, 30, "ESP32", fill=ESP_FILL)
        rx = s.pin(30, y0 + 25, "GPIO16 (RX2)", "l")
        tx = s.pin(30, y0 + 18, "GPIO17 (TX2)", "l")
        rst = s.pin(30, y0 + 11, "GPIO18", "l")
        g = s.pin(30, y0 + 6, "GND", "l")
        s.part(82, y0 + 2, 32, 34, title)
        mv = s.pin(82, y0 + 30, vcc, "r")
        mt = s.pin(82, y0 + 25, "TXD", "r")
        mr = s.pin(82, y0 + 18, "RXD", "r")
        mrs = s.pin(82, y0 + 11, "RST", "r")
        mg = s.pin(82, y0 + 6, "GND", "r")
        s.wire([rx, mt], GREEN, "RX2 reçoit de TXD", frac=0.42)
        s.wire([tx, mr], BLUE, "TX2 envoie vers RXD", frac=0.42)
        s.wire([rst, mrs], GREY, "RST", frac=0.42)
        s.wire([g, mg], BLACK, "GND", lw=POWER, frac=0.28)
        s.part(32, y0 + 26.5, 14, 7, "TP4056 OUT+", "batterie")
        s.wire([(46, y0 + 30), mv], BROWN, "VBAT, 2 A en pointe", lw=POWER, frac=0.33)
        s.part(53, y0 - 0.2, 14, 4.2, "1000 µF")
        s.wire([(72, y0 + 30), (72, y0 + 2), (67, y0 + 2)], BROWN, lw=2.4)
        s.dot(72, y0 + 30, BROWN)
        s.wire([(60, y0 + 4), (60, y0 + 6)], BLACK, lw=2.4)
        s.dot(60, y0 + 6, BLACK)
        s.wire([(114, y0 + 30), (121, y0 + 30), (121, y0 + 36)], GREY, lw=2)
        s.tag(127, y0 + 36.5, ant, GREY)
        s.note(116, y0 + 2, 22, 25, ["SIM : hors tension,", "sans code PIN,", "avec du crédit SMS.", "",
                                     "Antenne vissée", "avant la mise", "sous tension.", "",
                                     "Condensateur :", "(+) sur VBAT,", "(−) sur GND,", "au plus près."], size=8.5)
        s.ax.text(59, y0 - 2.6, note, ha="center", va="center", fontsize=8.5, color=TEXT, linespacing=1.25)
    s.save()


def usb():
    s = Sheet("08_liaison_pi", "Liaison ESP32 ↔ Raspberry Pi par USB", h=69)
    s.part(6, 11, 36, 36, "Raspberry Pi 4", "port USB-A\n/dev/ttyUSB0", fill=ESP_FILL)
    p = s.pin(42, 29, "USB-A", "l")
    s.part(94, 11, 40, 36, "ESP32 DevKitC", "pont USB série CP2102N", fill=ESP_FILL)
    e = s.pin(94, 29, "micro-USB", "r")
    v = s.pin(114, 11, "5V : UPS (MT3608)", "u")
    s.wire([p, e], BLACK, "câble USB normal, 115200 bauds", lw=5)
    s.wire([(114, 7), v], ORANGE, lw=POWER)
    s.part(6, 50, 28, 8, "Alimentation Pi 15 W", "USB-C, secteur", fill=PSU_FILL)
    s.wire([(20, 50), (20, 47)], ORANGE, lw=POWER)
    s.note(38, 50, 98, 8, ["La diode D3 de la DevKitC V4 sépare l'USB de la broche 5V : les deux peuvent rester branchés.",
                           "Ne coupe pas le fil rouge du câble : le CP2102N en a besoin pour détecter l'USB.",
                           "Une carte clone peut ne pas avoir cette diode : fais le test de l'étape 5 du guide."], size=8.5)
    s.note(6, 1.5, 88, 6, ["Ce câble transporte aussi la masse commune entre le Pi et l'ESP32.",
                           "Il sert aussi à flasher l'ESP32 depuis le Pi."], size=8.8)
    s.save()


if __name__ == "__main__":
    for draw in (overview, power, sht31, ds18b20, fan, mains, gsm, usb):
        draw()
    print("written to", OUT)
