#!/usr/bin/env python3
"""
Regenerates 04_full_system_wiring_diagram.png

v2 - corrected against the real hardware the user actually has:
  - Board is ESP32-DevKitC-32E (ESP32-WROOM-32E), NOT a SparkFun Thing Plus.
  - There is NO onboard battery / JST / LiPo charging. Power is a USB power bank.
  - Pins are labelled with the real silkscreen read off the user's own board:
    36, 39, 34, 35, 32, 33 -- all plain numbers, six consecutive pins.
    This board has NO Arduino-style A0-A5 naming and no VP/VN naming.
  - Must stay consistent with insole/v1-six-fsr/PROTOCOL.md section 2.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch, Circle

NAVY = "#1c2b4a"
GREY = "#5a6472"

# (silkscreen, gpio, anatomical label, wire colour name, hex)
CHANNELS = [
    ("36", 36, "S1  Big toe (hallux)",     "White",  "#b08968"),
    ("39", 39, "S2  1st metatarsal head",  "Yellow", "#d9a404"),
    ("34", 34, "S3  2nd-3rd metatarsal",   "Green",  "#2a9d8f"),
    ("35", 35, "S4  5th metatarsal head",  "Blue",   "#1f6feb"),
    ("32", 32, "S5  Midfoot / arch",       "Purple", "#7c3aed"),
    ("33", 33, "S6  Heel (calcaneus)",     "Grey",   "#6c757d"),
]


def style_ax(ax, title, xlim, ylim):
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    ax.set_title(title, fontsize=14, fontweight="bold", color=NAVY, pad=14, loc="left")


def box(ax, x, y, w, h, text, fc="white", ec=NAVY, fs=8.5, tc=None, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.08,rounding_size=0.12",
                                facecolor=fc, edgecolor=ec, linewidth=1.5, zorder=3))
    ax.annotate(text, (x + w / 2, y + h / 2), ha="center", va="center",
                fontsize=fs, color=tc or ec, zorder=4,
                fontweight="bold" if bold else "normal")


def arrow(ax, p0, p1, color=GREY, lw=1.6, rad=0.0):
    ax.annotate("", xy=p1, xytext=p0,
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw,
                                connectionstyle=f"arc3,rad={rad}",
                                shrinkA=2, shrinkB=2), zorder=2)


fig = plt.figure(figsize=(17, 23))
gs = fig.add_gridspec(3, 1, height_ratios=[1.05, 1.25, 0.72], hspace=0.16)

fig.suptitle("DIY Pressure Insole - Full System Wiring  (v2, matches PROTOCOL.md)",
             fontsize=19, fontweight="bold", color=NAVY, y=0.985)

# ===================== PANEL 1 : SYSTEM OVERVIEW =====================
ax1 = fig.add_subplot(gs[0])
style_ax(ax1, "1.  SYSTEM OVERVIEW  -  what the whole rig looks like (one foot shown)",
         (0, 17), (0, 10.6))

box(ax1, 0.3, 4.4, 2.6, 1.9,
    "USB POWER BANK\n(any phone power bank)\n\nThis is the ONLY\npower source",
    fc="#fff3cd", ec="#b8860b", fs=8.4, bold=True)
ax1.annotate("no battery on the board itself", (1.6, 4.05), ha="center",
             fontsize=7.8, color="#b8860b", style="italic")

arrow(ax1, (2.95, 5.35), (4.25, 5.35), color="#b8860b", lw=2.2)
ax1.annotate("USB cable", (3.6, 5.62), ha="center", fontsize=7.6, color="#b8860b")

box(ax1, 4.3, 3.9, 3.0, 2.9,
    "ESP32-DevKitC-32E\n\n\u2022 reads all 6 sensors\n\u2022 100 times / second\n\u2022 sends out over WiFi",
    fc=NAVY, ec="black", fs=9, tc="white", bold=True)

sx = 9.1
for i, (silk, gpio, anat, cname, chex) in enumerate(CHANNELS):
    y = 9.0 - i * 1.48
    box(ax1, sx, y, 3.5, 1.12, f"{anat}\nFSR + 10k\u03a9 divider",
        fc="white", ec=chex, fs=7.9, tc=chex)
    arrow(ax1, (sx - 0.05, y + 0.56), (7.4, 5.35), color=chex, lw=1.2,
          rad=0.16 if i < 3 else -0.16)
    ax1.annotate(f"\u2192 {silk}", (sx + 3.62, y + 0.56), ha="left", va="center",
                 fontsize=8.6, color=chex, fontweight="bold")

box(ax1, 14.0, 4.4, 2.7, 1.9, "WiFi \u2192 LAPTOP\n\nbridge server\n+ dashboard",
    fc="#e7f5ff", ec="#1f6feb", fs=8.6, bold=True)
arrow(ax1, (7.35, 4.6), (13.95, 5.0), color="#1f6feb", lw=2.0)

ax1.annotate(
    "POWER path:  power bank \u2192 ESP32 \u2192 the board's 3V3 pin \u2192 feeds all 6 sensor dividers\n"
    "SIGNAL path: each sensor \u2192 its own analog pin \u2192 sampled at 100 Hz \u2192 streamed to the laptop\n"
    "You build TWO of these - one per foot. They are identical apart from a stored \"left\"/\"right\" setting.",
    (8.5, 0.45), ha="center", fontsize=9.6, color="#333",
    bbox=dict(boxstyle="round,pad=0.5", facecolor="#f6f8fa", edgecolor="#d0d7de"))

# ===================== PANEL 2 : EXACT PIN MAP =====================
ax2 = fig.add_subplot(gs[1])
style_ax(ax2, "2.  EXACT PIN CONNECTIONS  -  this panel is a SCHEMATIC, not the physical layout",
         (0, 17), (-1.6, 11.4))

bx, by, bw, bh = 6.6, 1.3, 3.8, 8.8
ax2.add_patch(Rectangle((bx, by), bw, bh, facecolor=NAVY, edgecolor="black",
                        linewidth=2, zorder=3))
ax2.annotate("ESP32-DevKitC-32E", (bx + bw / 2 + 0.3, by + bh / 2), ha="center",
             va="center", fontsize=11.5, fontweight="bold", color="white",
             rotation=90, zorder=4)
ax2.add_patch(Rectangle((bx + bw / 2 - 0.38, by + bh - 0.06), 0.76, 0.42,
                        facecolor="#aaa", edgecolor="black", zorder=4))
ax2.annotate("USB-C port\n(to power bank)", (bx + bw / 2, by + bh + 0.8), ha="center",
             fontsize=8.4, color="#555")

power_pins = [
    ("3V3", by + bh - 1.9, "#c9184a",
     "3.3 V OUT\n\u2192 red rail \u2192 top of all 6 FSRs"),
    ("GND", by + bh - 3.5, "#000000",
     "GROUND\n\u2192 black rail \u2192 bottom of all 6 resistors"),
]
for name, y, c, desc in power_pins:
    ax2.plot([bx - 1.0, bx], [y, y], color=c, lw=3.4, zorder=3)
    ax2.add_patch(Circle((bx - 1.0, y), 0.1, facecolor=c, edgecolor="black", zorder=4))
    ax2.annotate(name, (bx - 1.2, y), ha="right", va="center", fontsize=10.5,
                 fontweight="bold", color=c)
    ax2.annotate(desc, (bx - 6.3, y), ha="left", va="center", fontsize=8.8, color=c)
    ax2.plot([bx - 6.4, bx - 2.0], [y, y], color=c, lw=0.7, ls=":", zorder=1)

ax2.annotate("POWER  (drawn left)", (bx - 6.3, by + bh - 0.75), ha="left",
             fontsize=10, fontweight="bold", color=NAVY)
ax2.annotate("Any pin marked GND works -\nthey are all connected together\ninternally. Use whichever one\nis physically convenient.",
             (bx - 6.3, by + 2.6), ha="left", va="top", fontsize=8.2, color=GREY,
             bbox=dict(boxstyle="round,pad=0.4", facecolor="#f6f8fa", edgecolor="#d0d7de"))

ax2.annotate("SENSOR SIGNALS  (drawn right)", (bx + bw + 1.1, by + bh - 0.75),
             ha="left", fontsize=10, fontweight="bold", color=NAVY)
for i, (silk, gpio, anat, cname, chex) in enumerate(CHANNELS):
    y = by + bh - 1.9 - i * 1.26
    ax2.plot([bx + bw, bx + bw + 1.0], [y, y], color=chex, lw=3.4, zorder=3)
    ax2.add_patch(Circle((bx + bw + 1.0, y), 0.1, facecolor=chex,
                         edgecolor="black", zorder=4))
    ax2.annotate(silk, (bx + bw + 1.2, y), ha="left", va="center", fontsize=10.5,
                 fontweight="bold", color=chex)
    ax2.annotate(f"= GPIO{gpio}", (bx + bw + 2.0, y), ha="left", va="center",
                 fontsize=8.2, color=GREY)
    ax2.annotate(f"{anat}   \u2014  {cname} wire", (bx + bw + 3.35, y), ha="left",
                 va="center", fontsize=9, color=chex, fontweight="bold")

ax2.annotate(
    "\u26a0  THIS BOARD HAS NO \"A0-A5\" PINS, AND NO \"VP\" / \"VN\" PINS.\n"
    "Every pad is printed as a plain GPIO number. The six sensor pins read\n"
    "36 39 34 35 32 33 and sit together, 3rd to 8th down the left column.\n"
    "ON THE REAL BOARD, 3V3 AND ALL SIX SENSOR PINS ARE IN THE SAME LEFT COLUMN.\n"
    "They are drawn on opposite sides above only to keep the wires untangled.\n"
    "Any tutorial showing A0-A5 or VP/VN is for a DIFFERENT BOARD - ignore its pin names.",
    (8.5, -0.55), ha="center", va="center", fontsize=9.4, color="#8a2b06",
    fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.5", facecolor="#fff4e6", edgecolor="#e85d04"))

# ===================== PANEL 3 : ONE SENSOR CIRCUIT =====================
ax3 = fig.add_subplot(gs[2])
style_ax(ax3, "3.  WHAT ONE SENSOR CIRCUIT LOOKS LIKE  -  repeat this 6 times per foot",
         (0, 17), (0, 6.4))

cy = 4.3
ax3.plot([1.2, 5.2], [cy, cy], color="#c9184a", lw=3, zorder=2)
ax3.add_patch(Circle((1.2, cy), 0.13, facecolor="#c9184a", edgecolor="black", zorder=4))
ax3.annotate("3V3", (1.0, cy), ha="right", va="center", fontsize=10,
             fontweight="bold", color="#c9184a")

box(ax3, 5.2, cy - 0.52, 2.5, 1.04, "FSR\n(the sensor)", fc="#fff0f3",
    ec="#c9184a", fs=9, bold=True)
ax3.plot([7.7, 10.4], [cy, cy], color=NAVY, lw=3, zorder=2)
ax3.add_patch(Circle((9.05, cy), 0.13, facecolor=NAVY, edgecolor="black", zorder=4))
box(ax3, 10.4, cy - 0.52, 2.5, 1.04, "10 k\u03a9\nresistor", fc="#f0f0f0",
    ec="#000", fs=9, bold=True)
ax3.plot([12.9, 15.2], [cy, cy], color="#000", lw=3, zorder=2)
ax3.add_patch(Circle((15.2, cy), 0.13, facecolor="#000", edgecolor="black", zorder=4))
ax3.annotate("GND", (15.4, cy), ha="left", va="center", fontsize=10,
             fontweight="bold", color="#000")

ax3.plot([9.05, 9.05], [cy, cy - 1.35], color="#2a9d8f", lw=3, zorder=2)
arrow(ax3, (9.05, cy - 1.35), (9.05, cy - 1.95), color="#2a9d8f", lw=3)
ax3.annotate("this middle point goes to ONE analog pin\n(36, 39, 34, 35, 32 or 33)",
             (9.05, cy - 2.15), ha="center", va="top", fontsize=9.2,
             color="#2a9d8f", fontweight="bold")

ax3.annotate(
    "Press harder \u2192 the FSR's resistance DROPS \u2192 the voltage at the middle point RISES \u2192 the number the ESP32 reads goes UP.\n"
    "The 10 k\u03a9 resistor is not optional: without it the pin is left floating and will read a meaningless pinned-high value.",
    (8.5, 0.42), ha="center", fontsize=9.6, color="#333",
    bbox=dict(boxstyle="round,pad=0.5", facecolor="#f6f8fa", edgecolor="#d0d7de"))

out = ("04_full_system_wiring_diagram.png")
fig.savefig(out, dpi=150, bbox_inches="tight", facecolor="white")
print("wrote", out)
