"""fig01 - ESP32-DevKitC-32E pin card (38-pin variant drawn in full).

Top-down view, USB at the bottom. The six contract sensor pins plus 3V3 and GND
are drawn in their wire colours; every other pin is greyed out.

Pin labels are the RAW GPIO NUMBERS printed on the DevKitC silkscreen. This
board revision prints every pad as a plain number -- there is no VP/VN and no
A0-A5 naming anywhere; that belongs to a different board.
"""

import os
from matplotlib.patches import FancyBboxPatch, Rectangle

from common import (CHANNELS, FAINT, INK, LEFT_PINS, MUTED, PANEL, SILK_ALT,
                    PWR_3V3, PWR_GND, RIGHT_PINS, BOARD, ch_edge, ch_face,
                    new_fig, save)

HERE = os.path.dirname(os.path.abspath(__file__))

PITCH = 0.92
Y_TOP = 17.4
BX0, BX1 = 5.6, 13.0
PAD_W = 0.60


def pin_y(i):
    return Y_TOP - i * PITCH


def draw():
    fig, ax = new_fig(15.4, 17.1)
    ax.set_xlim(0, 24.2)
    ax.set_ylim(-5.9, 21.0)
    ax.set_aspect("equal")

    cx_all = 12.1

    # ---------------------------------------------------------- titles ----
    ax.text(cx_all, 20.25, "FIGURE 1  -  ESP32-DevKitC-32E pin card",
            ha="center", va="center", fontsize=21, fontweight="bold", color=INK)
    ax.text(cx_all, 19.50,
            "Looking DOWN at the board, metal shield facing you, USB-C socket at the bottom.",
            ha="center", va="center", fontsize=12, color=MUTED)
    ax.text(cx_all, 19.00,
            "Only the 8 coloured pins get a wire. Everything grey stays empty.",
            ha="center", va="center", fontsize=12, color=MUTED)

    # ----------------------------------------------------------- board ----
    body_top = pin_y(0) + 0.82
    body_bot = pin_y(18) - 2.15
    ax.add_patch(FancyBboxPatch((BX0, body_bot), BX1 - BX0, body_top - body_bot,
                                boxstyle="round,pad=0.0,rounding_size=0.3",
                                facecolor=BOARD, edgecolor="#0b1016",
                                linewidth=1.4, zorder=2))

    sh_x0, sh_x1 = BX0 + 1.10, BX1 - 1.10
    sh_y1 = body_top - 0.55
    sh_y0 = sh_y1 - 6.3
    ax.add_patch(Rectangle((sh_x0, sh_y0), sh_x1 - sh_x0, sh_y1 - sh_y0,
                           facecolor="#b9c0c7", edgecolor="#7d858d",
                           linewidth=1.2, zorder=3))
    ax.text((sh_x0 + sh_x1) / 2, sh_y0 + 3.55, "ESP32-WROOM-32E",
            ha="center", va="center", fontsize=11, fontweight="bold",
            color="#39414a", zorder=4)
    ax.text((sh_x0 + sh_x1) / 2, sh_y0 + 2.95, "(silver metal can)",
            ha="center", va="center", fontsize=9.2, color="#5f6871", zorder=4)

    for bx, label in ((BX0 + 1.40, "EN"), (BX1 - 1.40, "BOOT")):
        ax.add_patch(Rectangle((bx - 0.50, body_bot + 1.05), 1.00, 0.82,
                               facecolor="#2f3b49", edgecolor="#55626f",
                               linewidth=1.0, zorder=4))
        ax.text(bx, body_bot + 1.46, label, ha="center", va="center",
                fontsize=8.0, color="#c8d0d8", zorder=5)

    midx = (BX0 + BX1) / 2
    ax.add_patch(Rectangle((midx - 0.88, body_bot - 0.42), 1.76, 0.84,
                           facecolor="#9aa3ab", edgecolor="#6d757d",
                           linewidth=1.2, zorder=1))
    ax.text(midx, body_bot + 0.54, "USB-C", ha="center", va="center",
            fontsize=8.5, color="#c8d0d8", zorder=5)
    ax.text(midx, body_bot - 1.10,
            "USB-C socket at the bottom, antenna at the top - hold your board this way round",
            ha="center", va="center", fontsize=10, color=MUTED, style="italic")

    # --------------------------------------------------------- helpers ----
    def role_colour(role):
        if role.startswith("sensor:"):
            ch = int(role.split(":")[1])
            return ch_face(ch), ch_edge(ch)
        if role == "3v3":
            return PWR_3V3, "#8d1c1c"
        if role == "gnd":
            return PWR_GND, "#000000"
        if role == "flash":
            return "#e8d6d6", "#c4a5a5"
        return FAINT, "#b3bac1"

    def draw_pin(i, label, role, side):
        y = pin_y(i)
        face, edge = role_colour(role)
        used = role in ("3v3", "gnd") or role.startswith("sensor:")
        px = BX0 - PAD_W if side == "L" else BX1
        ax.add_patch(Rectangle((px, y - 0.29), PAD_W, 0.58,
                               facecolor=face, edgecolor=edge,
                               linewidth=1.6 if used else 0.8, zorder=5))
        tx = BX0 + 0.30 if side == "L" else BX1 - 0.30
        ax.text(tx, y, label, ha="left" if side == "L" else "right",
                va="center", fontsize=10.4 if used else 8.9,
                fontweight="bold" if used else "normal",
                color="#ffffff" if used else "#79838e", zorder=6)
        return y, px

    left_y = {i: draw_pin(i, lbl, role, "L")
              for i, (lbl, role) in enumerate(LEFT_PINS)}
    right_y = {i: draw_pin(i, lbl, role, "R")
               for i, (lbl, role) in enumerate(RIGHT_PINS)}

    # ------------------------------------------------- left-hand callouts --
    LEAD_X = 4.55
    TXT_X = 4.28

    def callout(i, line1, line2, face, edge):
        y, px = left_y[i]
        ax.plot([LEAD_X, px], [y, y], color=edge, linewidth=1.4, zorder=1)
        ax.add_patch(Rectangle((LEAD_X + 0.02, y - 0.19), 0.38, 0.38,
                               facecolor=face, edgecolor=edge,
                               linewidth=1.2, zorder=6))
        ax.text(TXT_X, y + 0.21, line1, ha="right", va="center",
                fontsize=11.0, fontweight="bold", color=INK)
        ax.text(TXT_X, y - 0.23, line2, ha="right", va="center",
                fontsize=8.9, color=MUTED)

    callout(0, 'printed "3V3"  ->  RED (+) rail', "red wire  -  3.3 V power out",
            PWR_3V3, "#8d1c1c")
    short_anat = ["Big toe pad", "1st met. head", "2nd & 3rd met. heads",
                  "5th met. head", "Midfoot / arch", "Heel centre"]
    for ch, key, _anat, gpio, silk, cname, face, edge in CHANNELS:
        callout(2 + ch, f'Ch {ch}  {key}  ->  printed "{silk}"  = GPIO{gpio}',
                f"{cname} wire  -  {short_anat[ch]}", face, edge)
    callout(13, 'printed "GND"  ->  BLUE (-) rail', "black wire  -  ground, 0 V",
            PWR_GND, "#000000")

    # ------------------------------------------------ right-hand callouts --
    for i in (0, 6):
        y, px = right_y[i]
        ax.plot([px + PAD_W, px + PAD_W + 0.50], [y, y], color="#000000",
                linewidth=1.4, zorder=1)
    y0g, px0g = right_y[0]
    ax.text(px0g + PAD_W + 0.68, y0g,
            "GND is repeated on the right edge.\nAny hole printed GND will do.",
            ha="left", va="center", fontsize=9.4, color="#4a525a")

    ax.text(TXT_X, pin_y(16.2), "every other pin stays empty",
            ha="right", va="center", fontsize=10, color="#9aa3ac", style="italic")

    # flash-pin bracket (bottom of both headers)
    fy_hi, fy_lo = pin_y(14.6), pin_y(18.4)
    ax.plot([BX1 + PAD_W + 0.30] * 2, [fy_lo, fy_hi], color="#c08a8a", lw=1.6)
    ax.text(BX1 + PAD_W + 0.50, (fy_lo + fy_hi) / 2,
            "internal flash pins\n(printed 9 10 11 and 8 7 6)\nnever connect these",
            ha="left", va="center", fontsize=9.2, color="#a06a6a")

    # ------------------------------------------- right panel: which board --
    px0, py0, pw, ph = 14.9, 8.55, 9.0, 6.6
    ax.add_patch(FancyBboxPatch((px0, py0), pw, ph,
                                boxstyle="round,pad=0.0,rounding_size=0.22",
                                facecolor=PANEL, edgecolor="#cfd6dc",
                                linewidth=1.1, zorder=1))
    ax.text(px0 + 0.45, py0 + ph - 0.65, "This IS your board",
            ha="left", va="center", fontsize=12.5, fontweight="bold", color=INK)
    which = [
        "Confirmed from a photo of your own board:",
        "",
        "19 holes per edge  =  38 pins total.",
        "USB-C socket (not micro-USB).",
        "ESP32-WROOM-32E module, CH340K USB chip.",
        "RGB status LED on GPIO16 - no blue LED on GPIO2.",
        "",
        "So the drawing above matches your board hole for",
        "hole, and the positions below are safe to count.",
        "",
        "Still check the printed label before pushing a wire",
        "in. Position says where to look; the number confirms.",
    ]
    for k, line in enumerate(which):
        ax.text(px0 + 0.45, py0 + ph - 1.35 - k * 0.44, line,
                ha="left", va="center", fontsize=9.9,
                color="#39414a",
                fontweight="bold" if line.startswith(
                    ("19 ", "USB-C", "ESP32-W", "RGB ")) else "normal")

    # ------------------------------------------- right panel: alt labels ---
    qx0, qy0, qw, qh = 14.9, 3.95, 9.0, 4.15
    ax.add_patch(FancyBboxPatch((qx0, qy0), qw, qh,
                                boxstyle="round,pad=0.0,rounding_size=0.22",
                                facecolor=PANEL, edgecolor="#cfd6dc",
                                linewidth=1.1, zorder=1))
    ax.text(qx0 + 0.45, qy0 + qh - 0.62, "Where to find each pin",
            ha="left", va="center", fontsize=12.5, fontweight="bold", color=INK)
    for k, (_ch, key, _a, gpio, _s, _c, face, edge) in enumerate(CHANNELS):
        yy = qy0 + qh - 1.32 - k * 0.50
        ax.add_patch(Rectangle((qx0 + 0.50, yy - 0.15), 0.30, 0.30,
                               facecolor=face, edgecolor=edge, linewidth=1.1,
                               zorder=5))
        ax.text(qx0 + 1.00, yy, f"GPIO{gpio}", ha="left", va="center",
                fontsize=9.9, fontweight="bold", color="#39414a")
        ax.text(qx0 + 2.55, yy, SILK_ALT[gpio],
                ha="left", va="center", fontsize=9.9, color="#39414a")

    # -------------------------------------------------- warning banner ----
    wx0, wy0, ww, wh = 0.25, -5.55, 23.7, 2.60
    ax.add_patch(FancyBboxPatch((wx0, wy0), ww, wh,
                                boxstyle="round,pad=0.0,rounding_size=0.22",
                                facecolor="#fff4f0", edgecolor="#e0a08c",
                                linewidth=1.5, zorder=1))
    ax.text(wx0 + 0.55, wy0 + wh - 0.62,
            'WARNING  -  this board has no "A0" to "A5" pins, and no "VP" / "VN" pins',
            ha="left", va="center", fontsize=13, fontweight="bold",
            color="#a33d16")
    warn = [
        "Your board prints EVERY pad as a plain GPIO number. The six sensor pins read 36, 39, 34, 35, 32, 33 and they sit",
        "together as six pins in a row, 3rd to 8th down the left column. You WILL find tutorials and older diagrams that call",
        "these pins A0-A5, or that call GPIO36/39 'VP' and 'VN'. Those are other boards. Ignore them and read your own silkscreen.",
    ]
    for k, line in enumerate(warn):
        ax.text(wx0 + 0.55, wy0 + wh - 1.22 - k * 0.47, line,
                ha="left", va="center", fontsize=9.9, color="#7d3315")

    save(fig, os.path.join(HERE, "fig01_pinout_card.png"))


if __name__ == "__main__":
    draw()
