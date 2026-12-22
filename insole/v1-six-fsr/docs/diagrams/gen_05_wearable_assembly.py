"""fig05 - where the board, wiring and power bank sit on the lower leg."""

import os
import numpy as np
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle

from common import INK, MUTED, PANEL, new_fig, save

HERE = os.path.dirname(os.path.abspath(__file__))

LEG = [
    (0.20, 18.90), (1.20, 19.05), (2.50, 19.05), (3.55, 18.90),
    (4.20, 16.30), (4.40, 12.80), (3.50, 9.60), (3.05, 6.90),
    (3.10, 4.60), (1.30, 4.60), (1.15, 6.60), (0.70, 9.20),
    (0.20, 12.60), (0.00, 16.00),
]

SHOE = [
    (0.70, 6.20), (0.45, 5.20), (0.38, 4.10), (0.55, 3.00),
    (1.00, 2.20), (1.80, 1.75), (3.20, 1.50), (5.00, 1.38),
    (6.80, 1.34), (8.20, 1.38), (9.20, 1.60), (9.70, 2.00),
    (9.72, 2.55), (9.20, 2.90), (8.00, 3.10), (6.40, 3.35),
    (5.00, 3.75), (4.00, 4.40), (3.30, 5.30), (2.85, 6.10),
    (2.20, 6.50), (1.40, 6.50),
]

CALLOUTS = [
    ((6.95, 15.20), 18.70, "USB power bank",
     ["Strapped to the calf with a wide elastic band or",
      "self-grip wrap. Heaviest item, so keep it high and",
      "close to the leg. It must not swing."]),
    ((0.95, 12.90), 14.90, "ESP32 board in a small pouch",
     ["Flat on the front of the shin, roughly a hand's width",
      "above the ankle bone. USB socket pointing DOWN so the",
      "cable cannot tug the board upwards."]),
    ((2.80, 13.45), 11.60, "Short USB cable, bank -> board",
     ["Leave one loose loop. A taut cable is the single most",
      "common reason a board resets mid-walk."]),
    ((0.95, 8.60), 8.90, "Six sensor wires, taped flat",
     ["Bundle them with one strip of tape every 4-5 cm.",
      "Keep the bundle flat against the leg, never a loop",
      "that can catch on trousers."]),
    ((1.62, 6.00), 6.10, "Service loop at the ankle",
     ["3-4 cm of deliberate slack here. The ankle moves more",
      "than anywhere else in the system."]),
    ((5.20, 2.25), 3.40, "Wires leave under the heel",
     ["Run them under the insole, out at the back, then up",
      "the inside of the shoe collar."]),
]


def smooth(points, n=14):
    pts = np.array(points, dtype=float)
    m = len(pts)
    out = []
    for i in range(m):
        p0, p1, p2, p3 = pts[(i - 1) % m], pts[i], pts[(i + 1) % m], pts[(i + 2) % m]
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t
                              + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return np.array(out)


def strap(ax, x0, x1, y, h=0.55):
    ax.add_patch(FancyBboxPatch((x0, y - h / 2), x1 - x0, h,
                                boxstyle="round,pad=0.0,rounding_size=0.14",
                                facecolor="#cfd6dc", edgecolor="#9aa3ac",
                                linewidth=1.0, zorder=5))


def draw():
    fig, ax = new_fig(14.0, 13.42)
    ax.set_xlim(-3.0, 21.0)
    ax.set_ylim(-1.50, 21.50)
    ax.set_aspect("equal")

    ax.text(9.0, 20.80, "FIGURE 5  -  wearing it: board, wires and power bank",
            ha="center", va="center", fontsize=19.5, fontweight="bold", color=INK)
    ax.text(9.0, 20.05,
            "Right leg, seen from the side. Nothing here is glued to you - "
            "everything is strapped and removable.",
            ha="center", va="center", fontsize=11.2, color=MUTED)

    ax.add_patch(Polygon(smooth(LEG), closed=True, facecolor="#f3ece6",
                         edgecolor="#b9b0a8", linewidth=1.8, zorder=2))
    ax.add_patch(Polygon(smooth(SHOE), closed=True, facecolor="#dfe5ea",
                         edgecolor="#8e979f", linewidth=1.8, zorder=3))

    # insole inside the shoe
    ax.plot([1.90, 8.00], [2.30, 2.60], color="#6f7881", linewidth=2.0,
            linestyle=(0, (4, 2.5)), zorder=4)
    ax.text(5.40, 1.86, "insole", ha="center", va="center", fontsize=9.2,
            color="#6f7881", style="italic", zorder=4)

    # sensor-wire bundle: insole -> heel -> ankle -> shin
    bx = [7.00, 4.60, 2.60, 1.70, 1.35, 1.50, 1.30, 0.98, 0.72, 0.64]
    by = [2.44, 2.18, 2.28, 3.00, 4.40, 5.90, 7.80, 9.90, 11.40, 12.10]
    ax.plot(bx, by, color="#39424b", linewidth=5.0, solid_capstyle="round",
            zorder=6)
    ax.plot(bx, by, color="#7f8b96", linewidth=2.2, solid_capstyle="round",
            zorder=6)

    # straps
    strap(ax, -1.95, 4.05, 11.95)
    strap(ax, -1.95, 4.05, 13.85)
    strap(ax, 2.95, 7.35, 13.60)
    strap(ax, 3.25, 7.35, 16.25)

    # ESP32 board pouch on the shin
    ax.add_patch(FancyBboxPatch((-1.70, 11.60), 2.70, 2.65,
                                boxstyle="round,pad=0.0,rounding_size=0.22",
                                facecolor="#1d2733", edgecolor="#0b1016",
                                linewidth=1.6, zorder=7))
    ax.text(-0.35, 13.35, "ESP32", ha="center", va="center", fontsize=10.5,
            fontweight="bold", color="#ffffff", zorder=8)
    ax.text(-0.35, 12.72, "DevKitC", ha="center", va="center", fontsize=8.6,
            color="#9aa6b2", zorder=8)
    ax.add_patch(Rectangle((-0.75, 11.42), 0.80, 0.42, facecolor="#8e9aa6",
                           edgecolor="#5c666f", linewidth=1.0, zorder=8))
    ax.text(-1.78, 10.95, "socket faces down", ha="left", va="center",
            fontsize=8.6, color="#5c666f", style="italic", zorder=8)

    # power bank on the calf
    ax.add_patch(FancyBboxPatch((4.55, 12.85), 2.45, 4.05,
                                boxstyle="round,pad=0.0,rounding_size=0.25",
                                facecolor="#2f3a46", edgecolor="#141b21",
                                linewidth=1.6, zorder=7))
    ax.text(5.78, 15.55, "USB", ha="center", va="center", fontsize=10.0,
            fontweight="bold", color="#ffffff", zorder=8)
    ax.text(5.78, 14.80, "power", ha="center", va="center", fontsize=10.0,
            fontweight="bold", color="#ffffff", zorder=8)
    ax.text(5.78, 14.05, "bank", ha="center", va="center", fontsize=10.0,
            fontweight="bold", color="#ffffff", zorder=8)

    # USB cable bank -> board
    cx = [4.60, 3.70, 2.60, 1.60, 0.70]
    cy = [13.30, 12.72, 12.44, 12.60, 13.00]
    ax.plot(cx, cy, color="#d22b2b", linewidth=3.4, solid_capstyle="round",
            zorder=9)

    # ------------------------------------------------------- callouts ----
    LX = 10.60
    for (ax_, ay_), ly, head, body in CALLOUTS:
        ax.plot([ax_, LX - 0.30], [ay_, ly], color="#b4bcc3", linewidth=1.1,
                zorder=4, solid_capstyle="round")
        ax.text(LX, ly + 0.46, head, ha="left", va="center", fontsize=12.0,
                fontweight="bold", color=INK)
        for j, line in enumerate(body):
            ax.text(LX, ly - 0.18 - j * 0.56, line, ha="left", va="center",
                    fontsize=9.9, color="#4a525a")

    # ------------------------------------------------------- fit panel ---
    ax.add_patch(FancyBboxPatch((-2.85, -1.15), 23.70, 1.80,
                                boxstyle="round,pad=0.0,rounding_size=0.20",
                                facecolor=PANEL, edgecolor="#cfd6dc",
                                linewidth=1.2, zorder=1))
    ax.text(-2.35, 0.12,
            "Fit check: put the shoe on, stand up, then walk ten steps. Nothing "
            "should slide, swing, tug or press into you. If the bundle pulls at "
            "the ankle, add slack - do not tighten the straps.",
            ha="left", va="center", fontsize=10.4, color="#3b434b")
    ax.text(-2.35, -0.58,
            "Both legs get the same arrangement. Mirror it: each leg carries its "
            "own board and its own power bank. The two boards never connect to "
            "each other.",
            ha="left", va="center", fontsize=10.4, color="#3b434b")

    save(fig, os.path.join(HERE, "fig05_wearable_assembly.png"))


if __name__ == "__main__":
    draw()
