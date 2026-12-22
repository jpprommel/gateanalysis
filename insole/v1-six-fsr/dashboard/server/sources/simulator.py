"""Simulator source: physiologically plausible plantar pressure, no hardware.

This exists so the UI can be built and demonstrated before the insoles are
assembled, and - more usefully - so that when the hardware misbehaves you can
switch to `--source sim` and tell "my dashboard is broken" apart from "my wiring
is broken".

Gait model: one bump per channel, placed where that region actually loads
during stance (Perry & Burnfield's rocker sequence) -

    heel strike -> heel          ~ 8% of the cycle
    loading     -> midfoot       ~22%
    mid-stance  -> met5          ~34%
    terminal    -> met23/met1    ~44-48%
    push-off    -> hallux        ~56%
    swing       -> everything 0  from ~64% to 100%

The two feet run 50% out of phase, which is what makes the left/right traces and
the two COP paths look like real walking.
"""

from __future__ import annotations

import asyncio
import math
import random
import time

from ..channels import CHANNELS, N_CH

FEET = ("left", "right")
PATTERNS = ("walk", "calfraise", "stand")

TARE_MV = 95.0          # matches the PROTOCOL.md calibration example
RAIL_MV = 3300.0
SPAN_MV = 2450.0

# (centre_phase, sigma, amplitude) per channel, in gait-cycle fraction.
_BUMPS = {
    "hallux":  (0.565, 0.065, 0.78),
    "met1":    (0.480, 0.095, 0.92),
    "met23":   (0.445, 0.105, 1.00),
    "met5":    (0.345, 0.110, 0.62),
    "midfoot": (0.225, 0.100, 0.52),
    "heel":    (0.085, 0.070, 1.00),
}

# Per-channel FSR sensitivity: a heel sensor sees far more load than the arch.
_SENS = {
    "hallux": 0.55, "met1": 0.85, "met23": 1.00,
    "met5": 0.62, "midfoot": 0.42, "heel": 1.00,
}

# A deliberate, small left/right asymmetry. The user's own video session found
# the right foot more toed-out with less mid-stance dorsiflexion, which shows up
# as more lateral forefoot load; reproducing it makes the demo honest about what
# an asymmetry looks like on this display.
_ASYM = {
    "left":  {"met5": 0.90, "met1": 1.05, "heel": 1.04},
    "right": {"met5": 1.18, "met1": 0.94, "heel": 0.94},
}

STANCE_END = 0.64


def _gate(phase: float) -> float:
    """Smooth 0..1 stance window; abrupt at heel strike, tapered at toe-off."""
    if phase < 0.0 or phase > STANCE_END:
        return 0.0
    if phase < 0.012:
        return phase / 0.012
    if phase > STANCE_END - 0.06:
        return max(0.0, (STANCE_END - phase) / 0.06)
    return 1.0


def _walk_activation(phase: float, foot: str, amp_jitter: float) -> list[float]:
    g = _gate(phase)
    out = []
    for label in CHANNELS:
        c, s, a = _BUMPS[label]
        d = phase - c
        v = a * math.exp(-0.5 * (d / s) ** 2) * g
        v *= _ASYM[foot].get(label, 1.0) * amp_jitter
        out.append(max(0.0, v))
    return out


def _calfraise_activation(phase: float, foot: str, amp_jitter: float) -> list[float]:
    """Slow heel rise and lower. Both feet in phase, which is the point."""
    rise = 0.5 - 0.5 * math.cos(2 * math.pi * phase)  # 0 down, 1 fully up
    body = 0.55 + 0.45 * rise                          # forefoot takes more as you rise
    vals = {
        "heel": max(0.0, 0.85 * (1.0 - rise * 1.25)),
        "midfoot": max(0.0, 0.40 * (1.0 - rise)),
        "met5": 0.35 + 0.35 * rise,
        "met23": 0.45 + 0.50 * rise,
        "met1": 0.40 + 0.50 * rise,
        "hallux": 0.15 + 0.60 * rise,
    }
    return [max(0.0, vals[c] * body * _ASYM[foot].get(c, 1.0) * amp_jitter)
            for c in CHANNELS]


def _stand_activation(phase: float, foot: str, amp_jitter: float) -> list[float]:
    """Quiet stance with slow postural sway."""
    sway = math.sin(2 * math.pi * phase) * 0.12
    base = {"heel": 0.55, "midfoot": 0.22, "met5": 0.26,
            "met23": 0.34, "met1": 0.30, "hallux": 0.10}
    return [max(0.0, (base[c] + (sway if c == "heel" else -sway * 0.6))
                * _ASYM[foot].get(c, 1.0) * amp_jitter)
            for c in CHANNELS]


_ACT = {
    "walk": _walk_activation,
    "calfraise": _calfraise_activation,
    "stand": _stand_activation,
}


class Simulator:
    """Generates contract-shaped batches for both feet at `rate` Hz."""

    def __init__(self, hub, rate_hz: int = 100, batch_ms: int = 50,
                 pattern: str = "walk", cycle_s: float = 1.10,
                 feet: tuple[str, ...] = FEET, seed: int | None = 7) -> None:
        self.hub = hub
        self.rate_hz = rate_hz
        self.batch_ms = batch_ms
        self.pattern = pattern if pattern in PATTERNS else "walk"
        self.cycle_s = cycle_s
        self.feet = feet
        self.rng = random.Random(seed)
        self.seq = {f: 0 for f in feet}
        self._task: asyncio.Task | None = None
        self._t0 = time.monotonic()
        self._cycle_n = {f: -1 for f in feet}
        self._amp_jitter = {f: 1.0 for f in feet}
        self._period = {f: cycle_s for f in feet}

    def set_pattern(self, pattern: str) -> bool:
        if pattern not in PATTERNS:
            return False
        self.pattern = pattern
        return True

    def _hello(self, foot: str) -> dict:
        tail = "AA" if foot == "left" else "BB"
        return {
            "type": "hello",
            "foot": foot,
            "fw_version": "sim-1.0.0",
            "sample_rate_hz": self.rate_hz,
            "adc_bits": 12,
            "channels": list(CHANNELS),
            "gpio": [36, 39, 34, 35, 32, 33],
            "mac": f"02:00:00:00:00:{tail}",
        }

    def _sample_mv(self, foot: str, t: float) -> list[int]:
        period = self._period[foot]
        offset = 0.0 if (foot == "left" or self.pattern != "walk") else 0.5
        if self.pattern == "calfraise":
            period = 3.0
        elif self.pattern == "stand":
            period = 9.0
        raw = t / period + offset
        cyc = int(raw)
        phase = raw - cyc
        if cyc != self._cycle_n[foot]:
            self._cycle_n[foot] = cyc
            self._amp_jitter[foot] = 1.0 + self.rng.gauss(0, 0.055)
            self._period[foot] = self.cycle_s * (1.0 + self.rng.gauss(0, 0.03))

        act = _ACT[self.pattern](phase, foot, self._amp_jitter[foot])
        mv = []
        for i in range(N_CH):
            v = TARE_MV + SPAN_MV * _SENS[CHANNELS[i]] * act[i]
            v += self.rng.gauss(0, 3.5)                       # ADC + FSR noise
            if act[i] > 0.02:
                v += self.rng.gauss(0, 9.0) * act[i]          # load-dependent noise
            mv.append(int(max(0.0, min(RAIL_MV, v))))
        return mv

    async def run(self) -> None:
        for foot in self.feet:
            self.hub.on_hello(foot, self._hello(foot), "simulator")
        per_batch = max(1, round(self.rate_hz * self.batch_ms / 1000.0))
        dt = 1.0 / self.rate_hz
        next_batch = time.monotonic()
        emitted = {f: 0 for f in self.feet}
        try:
            while True:
                next_batch += self.batch_ms / 1000.0
                sleep = next_batch - time.monotonic()
                if sleep > 0:
                    await asyncio.sleep(sleep)
                else:
                    next_batch = time.monotonic()
                for foot in self.feet:
                    batch = []
                    for _ in range(per_batch):
                        n = emitted[foot]
                        t = n * dt
                        self.seq[foot] += 1
                        batch.append(
                            {
                                "seq": self.seq[foot],
                                "t_ms": int(round(t * 1000)),
                                "mv": self._sample_mv(foot, t),
                            }
                        )
                        emitted[foot] = n + 1
                    self.hub.ingest_samples(foot, batch, "simulator")
        except asyncio.CancelledError:
            for foot in self.feet:
                self.hub.on_disconnect(foot)
            raise

    def start(self) -> asyncio.Task:
        self._task = asyncio.create_task(self.run(), name="simulator")
        return self._task

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
