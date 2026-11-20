"""Draws the wiring diagrams of docs/wiring/guide.md as SVG and PNG, and the corrected wiring map
of materiels/ (the parts we buy, 2026-11-20: 3S Li-ion pack, no mains, no SIM800L).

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

    def save_also(self, folder: Path, name: str):
        """Also write this sheet under another folder and name (the wiring map of materiels/)."""
        folder.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(folder / f"{name}.svg", facecolor="white")
        self.fig.savefig(folder / f"{name}.png", dpi=170, facecolor="white")


MATERIELS = OUT.parents[1] / "materiels"
GREEN_DARK = "#0f7a3a"


def overview():
    """The whole pilot controller. Also the corrected wiring map of materiels/."""
    s = Sheet("01_vue_ensemble", "Pilote sur batterie : 3S Li-ion → fusible → ventilateur et buck → ESP32 et capteurs  •  power bank → Pi 4",
              w=150, h=96)
    s.ax.texts[0].set_fontsize(12.5)
    # battery, charger, fuse
    s.part(3, 66, 24, 18, "Pack 3S Li-ion + BMS", "12,6 V pleine, 10,8 V nominale\nBMS à équilibrage", fill=PSU_FILL)
    s.part(3, 46, 24, 12, "Chargeur 12,6 V CC/CV", "Li-ion 3S, sur P+ / P−\njamais un chargeur plomb", fill="#ffffff")
    s.wire([(15, 58), (15, 66)], GREY, "charge", lw=2.2, frac=0.5)
    s.wire([(27, 78), (33, 78)], RED, lw=POWER)
    s.part(33, 74, 12, 8, "Fusible", "3 A (pas 10 A)")
    s.wire([(45, 78), (100, 78)], RED, "+12 V protégé", frac=0.55, lw=POWER)
    # fan
    s.part(100, 68, 22, 16, "Ventilateur 12 V PWM", "4 fils, sans relais")
    s.wire([(56, 78), (56, 66)], RED, lw=POWER)
    s.dot(56, 78, RED)
    s.part(47, 54, 18, 12, "Buck 12 V → 5 V", "réglé à 5,0 V, ≥ 3 A")
    s.wire([(65, 60), (72, 60), (72, 46)], ORANGE, "5 V", at=0, lw=POWER)
    # ESP32
    s.part(58, 18, 30, 28, "ESP32-DevKitC V4", "boucle de sécurité\n(diode D3 sur l'USB)", fill=ESP_FILL)
    s.tag(72, 51, "VIN / 5V", ORANGE, 8)
    # NPN stage and tach
    s.part(100, 46, 22, 14, "Étage NPN", "BC547 / 2N2222\n1 kΩ base, 10 kΩ tirage")
    s.wire([(88, 40), (94, 40), (94, 53), (100, 53)], BLUE, "GPIO25", at=1, frac=0.5)
    s.wire([(111, 60), (111, 68)], BLUE, "PWM", lw=2.4)
    s.wire([(88, 36), (123, 36), (123, 76), (122, 76)], YELLOW, "TACH GPIO34, 10 kΩ → 3V3", at=0, frac=0.6)
    # battery divider
    s.part(124, 46, 23, 14, "Pont 47 k / 10 k", "+ 100 nF\n12,6 V → 2,2 V")
    s.wire([(96, 78), (96, 85), (135.5, 85), (135.5, 60)], RED, "+12 V", at=1, frac=0.85, lw=2.2)
    s.dot(96, 78, RED)
    s.wire([(88, 32), (135.5, 32), (135.5, 46)], BROWN, "GPIO39", at=0, frac=0.86)
    # sensors on 3V3
    s.part(96, 3, 22, 14, "SHT31", "I²C 0x44\nVIN sur 3V3")
    s.part(122, 3, 25, 14, "DHT22", "GPIO4, 10 kΩ → 3V3\nVCC sur 3V3")
    s.wire([(88, 26), (107, 26), (107, 17)], GREEN, "SDA 21 / SCL 22", at=0, frac=0.45)
    s.wire([(88, 22), (134.5, 22), (134.5, 17)], YELLOW, "DATA GPIO4", at=0, frac=0.8)
    s.wire([(76, 18), (76, 12), (96, 12)], PINK, "3V3", at=1, frac=0.3)
    # Pi
    s.part(3, 24, 22, 14, "Power bank", "5 V / 3 A, USB-C PD", fill=PSU_FILL)
    s.part(30, 24, 22, 14, "Raspberry Pi 4", "agent, MQTT, cloud", fill=ESP_FILL)
    s.wire([(25, 31), (30, 31)], BLUE, lw=POWER)
    s.wire([(52, 28), (58, 28)], BLACK, "USB", lw=4.5)
    s.tag(30, 20.5, "5 V du power bank : jamais relié au 5 V du buck (diode D3)", RED, 7.6)
    # ground
    gy = 9.5
    s.wire([(29, gy), (92, gy)], BLACK, "GND commun : P− du BMS (jamais B−)", frac=0.5, lw=4.5)
    s.wire([(27, 70), (29, 70), (29, gy)], BLACK, "P−", at=1, frac=0.1, lw=2.6)
    s.dot(29, gy, BLACK)
    for x, y in [(56, 54), (64, 18)]:
        s.wire([(x, y), (x, gy)], BLACK, lw=2.2)
        s.dot(x, gy, BLACK)
    s.wire([(104, 46), (104, 43), (91, 43), (91, gy)], BLACK, lw=2.2)
    s.dot(91, gy, BLACK)
    s.note(3, 86.5, 144, 5, ["Aucun SIM800L : les SMS passent par le téléphone passerelle (D10, Wi-Fi). Pas de secteur, pas de relais, pas de DS18B20. "
                             "Capteurs et tirages sur 3V3, jamais sur 5 V."], size=8.4)
    s.save_also(MATERIELS, "wiring_map")
    s.save()


def power():
    s = Sheet("02_alimentation", "Alimentation : pack 3S, BMS, fusible, buck et masse commune", h=86)
    s.part(4, 52, 30, 26, "3 cellules Li-ion en série", "mêmes modèle, lot et charge\n(3,6 V nominale chacune)", fill=PSU_FILL)
    s.part(4, 26, 30, 20, "BMS 3S à équilibrage", "≥ 10 A, coupe vers 2,5-3,0 V\npar cellule : trop tard", fill=PSU_FILL)
    for i, name in enumerate(["B−", "B1", "B2", "B+"]):
        x = 8 + i * 7.5
        s.pin(x, 46, name, "u")
        s.wire([(x, 46), (x, 52)], BLACK if name == "B−" else BROWN, lw=2.2)
    pp = s.pin(34, 40, "P+", "l")
    pm = s.pin(34, 31, "P−", "l")
    s.wire([pp, (40, 40), (40, 70), (46, 70)], RED, lw=POWER)
    s.part(46, 66, 13, 8, "Fusible", "3 A rapide")
    s.wire([(59, 70), (136, 70)], RED, "+12 V protégé (11 à 12,6 V)", frac=0.6, lw=POWER)
    s.part(108, 52, 28, 12, "Ventilateur", "+12 V et GND")
    s.wire([(122, 70), (122, 64)], RED, lw=POWER)
    s.dot(122, 70, RED)
    s.part(64, 42, 22, 16, "Buck 12 V → 5 V", "LM2596 ou XL4015\nrégler AVANT de brancher")
    s.wire([(68, 70), (68, 58)], RED, "IN+", lw=POWER, frac=0.4)
    s.dot(68, 70, RED)
    s.wire([(86, 50), (96, 50), (96, 36)], ORANGE, "OUT+ 5,0 V", at=0, lw=POWER, frac=0.4)
    s.part(86, 22, 22, 14, "ESP32 broche 5V", "(VIN)", fill=ESP_FILL)
    s.part(4, 6, 30, 12, "Chargeur 12,6 V Li-ion", "CC/CV, 1 à 2 A, sur P+/P−", fill="#ffffff")
    s.wire([(19, 18), (19, 26)], GREY, "charge", lw=2.2)
    gy = 3
    s.wire([pm, (40, 31), (40, gy), (141, gy)], BLACK, "MASSE COMMUNE (Wago) : P− du BMS", at=2, frac=0.3, lw=5)
    for x, y in [(75, 42), (97, 22), (135, 52)]:
        s.wire([(x, y), (x, gy)], BLACK, lw=POWER)
        s.dot(x, gy, BLACK)
    s.note(110, 12, 23, 36, ["Ne prends jamais la masse", "sur B− : le BMS ne", "protégerait plus rien.", "",
                            "Le fusible protège les fils :", "3 A suffit (ventilateur", "≈ 0,1-0,3 A, buck < 0,5 A).",
                            "10 A ne protège pas un", "fil fin de ventilateur."], size=8.3)
    s.save()


def sensors():
    s = Sheet("03_capteurs", "SHT31 (I²C) et DHT22 (1 fil), alimentés en 3V3", h=80)
    s.part(8, 13, 30, 44, "ESP32 DevKitC", fill=ESP_FILL)
    v = s.pin(38, 54, "3V3", "l")
    g = s.pin(38, 47, "GND", "l")
    sda = s.pin(38, 34, "GPIO21 (SDA)", "l")
    scl = s.pin(38, 27, "GPIO22 (SCL)", "l")
    dht = s.pin(38, 17, "GPIO4", "l")
    bus = {"v": 80, "g": 74}
    s.wire([v, (bus["v"], 54)], PINK, "3V3", frac=0.3)
    s.wire([g, (bus["g"], 47)], BLACK, "GND", frac=0.3)
    s.part(100, 38, 32, 22, "SHT31 « s1 »", "adresse 0x44")
    for name, dy, color, src in [("VIN", 16, PINK, "v"), ("GND", 12, BLACK, "g"), ("ADR", 4, BLACK, "g")]:
        p = s.pin(100, 38 + dy, name, "r")
        s.wire([(bus[src], p[1]), p], color)
        s.dot(bus[src], p[1], color)
    pd = s.pin(100, 38 + 8, "SDA", "r")
    pc = s.pin(100, 38 + 6, "SCL", "r")
    s.wire([sda, (62, 34), (62, 46), pd], BLUE, "SDA", at=0, frac=0.6)
    s.wire([scl, (66, 27), (66, 44), pc], YELLOW, "SCL", at=0, frac=0.55)
    s.part(100, 6, 32, 22, "DHT22 / AM2302 « s2 »", "module 3 broches")
    for name, dy, color, src in [("VCC", 16, PINK, "v"), ("GND", 6, BLACK, "g")]:
        p = s.pin(100, 6 + dy, name, "r")
        s.wire([(bus[src], p[1]), p], color)
        s.dot(bus[src], p[1], color)
    pdat = s.pin(100, 6 + 11, "DATA", "r")
    s.wire([dht, pdat], GREEN_DARK, "DATA (10 kΩ vers VCC, souvent déjà sur le module)", frac=0.33)
    s.wire([(bus["v"], 22), (bus["v"], 54)], PINK)
    s.wire([(bus["g"], 12), (bus["g"], 50)], BLACK)
    s.note(8, 63, 124, 9, ["VIN du SHT31 et VCC du DHT22 sur 3V3, jamais sur le rail 5 V : leurs résistances de tirage (sur le module)",
                          "mettraient alors 5 V sur GPIO21, GPIO22 et GPIO4. Si le module DHT22 a déjà sa résistance de 10 kΩ, n'en ajoute pas.",
                          "Câbles de 1 m au plus. Les deux sondes à la même hauteur, au niveau des poussins."], size=8.4)
    s.save()


def fan():
    s = Sheet("04_ventilateur", "Ventilateur 12 V à 4 fils : PWM par un transistor NPN, tachymètre en 3V3", h=88)
    s.part(6, 10, 30, 54, "ESP32 DevKitC", fill=ESP_FILL)
    v3 = s.pin(36, 56, "3V3", "l")
    pw = s.pin(36, 42, "GPIO25 (PWM)", "l")
    ta = s.pin(36, 26, "GPIO34 (TACH)", "l")
    g = s.pin(36, 15, "GND", "l")
    s.part(64, 34, 20, 20, "NPN BC547", "ou 2N2222")
    b = s.pin(64, 42, "B", "r")
    c = s.pin(84, 48, "C", "l")
    e = s.pin(74, 34, "E", "u")
    s.wire([pw, b], BLUE, lw=2.6)
    s.ax.add_patch(Rectangle((41, 40.9), 7, 2.2, fc="white", ec=TEXT, lw=1.5, zorder=5))
    s.ax.text(44.5, 45, "1 kΩ", ha="center", fontsize=8.6, fontweight="bold", zorder=6)
    s.wire([v3, (56, 56), (56, 42)], PINK, lw=2)
    s.resistor(56, 49, "10 kΩ")
    s.dot(56, 42, BLUE)
    s.part(102, 10, 34, 40, "Ventilateur 80/92 mm", "4 broches, 12 V")
    fr = s.pin(102, 42, "2 : +12 V", "r")
    fg = s.pin(102, 36, "1 : GND", "r")
    fp = s.pin(102, 24, "4 : PWM", "r")
    ft = s.pin(102, 18, "3 : TACH", "r")
    s.wire([(140, 62), (92, 62), (92, 42), fr], RED, "+12 V après le fusible 3 A (pas de relais)", at=0, frac=0.45, lw=POWER)
    s.wire([c, (88, 48), (88, 24), fp], BLUE, "PWM", at=1, frac=0.5)
    s.wire([ta, (58, 26), (58, 18), ft], YELLOW, "TACH", at=2, frac=0.6)
    s.wire([(48, 26), (48, 35)], PINK, lw=2)
    s.resistor(48, 30.5, "10 kΩ")
    s.tag(48, 36.5, "3V3", PINK)
    s.dot(48, 26, YELLOW)
    s.wire([e, (74, 5), (96, 5), (96, 36), fg], BLACK, "GND commun", at=1, frac=0.5, lw=POWER)
    s.wire([g, (40, 15), (40, 5), (74, 5)], BLACK, lw=POWER)
    s.dot(74, 5, BLACK)
    s.note(6, 68, 132, 15, ["Pourquoi un transistor : l'entrée PWM du ventilateur est tirée en interne vers 3,3 à 5 V. Un fil direct",
                            "mettrait plus de 3,6 V sur GPIO25. Le NPN tire seulement à la masse : la logique est inversée (le firmware",
                            "écrit 100 − %, SPG_HW_FAN_PWM_INVERTED). Le 10 kΩ de base vers 3V3 garde le ventilateur au minimum pendant",
                            "un redémarrage de l'ESP32. Sans relais, 0 % ne l'arrête pas forcément : la sécurité ne descend jamais sous 20 %.",
                            "Tachymètre : 10 kΩ vers 3V3 seulement, jamais vers 5 V ou 12 V."], size=8.4)
    s.save()


def battery():
    s = Sheet("05_batterie", "Mesure de la tension du pack 12 V sur GPIO39", h=60)
    s.part(6, 10, 30, 36, "ESP32 DevKitC", fill=ESP_FILL)
    a = s.pin(36, 30, "GPIO39 (VN)", "l")
    g = s.pin(36, 16, "GND", "l")
    s.part(106, 10, 30, 36, "BMS du pack", "sorties P+ / P−", fill=PSU_FILL)
    pp = s.pin(106, 38, "P+ (après fusible)", "r")
    pm = s.pin(106, 16, "P−", "r")
    s.wire([pp, (80, 38)], RED, "+12 V", frac=0.4)
    s.resistor(80, 34, "47 kΩ")
    s.wire([(80, 30), a], BROWN, "≈ 2,2 V à 12,6 V", frac=0.6)
    s.dot(80, 30, BROWN)
    s.resistor(80, 23, "10 kΩ")
    s.wire([(80, 30), (80, 26.7)], BROWN, lw=2)
    s.wire([(80, 19.3), (80, 16)], BLACK, lw=2)
    s.wire([g, pm], BLACK, "GND commun", frac=0.25)
    s.dot(80, 16, BLACK)
    s.wire([(66, 30), (66, 26)], BROWN, lw=2)
    s.ax.add_patch(Rectangle((63.5, 22.5), 5, 1.4, fc="white", ec=TEXT, lw=1.3, zorder=5))
    s.ax.add_patch(Rectangle((63.5, 20.6), 5, 1.4, fc="white", ec=TEXT, lw=1.3, zorder=5))
    s.ax.text(70, 22.2, "100 nF", fontsize=8.4, fontweight="bold", va="center")
    s.wire([(66, 20.6), (66, 16)], BLACK, lw=2)
    s.dot(66, 30, BROWN)
    s.dot(66, 16, BLACK)
    s.note(6, 47, 130, 7.6, ["12,6 V × 10 / 57 = 2,21 V : sous les 2,45 V où l'ADC reste linéaire. GPIO39 est une entrée seule, de l'ADC1 (marche avec le Wi-Fi).",
                           "Alertes : battery_low à 11,1 V (notification), battery_critical à 10,5 V (SMS), power_loss sous 6 V (fusible ou BMS coupé).",
                           "Ne remets jamais l'ancien pont 100 k / 100 k : 12,6 V donneraient 6,3 V sur la broche."], size=8.4)
    s.save()


def usb():
    s = Sheet("06_liaison_pi", "Liaison ESP32 ↔ Raspberry Pi : USB (défaut) ou UART2 (option)", h=80)
    s.part(6, 30, 36, 30, "Raspberry Pi 4", "USB-A : /dev/ttyUSB0\nGPIO14/15 : /dev/serial0", fill=ESP_FILL)
    p = s.pin(42, 45, "USB-A", "l")
    s.part(94, 30, 40, 30, "ESP32 DevKitC V4", "pont USB CP2102N", fill=ESP_FILL)
    e = s.pin(94, 45, "micro-USB", "r")
    s.wire([p, e], BLACK, "câble USB data, 115200 bauds", lw=5)
    s.part(6, 62, 28, 9, "Power bank 5 V / 3 A", "USB-C PD", fill=PSU_FILL)
    s.wire([(20, 62), (20, 60)], ORANGE, lw=POWER)
    v = s.pin(114, 60, "", "d")
    s.wire([(114, 68), v], ORANGE, lw=POWER)
    s.tag(122, 65, "5V : buck", ORANGE)
    s.part(6, 4, 36, 20, "Option UART2 (esp32dev_uart2)", "Pi GPIO14 TXD → ESP32 GPIO16\nPi GPIO15 RXD ← ESP32 GPIO17\nGND ↔ GND, rien d'autre", fill="#ffffff")
    s.note(46, 4, 90, 20, ["La diode D3 de la DevKitC V4 empêche le buck de pousser son 5 V dans le Pi : le 5 V",
                           "du power bank et celui du buck ne sont jamais reliés. Ne coupe pas le fil rouge du câble :",
                           "le CP2102N s'en sert pour détecter l'USB. Une carte clone peut ne pas avoir cette diode :",
                           "fais le test de la section 4, étape 3. Sans diode, utilise l'option UART2 : trois fils (TX, RX,",
                           "GND), tous en 3,3 V, et `serial_link --port /dev/serial0` sur le Pi."], size=8.4)
    s.save()


def ds18b20():
    s = Sheet("07_ds18b20_option", "Option : sonde de référence DS18B20 (1-Wire), build esp32dev_full", h=62)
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
    s.note(8, 48.5, 124, 8, ["Pas dans la liste du pilote : sans elle, t_ref_c reste vide et les indicateurs utilisent les sondes de régulation.",
                             "Si elle est ajoutée : 4,7 kΩ entre DATA et 3V3, une seule fois sur le bus, puis le build esp32dev_full.",
                             "Cette sonde sert aux indicateurs seulement : elle ne règle jamais le ventilateur."], size=8.6)
    s.save()


def mains():
    s = Sheet("08_secteur_option", "Option : détection du secteur 230 V (module PC817), build esp32dev_full", h=62)
    s.zone(3, 8, 62, 46, "CÔTÉ 230 V : NE JAMAIS TOUCHER")
    s.part(8, 20, 16, 18, "Secteur", "en amont du\nchargeur", fill="#ffffff")
    s.part(42, 14, 46, 34, "Module PC817 230 V", "tout fait, sous boîtier isolé", fill=PSU_FILL)
    s.ax.plot([65, 65], [14, 41], color=MAINS_EDGE, lw=2, ls=":", zorder=5)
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
    s.note(8, 1.2, 128, 5.3, ["Pas dans le pilote (sur batterie, sans secteur) : mains_ok vaut null et la tension du pack remplace cette détection.",
                              "Seulement si le pack reste sur un chargeur secteur : câblage 230 V par une personne qualifiée, secteur coupé."], size=8.6)
    s.save()


if __name__ == "__main__":
    for draw in (overview, power, sensors, fan, battery, usb, ds18b20, mains):
        draw()
    print("written to", OUT, "and", MATERIELS)
