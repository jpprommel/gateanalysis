"""fig02 - one sensor (Ch 0, hallux) wired as a single voltage divider."""

import os
from matplotlib.patches import Circle, FancyBboxPatch

import bb
from common import INK, MUTED, PANEL, new_fig, save

HERE = os.path.dirname(os.path.abspath(__file__))
NCOLS = 9
FEED_3V3, FEED_GND = 6, 8

STEPS = [
    ("1", "#d22b2b", "RED jumper wire", "one end in hole 2A, other end in any hole on the RED (+) rail"),
    ("2", "#5a636c", "Sensor lead (either one)", "into hole 2E  -  this is the 3.3 V side of the sensor"),
    ("3", "#5a636c", "Sensor's other lead", "into hole 3E  -  this is the midpoint side"),
    ("4", "#9c8a63", "10 kOhm resistor", "one leg in hole 3A, other leg in any hole on the BLUE (-) rail"),
    ("5", "#5a636c", "WHITE signal wire", 'hole 3C to the pin printed "36" (GPIO36) on the ESP32'),
    ("6", "#d22b2b", "RED power wire", 'pin printed "3V3" to any hole on the RED (+) rail'),
    ("7", "#1a1a1a", "BLACK ground wire", 'pin printed "GND" to any hole on the BLUE (-) rail'),
]

BADGES = [
    ("1", 1.28, 7.60),
    ("2", 1.80, 10.85),
    ("3", 3.80, 10.85),
    ("4", 4.80, 7.00),
    ("5", 1.90, -8.35),
    ("6", 5.20, -8.35),
    ("7", 8.80, -8.35),
]


def badge(ax, text, x, y):
    ax.add_patch(Circle((x, y), 0.40, facecolor="#14181d", edgecolor="#ffffff",
                        linewidth=1.6, zorder=12))
    ax.text(x, y, text, ha="center", va="center", fontsize=11,
            fontweight="bold", color="#ffffff", zorder=13)


def draw():
    fig, ax = new_fig(14.6, 18.6)
    ax.set_xlim(-1.5, 23.4)
    ax.set_ylim(-14.3, 17.4)
    ax.set_aspect("equal")

    ax.text(11.0, 16.9, "FIGURE 2  -  your first sensor: one voltage divider",
            ha="center", va="center", fontsize=20, fontweight="bold", color=INK)
    ax.text(11.0, 16.1,
            "Channel 0 (hallux, white). Seven connections, nothing else on the board.",
            ha="center", va="center", fontsize=12, color=MUTED)

    bb.draw_blank_board(ax, NCOLS)
    bb.draw_channel(ax, 0, show_labels=True)
    bb.draw_sensor(ax, 0)
    bb.draw_esp32(ax, NCOLS, [0], feed_3v3=FEED_3V3, feed_gnd=FEED_GND)

    for t, x, y in BADGES:
        badge(ax, t, x, y)

    # ------------------------------------------------------- steps panel --
    px0, py0, pw, ph = 11.1, 1.30, 12.1, 10.6
    ax.add_patch(FancyBboxPatch((px0, py0), pw, ph,
                                boxstyle="round,pad=0.0,rounding_size=0.25",
                                facecolor=PANEL, edgecolor="#cfd6dc",
                                linewidth=1.2, zorder=1))
    ax.text(px0 + 0.55, py0 + ph - 0.75, "The seven connections",
            ha="left", va="center", fontsize=14, fontweight="bold", color=INK)
    for k, (num, col, what, where) in enumerate(STEPS):
        yy = py0 + ph - 1.95 - k * 1.28
        ax.add_patch(Circle((px0 + 0.85, yy), 0.36, facecolor="#14181d",
                            edgecolor="#ffffff", linewidth=1.3, zorder=6))
        ax.text(px0 + 0.85, yy, num, ha="center", va="center", fontsize=10.2,
                fontweight="bold", color="#ffffff", zorder=7)
        ax.text(px0 + 1.45, yy + 0.27, what, ha="left", va="center",
                fontsize=11.4, fontweight="bold", color=INK)
        ax.text(px0 + 1.45, yy - 0.33, where, ha="left", va="center",
                fontsize=10.2, color="#4a525a")

    # ------------------------------------------------------- hole key -----
    kx0, ky0, kw, kh = 11.1, -8.40, 12.1, 9.00
    ax.add_patch(FancyBboxPatch((kx0, ky0), kw, kh,
                                boxstyle="round,pad=0.0,rounding_size=0.25",
                                facecolor="#f3f8f4", edgecolor="#bcd6c4",
                                linewidth=1.2, zorder=1))
    ax.text(kx0 + 0.55, ky0 + kh - 0.75, 'What "hole 2A" means',
            ha="left", va="center", fontsize=14, fontweight="bold", color=INK)
    key = [
        "A breadboard hole is named by its COLUMN NUMBER then its ROW LETTER.",
        "Hole 2A = go along to column 2, then down to the row marked A.",
        "",
        "Holes 2A, 2B, 2C, 2D and 2E are joined together inside the plastic.",
        "So anything plugged into any of them is electrically the same point.",
        "That is how the red jumper in 2A reaches the sensor lead in 2E.",
        "",
        "Column 2 and column 3 are NOT joined. That gap is the whole point:",
        "it is where the sensor and the resistor meet, and that meeting point",
        "is the voltage the ESP32 measures.",
        "",
        "The long + and - strips along the top are the power rails. Every hole",
        "in one strip is joined to every other hole in that same strip.",
    ]
    for k, line in enumerate(key):
        ax.text(kx0 + 0.55, ky0 + kh - 1.55 - k * 0.50, line,
                ha="left", va="center", fontsize=10.2, color="#2f4436")

    ax.text(-1.3, -12.6,
            "Correct result: squeezing the sensor pad makes the number on screen RISE.\n"
            "Nothing gets warm. Nothing smells. Nothing on the board changes colour or flickers.",
            ha="left", va="top", fontsize=10.4, color="#4a525a")

    save(fig, os.path.join(HERE, "fig02_breadboard_one_sensor.png"))


if __name__ == "__main__":
    draw()
