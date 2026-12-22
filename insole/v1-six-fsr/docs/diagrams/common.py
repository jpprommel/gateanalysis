"""Shared style + data for all insole build-manual diagrams.

Everything here is derived from insole/v1-six-fsr/PROTOCOL.md (the binding contract).
If PROTOCOL.md changes, change this file and re-run make_all.py.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

DPI = 170

# ---------------------------------------------------------------- palette ----
INK = "#14181d"
MUTED = "#8a949e"
FAINT = "#d6dbe0"
PAPER = "#ffffff"
PANEL = "#f4f6f8"
BOARD = "#1d2733"
RAIL_RED = "#d22b2b"
RAIL_BLUE = "#2b63d2"
ACCENT = "#e4572e"

# ------------------------------------------------- contract channel map ------
# PROTOCOL.md section 2. Channel order is FIXED:
#   [hallux, met1, met23, met5, midfoot, heel]
#
# "silk" is what is actually PRINTED ON THE BOARD. Verified against a photo of
# the user's own board: every pin is printed as a PLAIN GPIO NUMBER. There is
# no A0-A5, and this revision does NOT print VP/VN -- GPIO36 and GPIO39 are
# printed simply as "36" and "39".
CHANNELS = [
    # ch, key,       anatomy,                    gpio,  silk,   colour name, hex,       edge
    (0, "hallux", "Big toe pad", 36, "36", "White", "#ffffff", "#5a636c"),
    (1, "met1", "1st metatarsal head", 39, "39", "Yellow", "#f2c21c", "#a8850a"),
    (2, "met23", "2nd-3rd metatarsal heads", 34, "34", "Green", "#2e9e52", "#1b6333"),
    (3, "met5", "5th metatarsal head", 35, "35", "Blue", "#2b7fd2", "#19528c"),
    (4, "midfoot", "Midfoot / lateral arch", 32, "32", "Purple", "#8a4fc4", "#5b2f86"),
    (5, "heel", "Heel centre (calcaneus)", 33, "33", "Grey", "#8d949b", "#565c62"),
]

# Position of each sensor pin counted down the LEFT column from the top.
# On this board the six sensor pins are six CONSECUTIVE pins.
SILK_ALT = {
    36: "3rd pin down the left column",
    39: "4th pin down the left column",
    34: "5th pin down the left column",
    35: "6th pin down the left column",
    32: "7th pin down the left column",
    33: "8th pin down the left column",
}

CH_KEY = {c[1]: c for c in CHANNELS}

# Power wiring convention (NOT specified by the contract -- standard practice,
# stated explicitly in the manual so it is never ambiguous).
PWR_3V3 = "#d22b2b"  # red
PWR_GND = "#1a1a1a"  # black


def ch_face(ch):
    return CHANNELS[ch][6]


def ch_edge(ch):
    return CHANNELS[ch][7]


# --------------------------------------------- ESP32-DevKitC-32E pinout ------
# 38-pin ESP32-DevKitC-32E (ESP32-WROOM-32E module, USB-C), viewed from the top
# with the antenna UP and the USB-C socket DOWN.
# Silkscreen order read directly from a photograph of the user's own board --
# this is the authority, not a datasheet. Every pad is a plain number.
# Each entry: (silkscreen label, role)
#   role: "sensor:<ch>", "3v3", "gnd", "flash", "other"
LEFT_PINS = [
    ("3V3", "3v3"),
    ("EN", "other"),
    ("36", "sensor:0"),
    ("39", "sensor:1"),
    ("34", "sensor:2"),
    ("35", "sensor:3"),
    ("32", "sensor:4"),
    ("33", "sensor:5"),
    ("25", "other"),
    ("26", "other"),
    ("27", "other"),
    ("14", "other"),
    ("12", "other"),
    ("GND", "gnd"),
    ("13", "other"),
    ("9", "flash"),
    ("10", "flash"),
    ("11", "flash"),
    ("5V", "other"),
]

RIGHT_PINS = [
    ("GND", "gnd"),
    ("23", "other"),
    ("22", "other"),
    ("1", "other"),
    ("3", "other"),
    ("21", "other"),
    ("GND", "gnd"),
    ("19", "other"),
    ("18", "other"),
    ("5", "other"),
    ("17", "other"),
    ("16", "other"),
    ("4", "other"),
    ("0", "other"),
    ("2", "other"),
    ("15", "other"),
    ("8", "flash"),
    ("7", "flash"),
    ("6", "flash"),
]


# ------------------------------------------------- breadboard geometry -------
# Column pair used by each channel on the solderless breadboard.
#   n1 = top of the divider (goes to the + rail)
#   n2 = divider midpoint  (10k to - rail, signal wire to the GPIO)
def bb_columns(ch):
    n1 = 2 + 3 * ch
    return n1, n1 + 1


BB_RAIL_PLUS_X = 19.3  # column where the 3V3 feed wire lands
BB_RAIL_MINUS_X = 20.2  # column where the GND feed wire lands


# ------------------------------------------------------------- helpers -------
def new_fig(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    fig.patch.set_facecolor(PAPER)
    ax.set_facecolor(PAPER)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    return fig, ax


def save(fig, path):
    fig.savefig(path, dpi=DPI, facecolor=PAPER, bbox_inches="tight", pad_inches=0.28)
    plt.close(fig)
    print("wrote", path)


def title(ax, x, y, text, size=19):
    ax.text(x, y, text, ha="center", va="center", fontsize=size,
            fontweight="bold", color=INK)


def subtitle(ax, x, y, text, size=11.5, color=None, ha="center", style="normal"):
    ax.text(x, y, text, ha=ha, va="center", fontsize=size,
            color=color or MUTED, style=style)


def swatch(ax, x, y, ch, r=0.0, w=0.5, h=0.3):
    """Small filled rectangle in a channel's contract wire colour."""
    ax.add_patch(plt.Rectangle((x, y), w, h, facecolor=ch_face(ch),
                               edgecolor=ch_edge(ch), linewidth=1.3, zorder=5))
