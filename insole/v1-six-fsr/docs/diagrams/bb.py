"""Shared solderless-breadboard renderer for fig02 / fig03.

Geometry, in hole-pitch units (1.0 = one hole spacing, both axes):

    y = +9.2   top RED  (+) rail
    y = +8.0   top BLUE (-) rail
    y = 6,5,4,3,2        rows A B C D E   (top half)
    y = 1.0              centre channel
    y = 0,-1,-2,-3,-4    rows F G H I J   (bottom half)
    y = -5.5   bottom BLUE (-) rail
    y = -6.5   bottom RED  (+) rail

Per channel k the contract divider occupies two adjacent numbered columns:
    n1 = 2 + 3k   top of the divider   -> jumper up to the RED (+) rail
    n2 = n1 + 1   divider midpoint     -> 10k up to the BLUE (-) rail,
                                          signal wire down to the GPIO
"""

import matplotlib.patheffects as pe
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

from common import (CHANNELS, INK, MUTED, PWR_3V3, PWR_GND, RAIL_BLUE,
                    RAIL_RED, bb_columns, ch_edge, ch_face)

ROW_Y = {"A": 6.0, "B": 5.0, "C": 4.0, "D": 3.0, "E": 2.0,
         "F": 0.0, "G": -1.0, "H": -2.0, "I": -3.0, "J": -4.0}
RAIL_TOP_PLUS = 9.2
RAIL_TOP_MINUS = 8.0
RAIL_BOT_MINUS = -5.5
RAIL_BOT_PLUS = -6.5

BODY_TOP = 10.1
BODY_BOT = -7.4
HOLE = 0.19

SENSOR_Y = 13.0
ESP_TOP = -9.3
ESP_BOT = -12.1
FEED_3V3_X = 20.0
FEED_GND_X = 22.0
HALO = [pe.withStroke(linewidth=3.0, foreground='#eceef0')]


def _wire(ax, xs, ys, face, edge, lw=2.3, z=5):
    ax.plot(xs, ys, color=edge, linewidth=lw + 1.3, zorder=z,
            solid_capstyle="round")
    ax.plot(xs, ys, color=face, linewidth=lw, zorder=z,
            solid_capstyle="round")


def _hole(ax, x, y, face="#ffffff", edge="#aeb6bd", lw=0.7, z=4):
    ax.add_patch(Rectangle((x - HOLE, y - HOLE), 2 * HOLE, 2 * HOLE,
                           facecolor=face, edgecolor=edge, linewidth=lw,
                           zorder=z))


def draw_blank_board(ax, ncols):
    """Plastic body, power rails, hole grid, row letters and column numbers."""
    x0, x1 = 0.35, ncols + 0.65
    ax.add_patch(FancyBboxPatch((x0, BODY_BOT), x1 - x0, BODY_TOP - BODY_BOT,
                                boxstyle="round,pad=0.0,rounding_size=0.25",
                                facecolor="#fbfbfa", edgecolor="#c6ccd2",
                                linewidth=1.5, zorder=1))
    # centre channel
    ax.add_patch(Rectangle((x0, 0.45), x1 - x0, 1.1,
                           facecolor="#eceef0", edgecolor="none", zorder=2))

    # rail guide lines
    for y, col in ((RAIL_TOP_PLUS, RAIL_RED), (RAIL_TOP_MINUS, RAIL_BLUE),
                   (RAIL_BOT_MINUS, RAIL_BLUE), (RAIL_BOT_PLUS, RAIL_RED)):
        off = 0.42 if y in (RAIL_TOP_PLUS, RAIL_BOT_PLUS) else -0.42
        ax.plot([x0 + 0.3, x1 - 0.3], [y + off, y + off], color=col,
                linewidth=1.4, zorder=2, alpha=0.75)

    # rail holes (breadboards group them in fives; drawn plainly here)
    for y in (RAIL_TOP_PLUS, RAIL_TOP_MINUS, RAIL_BOT_MINUS, RAIL_BOT_PLUS):
        for n in range(1, ncols + 1):
            _hole(ax, n, y)

    # main grid
    for L, y in ROW_Y.items():
        for n in range(1, ncols + 1):
            _hole(ax, n, y)

    # row letters, both ends
    for L, y in ROW_Y.items():
        for xx, ha in ((x0 + 0.20, "left"), (x1 - 0.26, "right")):
            ax.text(xx, y, L, ha=ha, va="center", fontsize=8.2, color="#9aa3ac")

    # column numbers: printed in the centre channel, like many real boards
    for n in range(1, ncols + 1):
        hot = (n % 5 == 0 or n == 1)
        ax.text(n, 1.0, str(n), ha="center", va="center",
                fontsize=8.8 if hot else 7.8,
                fontweight="bold" if hot else "normal",
                color="#67727d" if hot else "#a0a9b2", zorder=9,
                path_effects=HALO)

    # rail polarity labels
    ax.text(x0 - 0.30, RAIL_TOP_PLUS, "+", ha="right", va="center",
            fontsize=13, fontweight="bold", color=RAIL_RED)
    ax.text(x0 - 0.30, RAIL_TOP_MINUS, "-", ha="right", va="center",
            fontsize=15, fontweight="bold", color=RAIL_BLUE)
    ax.text(x0 - 0.30, RAIL_BOT_MINUS, "-", ha="right", va="center",
            fontsize=15, fontweight="bold", color=RAIL_BLUE)
    ax.text(x0 - 0.30, RAIL_BOT_PLUS, "+", ha="right", va="center",
            fontsize=13, fontweight="bold", color=RAIL_RED)




def draw_resistor(ax, x, y_lo, y_hi, label=True):
    """Vertical 10k resistor: beige body, brown-black-orange-gold bands."""
    ax.plot([x, x], [y_lo, y_hi], color="#8d949b", linewidth=1.5, zorder=5)
    h = 1.05
    cy = (y_lo + y_hi) / 2
    ax.add_patch(FancyBboxPatch((x - 0.21, cy - h / 2), 0.42, h,
                                boxstyle="round,pad=0.0,rounding_size=0.1",
                                facecolor="#e8d6ae", edgecolor="#9c8a63",
                                linewidth=1.0, zorder=6))
    for i, c in enumerate(("#6b4423", "#1a1a1a", "#e07b1f", "#c9a227")):
        ax.add_patch(Rectangle((x - 0.21, cy + h / 2 - 0.20 - i * 0.21),
                               0.42, 0.11, facecolor=c, edgecolor="none",
                               zorder=7))
    if label:
        ax.text(x + 0.36, cy, "10 k", ha="left", va="center",
                fontsize=9.6, color="#6d6250", fontweight="bold")


def draw_channel(ax, ch, show_labels=True, label_size=9.2):
    """Draw one complete divider channel on the board."""
    n1, n2 = bb_columns(ch)
    face, edge = ch_face(ch), ch_edge(ch)

    # --- red jumper: (n1, A) up to the + rail -----------------------------
    xj = n1 - 0.26
    _wire(ax, [xj, xj], [ROW_Y["A"], RAIL_TOP_PLUS], PWR_3V3, "#7d1515")
    _hole(ax, n1, ROW_Y["A"], face=PWR_3V3, edge="#8d1c1c", lw=1.2, z=8)
    _hole(ax, n1, RAIL_TOP_PLUS, face=PWR_3V3, edge="#8d1c1c", lw=1.2, z=8)

    # --- 10k resistor: (n2, A) up to the - rail ---------------------------
    xr = n2 - 0.26
    draw_resistor(ax, xr, ROW_Y["A"], RAIL_TOP_MINUS, label=show_labels)
    _hole(ax, n2, ROW_Y["A"], face="#e8d6ae", edge="#9c8a63", lw=1.2, z=8)
    _hole(ax, n2, RAIL_TOP_MINUS, face="#e8d6ae", edge="#9c8a63", lw=1.2, z=8)

    # --- sensor leads: (n1, E) and (n2, E) up to the FSR ------------------
    for n in (n1, n2):
        _wire(ax, [n + 0.30, n + 0.30], [ROW_Y["E"], SENSOR_Y - 1.5], face, edge)
        _hole(ax, n, ROW_Y["E"], face=face, edge=edge, lw=1.2, z=8)

    # --- signal wire: (n2, C) down to the ESP32 ---------------------------
    _wire(ax, [n2 - 0.30, n2 - 0.30], [ESP_TOP, ROW_Y["C"]], face, edge)
    _hole(ax, n2, ROW_Y["C"], face=face, edge=edge, lw=1.2, z=8)


def draw_sensor(ax, ch, label=True):
    """FSR icon sitting above the board, wired to its two columns."""
    n1, n2 = bb_columns(ch)
    cx = n1 + 0.5
    face, edge = ch_face(ch), ch_edge(ch)
    ax.add_patch(FancyBboxPatch((cx - 1.05, SENSOR_Y - 1.5), 2.1, 1.95,
                                boxstyle="round,pad=0.0,rounding_size=0.22",
                                facecolor="#f3f5f7", edgecolor=edge,
                                linewidth=1.6, zorder=6))
    ax.add_patch(Circle((cx, SENSOR_Y - 0.42), 0.52, facecolor=face,
                        edgecolor=edge, linewidth=1.4, zorder=7))
    if label:
        ch_, key, _a, gpio, _s, cname, _f, _e = CHANNELS[ch]
        ax.text(cx, SENSOR_Y + 1.72, f"Ch {ch_}  {key}", ha="center",
                va="center", fontsize=10.6, fontweight="bold", color=INK)
        ax.text(cx, SENSOR_Y + 1.12, f"{cname} pair", ha="center",
                va="center", fontsize=9.0, color=MUTED)


def draw_esp32(ax, ncols, channels, feed_3v3=None, feed_gnd=None):
    """ESP32 strip below the board with one labelled stub per signal wire."""
    x0, x1 = 0.35, ncols + 0.65
    ax.add_patch(FancyBboxPatch((x0, ESP_BOT), x1 - x0, ESP_TOP - ESP_BOT,
                                boxstyle="round,pad=0.0,rounding_size=0.25",
                                facecolor="#1d2733", edgecolor="#0b1016",
                                linewidth=1.4, zorder=3))
    ax.text(x0 + 0.45, ESP_BOT + 0.42, "ESP32-DevKitC-32E",
            ha="left", va="center", fontsize=10, fontweight="bold",
            color="#8e9aa6", zorder=6)

    for ch in channels:
        _n1, n2 = bb_columns(ch)
        _c, _k, _a, gpio, silk, _cn, face, edge = CHANNELS[ch]
        ax.add_patch(Rectangle((n2 - 0.30, ESP_TOP - 0.34), 0.60, 0.68,
                               facecolor=face, edgecolor=edge, linewidth=1.4,
                               zorder=7))
        ax.text(n2, ESP_TOP - 0.95, f'"{silk}"', ha="center", va="center",
                fontsize=10.4, fontweight="bold", color="#ffffff", zorder=7)
        ax.text(n2, ESP_TOP - 1.52, f"GPIO{gpio}", ha="center", va="center",
                fontsize=8.8, color="#9aa6b2", zorder=7)

    # 3V3 and GND feeds, drawn clear of every channel column
    f3 = FEED_3V3_X if feed_3v3 is None else feed_3v3
    fg = FEED_GND_X if feed_gnd is None else feed_gnd
    for x, col, edge, silk, rail_y, txt in (
            (f3, PWR_3V3, "#8d1c1c", "3V3", RAIL_TOP_PLUS, "red"),
            (fg, PWR_GND, "#000000", "GND", RAIL_TOP_MINUS, "black")):
        _wire(ax, [x, x], [ESP_TOP, rail_y], col, edge, lw=2.5)
        ax.add_patch(Rectangle((x - 0.30, ESP_TOP - 0.34), 0.60, 0.68,
                               facecolor=col, edgecolor=edge, linewidth=1.4,
                               zorder=7))
        ax.text(x, ESP_TOP - 0.95, f'"{silk}"', ha="center", va="center",
                fontsize=10.4, fontweight="bold", color="#ffffff", zorder=7)
        ax.text(x, ESP_TOP - 1.52, f"{txt} wire", ha="center", va="center",
                fontsize=8.8, color="#9aa6b2", zorder=7)
        _hole(ax, round(x), rail_y, face=col, edge=edge, lw=1.2, z=8)


def rail_caveat(ax, x, y, size=9.4):
    ax.text(x, y,
            "Rails: go by the printed red + line and blue - line on YOUR board.\n"
            "Some boards put the blue - line on the outside. The markings win,\n"
            "never the position.",
            ha="left", va="top", fontsize=size, color="#6b7682", style="italic")
