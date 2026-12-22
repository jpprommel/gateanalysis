"""fig04 - where the six sensors go on a real insole, left and right."""

import os
import numpy as np
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle

from common import CHANNELS, INK, MUTED, PANEL, ch_edge, ch_face, new_fig, save

HERE = os.path.dirname(os.path.abspath(__file__))

# Right-foot outline, normalised: heel back at y=-0.20, hallux tip at y=2.62.
# Medial (big-toe) side is negative x.
OUTLINE = [
    (0.00, -0.20), (-0.30, -0.14), (-0.44, 0.15), (-0.46, 0.55),
    (-0.38, 0.90), (-0.28, 1.20), (-0.32, 1.50), (-0.42, 1.80),
    (-0.48, 2.05), (-0.46, 2.32), (-0.36, 2.52), (-0.22, 2.62),
    (-0.06, 2.58), (0.06, 2.50), (0.18, 2.42), (0.30, 2.30),
    (0.40, 2.14), (0.48, 1.94), (0.52, 1.70), (0.52, 1.44),
    (0.48, 1.12), (0.44, 0.80), (0.42, 0.48), (0.36, 0.14),
    (0.22, -0.14),
]

SCALE = 5.0
BASE = 6.60
ARM = 4.30

# key -> (nx, ny, label side, label y)
SPOTS = {
    "hallux":  (-0.26, 2.38, "medial", 18.70),
    "met1":    (-0.33, 1.74, "medial", 15.30),
    "met23":   (-0.02, 1.90, "lateral", 18.70),
    "met5":    (0.30, 1.70, "lateral", 15.55),
    "midfoot": (0.30, 1.05, "lateral", 12.20),
    "heel":    (0.00, 0.30, "medial", 11.10),
}

PLAIN = {
    "hallux": "big toe pad",
    "met1": "ball, big-toe side",
    "met23": "ball, middle",
    "met5": "ball, little-toe side",
    "midfoot": "outer arch edge",
    "heel": "heel centre",
}


def catmull(points, n=16):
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


def draw_foot(ax, cx, side):
    """side = +1 right foot, -1 left foot."""
    pts = catmull(OUTLINE)
    xy = np.column_stack([cx + side * pts[:, 0] * SCALE,
                          BASE + pts[:, 1] * SCALE])
    ax.add_patch(Polygon(xy, closed=True, facecolor="#f6f2ea",
                         edgecolor="#8e979f", linewidth=2.2, zorder=2))

    inside = "LEFT" if side > 0 else "RIGHT"
    ax.text(cx, 21.30, "RIGHT FOOT" if side > 0 else "LEFT FOOT",
            ha="center", va="center", fontsize=15.5, fontweight="bold", color=INK)
    ax.text(cx, 20.55, "insole seen from above, toes up", ha="center",
            va="center", fontsize=10.4, color=MUTED)
    ax.text(cx, 19.95, f"inside (medial) edge is the {inside} edge here",
            ha="center", va="center", fontsize=10.4, color=MUTED)

    for ch, key, anatomy, gpio, silk, colour, _h, _e in CHANNELS:
        nx, ny, which, ly = SPOTS[key]
        dx = cx + side * nx * SCALE
        dy = BASE + ny * SCALE

        on_left = (which == "medial") == (side > 0)
        lx = cx - ARM if on_left else cx + ARM
        ha = "right" if on_left else "left"
        tip = lx + (0.25 if on_left else -0.25)

        ax.plot([dx, tip], [dy, ly], color="#b4bcc3", linewidth=1.1,
                zorder=3, solid_capstyle="round")
        ax.add_patch(Circle((dx, dy), 0.62, facecolor=ch_face(ch),
                            edgecolor=ch_edge(ch), linewidth=2.0, zorder=6))
        ax.text(dx, dy, str(ch), ha="center", va="center", fontsize=11.5,
                fontweight="bold",
                color="#1a1a1a" if key == "hallux" else "#ffffff", zorder=7)

        ax.text(lx, ly + 0.40, f"Ch {ch}  {key}", ha=ha, va="center",
                fontsize=11.6, fontweight="bold", color=INK)
        ax.text(lx, ly - 0.22, PLAIN[key], ha=ha, va="center",
                fontsize=9.8, color="#4a525a")
        ax.text(lx, ly - 0.80, f"{colour} wire", ha=ha, va="center",
                fontsize=9.8, style="italic", color=ch_edge(ch))


def draw():
    fig, ax = new_fig(17.0, 12.15)
    ax.set_xlim(0, 34)
    ax.set_ylim(0, 24.3)
    ax.set_aspect("equal")

    ax.text(17.0, 23.40, "FIGURE 4  -  where the six sensors go on the insole",
            ha="center", va="center", fontsize=21, fontweight="bold", color=INK)
    ax.text(17.0, 22.60,
            "Same six channels on each foot. The positions mirror; the channel "
            "numbers, pins and wire colours do not.",
            ha="center", va="center", fontsize=11.8, color=MUTED)

    draw_foot(ax, 9.0, -1)
    draw_foot(ax, 25.0, +1)

    # ------------------------------------------------------ key strip -----
    px0, py0, pw, ph = 1.0, 1.95, 32.0, 2.95
    ax.add_patch(FancyBboxPatch((px0, py0), pw, ph,
                                boxstyle="round,pad=0.0,rounding_size=0.22",
                                facecolor=PANEL, edgecolor="#cfd6dc",
                                linewidth=1.2, zorder=1))
    ax.text(px0 + 0.55, py0 + ph - 0.55, "Channel key  -  identical on both feet",
            ha="left", va="center", fontsize=12.5, fontweight="bold", color=INK)
    for k, (ch, key, anatomy, gpio, silk, colour, _h, _e) in enumerate(CHANNELS):
        ex = px0 + 0.60 + k * 5.30
        ey = py0 + 1.05
        ax.add_patch(Rectangle((ex, ey - 0.26), 0.52, 0.52,
                               facecolor=ch_face(ch), edgecolor=ch_edge(ch),
                               linewidth=1.4, zorder=5))
        ax.text(ex + 0.78, ey + 0.26, f"Ch {ch}  {key}", ha="left", va="center",
                fontsize=11.0, fontweight="bold", color=INK)
        ax.text(ex + 0.78, ey - 0.34, f'{colour} -> "{silk}" (GPIO{gpio})',
                ha="left", va="center", fontsize=9.0, color="#4a525a")

    ax.text(1.0, 1.25,
            "Placement rule: each sensor sits under a bone that actually takes "
            "load. Stand up, press a finger hard into the sole of your bare foot, "
            "and feel for the hard spot before you stick anything down.",
            ha="left", va="center", fontsize=10.6, color="#3b434b")
    ax.text(1.0, 0.62,
            "Every sensor needs a rigid load-spreading disc glued over its round "
            "pad (Phase 5). Without one, a 6 kg sensor is point-loaded and reads "
            "nonsense.",
            ha="left", va="center", fontsize=10.6, color="#3b434b")

    save(fig, os.path.join(HERE, "fig04_insole_placement.png"))


if __name__ == "__main__":
    draw()
