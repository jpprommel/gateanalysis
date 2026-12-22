"""fig06 - what the voltage divider does and which way the number moves."""

import os
from matplotlib.patches import FancyArrow, FancyBboxPatch, Rectangle

from common import INK, MUTED, PANEL, new_fig, save

HERE = os.path.dirname(os.path.abspath(__file__))

CX = 4.20
ROWS = [
    ("no force at all", "over 1 000 000 ohm", "almost 0 V", "0 - 60 mV"),
    ("finger resting", "about 50 000 ohm", "about 0.55 V", "~550 mV"),
    ("firm press", "about 10 000 ohm", "about 1.65 V", "~1650 mV"),
    ("standing on it", "about 2 000 ohm", "about 2.75 V", "~2750 mV"),
]


def draw():
    fig, ax = new_fig(15.0, 8.75)
    ax.set_xlim(0, 26)
    ax.set_ylim(0, 15.2)
    ax.set_aspect("equal")

    ax.text(13.0, 14.45,
            "FIGURE 6  -  the voltage divider, and which way the number moves",
            ha="center", va="center", fontsize=19, fontweight="bold", color=INK)
    ax.text(13.0, 13.70,
            "One of these per sensor. Six of them is the whole circuit.",
            ha="center", va="center", fontsize=11.4, color=MUTED)

    # ------------------------------------------------------- the ladder --
    ax.add_patch(Rectangle((CX - 1.70, 12.10), 3.40, 0.42, facecolor="#d22b2b",
                           edgecolor="#8d1c1c", linewidth=1.2, zorder=4))
    ax.text(CX, 12.95, '3.3 V  -  pin "3V3"', ha="center", va="center",
            fontsize=11.4, fontweight="bold", color="#8d1c1c")

    ax.add_patch(Rectangle((CX - 1.70, 2.30), 3.40, 0.42, facecolor="#1a1a1a",
                           edgecolor="#000000", linewidth=1.2, zorder=4))
    ax.text(CX, 1.70, '0 V  -  pin "GND"  (ground)', ha="center", va="center",
            fontsize=11.4, fontweight="bold", color="#1a1a1a")

    ax.plot([CX, CX], [12.10, 10.60], color="#39424b", linewidth=2.6, zorder=3)
    ax.plot([CX, CX], [9.00, 7.40], color="#39424b", linewidth=2.6, zorder=3)
    ax.plot([CX, CX], [5.80, 2.72], color="#39424b", linewidth=2.6, zorder=3)

    # FSR (variable)
    ax.add_patch(Rectangle((CX - 0.62, 9.00), 1.24, 1.60, facecolor="#eef1f4",
                           edgecolor="#39424b", linewidth=2.0, zorder=5))
    ax.add_patch(FancyArrow(CX - 1.25, 8.80, 1.90, 2.00, width=0.05,
                            head_width=0.34, head_length=0.40,
                            length_includes_head=True, color="#39424b",
                            zorder=6))
    ax.text(CX - 2.05, 9.80, "the FSR\n(your sensor)", ha="right", va="center",
            fontsize=11.0, fontweight="bold", color=INK)
    ax.text(CX - 2.05, 8.95, "resistance CHANGES", ha="right", va="center",
            fontsize=9.6, color="#4a525a", style="italic")

    # fixed 10k
    ax.add_patch(Rectangle((CX - 0.62, 5.80), 1.24, 1.60, facecolor="#e4d9bb",
                           edgecolor="#8c7c52", linewidth=2.0, zorder=5))
    for i, c in enumerate(("#6b4a2f", "#1a1a1a", "#d2761c")):
        ax.add_patch(Rectangle((CX - 0.62, 6.15 + i * 0.38), 1.24, 0.20,
                               facecolor=c, edgecolor="none", zorder=6))
    ax.text(CX - 2.05, 6.80, "10 k resistor", ha="right", va="center",
            fontsize=11.0, fontweight="bold", color=INK)
    ax.text(CX - 2.05, 5.95, "resistance NEVER changes", ha="right",
            va="center", fontsize=9.6, color="#4a525a", style="italic")

    # midpoint tap
    ax.plot([CX, 8.10], [8.20, 8.20], color="#2e9e52", linewidth=2.6, zorder=3)
    ax.add_patch(Rectangle((CX - 0.16, 8.04), 0.32, 0.32, facecolor="#2e9e52",
                           edgecolor="#1b6333", linewidth=1.2, zorder=6))
    ax.add_patch(FancyBboxPatch((8.10, 7.45), 2.55, 1.50,
                                boxstyle="round,pad=0.0,rounding_size=0.18",
                                facecolor="#1d2733", edgecolor="#0b1016",
                                linewidth=1.4, zorder=5))
    ax.text(9.38, 8.48, "ESP32", ha="center", va="center", fontsize=10.2,
            fontweight="bold", color="#ffffff", zorder=6)
    ax.text(9.38, 7.88, "sensor pin", ha="center", va="center", fontsize=9.0,
            color="#9aa6b2", zorder=6)
    ax.text(6.10, 8.80, "the midpoint", ha="center", va="center",
            fontsize=10.4, fontweight="bold", color="#1b6333")

    # ------------------------------------------------------ right panel --
    px0, py0, pw, ph = 11.70, 8.20, 13.80, 4.55
    ax.add_patch(FancyBboxPatch((px0, py0), pw, ph,
                                boxstyle="round,pad=0.0,rounding_size=0.22",
                                facecolor=PANEL, edgecolor="#cfd6dc",
                                linewidth=1.2, zorder=1))
    ax.text(px0 + 0.50, py0 + ph - 0.62, "What this actually does",
            ha="left", va="center", fontsize=13.5, fontweight="bold", color=INK)
    body = [
        "Think of 3.3 volts as water pressure pushing down a pipe, and each",
        "resistor as a narrow section of that pipe. The ESP32 measures the",
        "pressure at the point BETWEEN the two narrow sections.",
        "",
        "Press the sensor and its narrow section opens up. More pressure",
        "reaches the middle, so the measured voltage goes UP.",
    ]
    for k, line in enumerate(body):
        ax.text(px0 + 0.50, py0 + ph - 1.42 - k * 0.56, line, ha="left",
                va="center", fontsize=10.3, color="#3b434b")

    # ------------------------------------------------------ the table ----
    tx0, ty0, tw, th = 11.70, 1.70, 13.80, 5.75
    ax.add_patch(FancyBboxPatch((tx0, ty0), tw, th,
                                boxstyle="round,pad=0.0,rounding_size=0.22",
                                facecolor="#ffffff", edgecolor="#cfd6dc",
                                linewidth=1.2, zorder=1))
    cols = [tx0 + 0.50, tx0 + 4.05, tx0 + 7.85, tx0 + 11.05]
    heads = ["You do this", "FSR becomes", "Midpoint", "You see"]
    ax.text(tx0 + 0.50, ty0 + th - 0.55, "More force  ->  less resistance  ->  "
                                         "higher voltage  ->  bigger number",
            ha="left", va="center", fontsize=12.0, fontweight="bold",
            color="#1b6333")
    for c, h in zip(cols, heads):
        ax.text(c, ty0 + th - 1.35, h, ha="left", va="center", fontsize=9.8,
                fontweight="bold", color=MUTED)
    ax.plot([tx0 + 0.40, tx0 + tw - 0.40], [ty0 + th - 1.68] * 2,
            color="#dde2e7", linewidth=1.2)
    for k, row in enumerate(ROWS):
        yy = ty0 + th - 2.20 - k * 0.82
        for c, cell in zip(cols, row):
            ax.text(c, yy, cell, ha="left", va="center", fontsize=10.0,
                    color=INK if c == cols[0] else "#3b434b")
    ax.text(tx0 + 0.50, ty0 + 0.52,
            "Numbers are illustrative only. Yours will differ - that is what "
            "calibration is for.",
            ha="left", va="center", fontsize=9.4, color="#8a949e", style="italic")

    ax.text(0.3, 0.55,
            "Midpoint voltage  =  3.3 V  x  10 k / (FSR resistance + 10 k)."
            "   The firmware never inverts this: a bigger number always means "
            "more force.",
            ha="left", va="center", fontsize=10.3, color="#3b434b")

    save(fig, os.path.join(HERE, "fig06_voltage_divider.png"))


if __name__ == "__main__":
    draw()
