"""Calibration: tare, power-law fit, persistence and application.

PROTOCOL.md section 6:
  1. Tare (zero): unloaded reading per channel, subtracted from everything after.
  2. Point calibration: fit F = a * mv^b per channel, where mv is the TARED
     millivolt value (tare is "subtracted from everything after").

Stored at dashboard/calibration/<foot>_<mac>.json.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable

from .channels import CHANNELS, N_CH

# Below this tared reading a channel is treated as unloaded. FSR dividers sit in
# noise near zero and a power law with b<1 explodes there.
MIN_MV_FOR_FORCE = 8.0

# Fallback working range (mV above tare) for the 0-100 pct scale before the user
# has calibrated or loaded the foot hard enough to establish a real range.
DEFAULT_SPAN_MV = 1200.0
MIN_SPAN_MV = 300.0


def _safe_mac(mac: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", mac or "unknown").upper() or "UNKNOWN"


def fit_power_law(points: Iterable[tuple[float, float]]) -> dict:
    """Least-squares fit of F = a * mv^b via a log-log linear regression.

    `points` are (tared_mv, newton) pairs. Returns a dict with a, b, r2,
    n_points and a human-readable note. r2 is computed in FORCE space (not log
    space) because that is the error the user actually cares about.
    """
    pts = [(float(mv), float(n)) for mv, n in points]
    usable = [(mv, n) for mv, n in pts if mv > 0.0 and n > 0.0]
    dropped = len(pts) - len(usable)

    if len(usable) < 2:
        return {
            "ok": False,
            "a": None,
            "b": None,
            "r2": None,
            "n_points": len(usable),
            "dropped": dropped,
            "note": "Need at least 2 points with mv>0 and force>0.",
        }

    xs = [math.log(mv) for mv, _ in usable]
    ys = [math.log(n) for _, n in usable]
    n = len(usable)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 1e-12:
        return {
            "ok": False,
            "a": None,
            "b": None,
            "r2": None,
            "n_points": n,
            "dropped": dropped,
            "note": "All calibration points have the same mV; vary the load.",
        }
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    b = sxy / sxx
    a = math.exp(my - b * mx)

    # r2 in force space
    obs = [f for _, f in usable]
    pred = [a * (mv**b) for mv, _ in usable]
    mean_obs = sum(obs) / n
    ss_tot = sum((f - mean_obs) ** 2 for f in obs)
    ss_res = sum((f - p) ** 2 for f, p in zip(obs, pred))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 1e-12 else None

    note = ""
    if n == 2:
        note = "Only 2 points: the curve passes through both, so r2 is not meaningful."
    elif r2 is not None and r2 < 0.9:
        note = "Poor fit. Re-seat the sensor and recapture; check the load disc."
    if dropped:
        note = (f"{dropped} point(s) ignored (mv<=0 or force<=0). " + note).strip()

    return {
        "ok": True,
        "a": a,
        "b": b,
        "r2": r2,
        "n_points": n,
        "dropped": dropped,
        "note": note,
    }


@dataclass
class ChannelCal:
    tare_mv: float = 0.0
    a: float | None = None
    b: float | None = None
    r2: float | None = None
    max_mv: float | None = None
    points: list[list[float]] = field(default_factory=list)  # [[tared_mv, newton], ...]
    n_points: int = 0
    note: str = ""

    @property
    def calibrated(self) -> bool:
        return self.a is not None and self.b is not None

    def to_json(self) -> dict:
        # The four keys named in PROTOCOL.md are always present. `points` and
        # `n_points` are extra so a single channel can be re-fitted later
        # without redoing the whole foot.
        return {
            "tare_mv": round(self.tare_mv, 2),
            "a": self.a,
            "b": self.b,
            "r2": self.r2,
            "max_mv": self.max_mv,
            "n_points": self.n_points,
            "points": [[round(p[0], 2), round(p[1], 3)] for p in self.points],
            "note": self.note,
        }

    @classmethod
    def from_json(cls, d: dict) -> "ChannelCal":
        pts = [[float(p[0]), float(p[1])] for p in (d.get("points") or [])]
        return cls(
            tare_mv=float(d.get("tare_mv") or 0.0),
            a=_f(d.get("a")),
            b=_f(d.get("b")),
            r2=_f(d.get("r2")),
            max_mv=_f(d.get("max_mv")),
            points=pts,
            n_points=int(d.get("n_points") or len(pts)),
            note=str(d.get("note") or ""),
        )


def _f(v) -> float | None:
    return None if v is None else float(v)


@dataclass
class FootCalibration:
    """Calibration for one foot, plus the live auto-range used for `pct`."""

    foot: str
    mac: str = "unknown"
    created: str = ""
    channels: dict[str, ChannelCal] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for label in CHANNELS:
            self.channels.setdefault(label, ChannelCal())

    # ---------------- persistence ----------------

    @staticmethod
    def path_for(dirpath: Path, foot: str, mac: str) -> Path:
        return dirpath / f"{foot}_{_safe_mac(mac)}.json"

    def save(self, dirpath: Path) -> Path:
        dirpath.mkdir(parents=True, exist_ok=True)
        self.created = self.created or datetime.now().isoformat(timespec="seconds")
        p = self.path_for(dirpath, self.foot, self.mac)
        p.write_text(json.dumps(self.to_json(), indent=2) + "\n", encoding="utf-8")
        return p

    def to_json(self) -> dict:
        return {
            "foot": self.foot,
            "mac": self.mac,
            "created": self.created or datetime.now().isoformat(timespec="seconds"),
            "channels": {label: self.channels[label].to_json() for label in CHANNELS},
        }

    @classmethod
    def load(cls, path: Path) -> "FootCalibration":
        d = json.loads(path.read_text(encoding="utf-8"))
        cal = cls(foot=str(d.get("foot") or "left"), mac=str(d.get("mac") or "unknown"))
        cal.created = str(d.get("created") or "")
        for label, cd in (d.get("channels") or {}).items():
            if label in cal.channels and isinstance(cd, dict):
                cal.channels[label] = ChannelCal.from_json(cd)
        return cal

    @classmethod
    def load_for(cls, dirpath: Path, foot: str, mac: str) -> "FootCalibration | None":
        p = cls.path_for(dirpath, foot, mac)
        if p.is_file():
            try:
                return cls.load(p)
            except Exception:
                return None
        return None

    # ---------------- use ----------------

    def tare_vector(self) -> list[float]:
        return [self.channels[c].tare_mv for c in CHANNELS]

    def status(self) -> list[dict]:
        out = []
        for label in CHANNELS:
            c = self.channels[label]
            out.append(
                {
                    "label": label,
                    "calibrated": c.calibrated,
                    "tare_mv": round(c.tare_mv, 1),
                    "a": c.a,
                    "b": c.b,
                    "r2": c.r2,
                    "max_mv": c.max_mv,
                    "n_points": c.n_points,
                    "note": c.note,
                }
            )
        return out

    def refit(self, label: str) -> dict:
        c = self.channels[label]
        res = fit_power_law(c.points)
        if res["ok"]:
            c.a, c.b, c.r2 = res["a"], res["b"], res["r2"]
            c.n_points = res["n_points"]
            c.max_mv = max((p[0] for p in c.points), default=None)
        else:
            c.a = c.b = c.r2 = None
            c.n_points = res["n_points"]
        c.note = res["note"]
        return res


class ForceEngine:
    """Turns raw millivolts into newtons and 0-100 pct for one foot.

    Newtons require calibration; pct never does, so the heatmap works from the
    first sample. PROTOCOL.md section 6 honesty requirement: an uncalibrated
    channel yields newton=None, never a number.
    """

    def __init__(self, cal: FootCalibration) -> None:
        self.cal = cal
        self.obs_max = [MIN_SPAN_MV] * N_CH
        self.reset_autorange()

    def reset_autorange(self) -> None:
        for i, label in enumerate(CHANNELS):
            cm = self.cal.channels[label].max_mv
            base = float(cm) - self.cal.channels[label].tare_mv if cm else DEFAULT_SPAN_MV
            self.obs_max[i] = max(MIN_SPAN_MV, base)

    def span(self, i: int) -> float:
        label = CHANNELS[i]
        c = self.cal.channels[label]
        if c.max_mv:
            s = float(c.max_mv) - c.tare_mv
            if s >= MIN_SPAN_MV:
                return s
        return max(MIN_SPAN_MV, self.obs_max[i])

    def compute(self, mv: list[int]) -> tuple[list[float | None], list[float], list[float]]:
        """Return (newton, pct, mv_adj) for one sample."""
        newton: list[float | None] = []
        pct: list[float] = []
        adj: list[float] = []
        for i, label in enumerate(CHANNELS):
            c = self.cal.channels[label]
            v = float(mv[i]) - c.tare_mv
            if v < 0.0:
                v = 0.0
            adj.append(v)

            if v > self.obs_max[i]:
                self.obs_max[i] = v

            if c.calibrated:
                newton.append(round(c.a * (v**c.b), 3) if v >= MIN_MV_FOR_FORCE else 0.0)
            else:
                newton.append(None)

            p = 100.0 * v / self.span(i)
            pct.append(round(min(100.0, max(0.0, p)), 2))
        return newton, pct, adj

    def decay_autorange(self, dt: float) -> None:
        """Slowly shrink the observed range so a one-off spike does not flatten
        the heatmap forever. ~1% per second, floored."""
        if dt <= 0:
            return
        k = 0.99**dt
        for i in range(N_CH):
            self.obs_max[i] = max(MIN_SPAN_MV, self.obs_max[i] * k)
