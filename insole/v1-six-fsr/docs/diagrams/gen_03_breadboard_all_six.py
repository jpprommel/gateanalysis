"""fig03 - complete six-channel breadboard layout (one foot)."""

import os

import bb
from common import INK, MUTED, new_fig, save

HERE = os.path.dirname(os.path.abspath(__file__))
NCOLS = 23


def draw():
    fig, ax = new_fig(15.1, 18.4)
    ax.set_xlim(-1.4, 25.6)
    ax.set_ylim(-14.6, 18.0)
    ax.set_aspect("equal")

    cx = 12.1
    ax.text(cx, 17.2, "FIGURE 3  -  all six sensors on the breadboard",
            ha="center", va="center", fontsize=20, fontweight="bold", color=INK)
    ax.text(cx, 16.5,
            "One foot. Six identical dividers, three columns apart. Build them left to right, one at a time.",
            ha="center", va="center", fontsize=11.5, color=MUTED)

    bb.draw_blank_board(ax, NCOLS)
    for ch in range(6):
        bb.draw_channel(ax, ch, show_labels=False)
        bb.draw_sensor(ax, ch)
    bb.draw_esp32(ax, NCOLS, range(6))

    bb.rail_caveat(ax, -1.2, -12.9)
    ax.text(25.4, -12.9,
            "Every channel is the same five connections.\n"
            "Only the column numbers and the GPIO change.\n"
            "Each beige part is a 10 k resistor (brown-black-orange-gold).\n"
            "Rows F-J and the two bottom rails stay completely empty.",
            ha="right", va="top", fontsize=9.6, color="#6b7682", style="italic")

    save(fig, os.path.join(HERE, "fig03_breadboard_all_six.png"))


if __name__ == "__main__":
    draw()
