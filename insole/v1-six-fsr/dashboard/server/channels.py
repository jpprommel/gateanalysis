"""Fixed channel map from PROTOCOL.md section 2.

Channel order is ALWAYS [hallux, met1, met23, met5, midfoot, heel].
Nothing in this package may reorder it.
"""

from __future__ import annotations

CHANNELS: tuple[str, ...] = ("hallux", "met1", "met23", "met5", "midfoot", "heel")
N_CH = len(CHANNELS)

GPIO: tuple[int, ...] = (36, 39, 34, 35, 32, 33)

ANATOMY: tuple[str, ...] = (
    "Big toe pad",
    "1st metatarsal head",
    "2nd-3rd metatarsal heads",
    "5th metatarsal head",
    "Midfoot / lateral arch",
    "Heel centre (calcaneus)",
)

# PROTOCOL.md wire colours, as hex for the UI. Keeping these identical to the
# physical wire colours means a trace on screen can be traced to a wire in hand.
WIRE_COLOUR_NAME: tuple[str, ...] = (
    "White",
    "Yellow",
    "Green",
    "Blue",
    "Purple",
    "Grey",
)
WIRE_COLOUR_HEX: tuple[str, ...] = (
    "#f1f3f5",
    "#ffd60a",
    "#35c759",
    "#3b82f6",
    "#b06cf5",
    "#9aa0a6",
)

# Sensor positions in a normalised RIGHT-foot frame, used for centre of pressure
# and for placing the heat sources in both the 2D and 3D views.
#   x: -1 .. +1 across the foot. Negative is MEDIAL (big-toe side) for a right
#      foot seen from above with the toes pointing away from the viewer.
#   y:  0 .. 1 from the back of the heel to the tip of the toes.
# Mirror x for the left foot.
POS_RIGHT: tuple[tuple[float, float], ...] = (
    (-0.55, 0.930),  # hallux
    (-0.47, 0.755),  # met1
    (-0.05, 0.780),  # met23
    (0.45, 0.700),   # met5
    (0.40, 0.450),   # midfoot
    (-0.02, 0.120),  # heel
)

# Physical scale used to turn the normalised frame into millimetres so that the
# reported COP has real units. 260 mm long / 90 mm wide is a men's US ~10 foot.
FOOT_LENGTH_MM = 260.0
FOOT_HALFWIDTH_MM = 45.0


def positions(foot: str) -> tuple[tuple[float, float], ...]:
    """Normalised sensor positions for the given foot."""
    if foot == "left":
        return tuple((-x, y) for x, y in POS_RIGHT)
    return POS_RIGHT


def channel_meta(foot: str) -> list[dict]:
    """Everything the browser needs to render one foot's channels."""
    pos = positions(foot)
    return [
        {
            "index": i,
            "label": CHANNELS[i],
            "anatomy": ANATOMY[i],
            "gpio": GPIO[i],
            "wire": WIRE_COLOUR_NAME[i],
            "colour": WIRE_COLOUR_HEX[i],
            "x": pos[i][0],
            "y": pos[i][1],
        }
        for i in range(N_CH)
    ]


def index_of(label: str) -> int:
    return CHANNELS.index(label)
