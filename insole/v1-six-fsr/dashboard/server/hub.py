"""The bridge hub: one authoritative clock, per-foot state, browser fan-out.

Every sample from every input source (websocket / serial / simulator) enters
through `ingest_samples`, is stamped with the host clock here, converted to
newtons + pct, queued for recording, and buffered for the next browser flush.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable, Iterable

from .calibration import ForceEngine, FootCalibration
from .channels import CHANNELS, N_CH, channel_meta
from .recorder import Recorder

log = logging.getLogger("insole.hub")

FEET = ("left", "right")

UI_FLUSH_S = 0.05      # one browser frame per 50 ms, matching the firmware batch
STATE_PUSH_S = 0.5     # health panel refresh
RATE_WINDOW = 300      # samples used for the achieved-Hz estimate
RING_SECONDS = 3.0     # raw mV kept for tare / calibration point capture
RING_LEN = int(RING_SECONDS * 120)


class FootState:
    def __init__(self, foot: str, cal_dir: Path) -> None:
        self.foot = foot
        self.cal_dir = cal_dir
        self.connected = False
        self.source = None            # "websocket" | "serial" | "simulator"
        self.fw_version: str | None = None
        self.mac: str = "unknown"
        self.sample_rate_hz: int | None = None
        self.adc_bits: int | None = None
        self.reported_channels: list[str] | None = None
        self.reported_gpio: list[int] | None = None

        self.total_samples = 0
        self.dropped = 0
        self.reboots = 0
        self.last_seq: int | None = None
        self.last_board_ms: int | None = None
        self.last_host_ms: int | None = None
        self.connected_since: float | None = None
        self.last_rx_mono: float | None = None

        self._rate_times: deque[float] = deque(maxlen=RATE_WINDOW)
        self.ring: deque[tuple[float, list[int]]] = deque(maxlen=RING_LEN)

        self.cal = FootCalibration(foot=foot)
        self.engine = ForceEngine(self.cal)
        self.cal_source: str | None = None

        # Live calibration-wizard working set: label -> list of [tared_mv, newton]
        self.cal_points: dict[str, list[list[float]]] = {c: [] for c in CHANNELS}

    # ---------------- calibration plumbing ----------------

    def load_calibration(self, mac: str | None = None) -> bool:
        mac = mac or self.mac
        cal = FootCalibration.load_for(self.cal_dir, self.foot, mac)
        if cal is None and mac != "unknown":
            cal = FootCalibration.load_for(self.cal_dir, self.foot, "unknown")
        if cal is None:
            return False
        self.cal = cal
        self.cal.foot = self.foot
        self.engine = ForceEngine(self.cal)
        for label in CHANNELS:
            self.cal_points[label] = [list(p) for p in self.cal.channels[label].points]
        self.cal_source = str(FootCalibration.path_for(self.cal_dir, self.foot, cal.mac))
        return True

    def save_calibration(self) -> str:
        self.cal.mac = self.mac
        for label in CHANNELS:
            self.cal.channels[label].points = [list(p) for p in self.cal_points[label]]
        p = self.cal.save(self.cal_dir)
        self.cal_source = str(p)
        return str(p)

    def mean_mv(self, window_s: float) -> list[float] | None:
        """Average raw mV over the last `window_s` seconds (for tare / points)."""
        if not self.ring:
            return None
        now = time.monotonic()
        rows = [mv for t, mv in self.ring if now - t <= window_s]
        if not rows:
            rows = [self.ring[-1][1]]
        n = len(rows)
        return [sum(r[i] for r in rows) / n for i in range(N_CH)]

    # ---------------- state ----------------

    @property
    def achieved_hz(self) -> float:
        if len(self._rate_times) < 5:
            return 0.0
        span = self._rate_times[-1] - self._rate_times[0]
        if span <= 0:
            return 0.0
        return (len(self._rate_times) - 1) / span

    def note_sample(self, mono: float) -> None:
        self._rate_times.append(mono)
        self.last_rx_mono = mono

    def mark_stale(self, now: float, timeout: float = 1.5) -> None:
        if self.connected and self.last_rx_mono and now - self.last_rx_mono > timeout:
            self.connected = False

    def snapshot(self) -> dict:
        cal_ok = sum(1 for c in CHANNELS if self.cal.channels[c].calibrated)
        return {
            "foot": self.foot,
            "connected": self.connected,
            "source": self.source,
            "fw_version": self.fw_version,
            "mac": self.mac,
            "sample_rate_hz": self.sample_rate_hz,
            "adc_bits": self.adc_bits,
            "achieved_hz": round(self.achieved_hz, 1),
            "total_samples": self.total_samples,
            "dropped": self.dropped,
            "reboots": self.reboots,
            "last_seq": self.last_seq,
            "last_board_ms": self.last_board_ms,
            "uptime_s": round(time.monotonic() - self.connected_since, 1)
            if self.connected_since
            else 0.0,
            "channels_calibrated": cal_ok,
            "calibration_file": self.cal_source,
            "calibration": self.cal.status(),
            "channel_meta": channel_meta(self.foot),
            "pending_points": {c: len(self.cal_points[c]) for c in CHANNELS},
            "pin_check_ok": (
                self.reported_gpio is None or self.reported_gpio == [36, 39, 34, 35, 32, 33]
            )
            and (self.reported_channels is None or self.reported_channels == list(CHANNELS)),
        }


class Hub:
    def __init__(self, cal_dir: Path, rec_dir: Path, source_mode: str) -> None:
        self.cal_dir = cal_dir
        self.rec_dir = rec_dir
        self.source_mode = source_mode
        self.feet = {f: FootState(f, cal_dir) for f in FEET}
        self.recorder = Recorder(rec_dir)
        self.browsers: set[Any] = set()
        self.sensor_sockets: dict[str, Any] = {}
        self._outbox: dict[str, list[dict]] = {f: [] for f in FEET}
        self._tasks: list[asyncio.Task] = []
        self._last_decay = time.monotonic()
        self.started_unix_ms = int(time.time() * 1000)

        for st in self.feet.values():
            if st.load_calibration():
                log.info("loaded calibration for %s from %s", st.foot, st.cal_source)

    # ---------------- lifecycle ----------------

    def start_tasks(self) -> None:
        self._tasks.append(asyncio.create_task(self._flush_loop(), name="ui-flush"))
        self._tasks.append(asyncio.create_task(self._state_loop(), name="ui-state"))

    async def stop_tasks(self) -> None:
        for t in self._tasks:
            t.cancel()
        for t in self._tasks:
            try:
                await t
            except (asyncio.CancelledError, Exception):
                pass
        self._tasks.clear()
        if self.recorder.active:
            try:
                await self.recorder.stop(self.recording_meta())
            except Exception:
                pass

    # ---------------- ingest ----------------

    def on_hello(self, foot: str, msg: dict, source: str) -> None:
        st = self.feet.get(foot)
        if st is None:
            return
        mac = str(msg.get("mac") or "unknown")
        st.source = source
        st.fw_version = msg.get("fw_version")
        st.sample_rate_hz = msg.get("sample_rate_hz")
        st.adc_bits = msg.get("adc_bits")
        ch = msg.get("channels")
        st.reported_channels = list(ch) if isinstance(ch, list) else None
        gp = msg.get("gpio")
        st.reported_gpio = list(gp) if isinstance(gp, list) else None
        st.connected = True
        st.connected_since = time.monotonic()
        st.last_rx_mono = time.monotonic()
        st.last_seq = None
        st._rate_times.clear()
        if mac != st.mac:
            st.mac = mac
            st.load_calibration(mac)
        # Keep the in-memory calibration labelled with the board that is
        # actually attached, so the snapshot written into session.json is
        # self-describing even when nothing has been calibrated yet.
        if st.cal.mac in ("", "unknown", None):
            st.cal.mac = mac
        log.info(
            "hello from %s foot: fw=%s mac=%s rate=%s (%s)",
            foot, st.fw_version, st.mac, st.sample_rate_hz, source,
        )

    def on_disconnect(self, foot: str) -> None:
        st = self.feet.get(foot)
        if st:
            st.connected = False
            log.info("%s foot disconnected", foot)

    def ingest_samples(self, foot: str, samples: Iterable[dict], source: str) -> int:
        """Stamp, convert, record and buffer a batch of raw samples.

        Each raw sample is {"seq": int, "t_ms": int, "mv": [6 ints]}.
        """
        st = self.feet.get(foot)
        if st is None:
            return 0
        if not st.connected:
            st.connected = True
            st.connected_since = st.connected_since or time.monotonic()
            st.source = st.source or source
        n = 0
        for s in samples:
            mv_raw = s.get("mv")
            if not isinstance(mv_raw, (list, tuple)) or len(mv_raw) != N_CH:
                continue
            try:
                mv = [int(round(float(v))) for v in mv_raw]
            except (TypeError, ValueError):
                continue
            seq = int(s.get("seq") or 0)
            t_board = int(s.get("t_ms") or 0)

            # --- the authoritative clock lives here and nowhere else ---
            mono = time.monotonic()
            t_host = int(time.time() * 1000)

            if st.last_seq is not None:
                if seq > st.last_seq + 1:
                    st.dropped += seq - st.last_seq - 1
                elif seq < st.last_seq:
                    st.reboots += 1
            st.last_seq = seq
            st.last_board_ms = t_board
            st.last_host_ms = t_host
            st.total_samples += 1
            st.note_sample(mono)
            st.ring.append((mono, mv))

            newton, pct, _ = st.engine.compute(mv)
            self.recorder.submit(foot, seq, t_host, t_board, mv, newton)
            # Exactly the section 5.4 sample fields. The board clock stays out
            # of the browser frame (it is in the CSV and in state.last_board_ms).
            self._outbox[foot].append(
                {"seq": seq, "t_host": t_host, "mv": mv, "newton": newton, "pct": pct}
            )
            n += 1

        # Keep the browser buffer bounded if no browser is attached.
        cap = 40
        if len(self._outbox[foot]) > cap:
            self._outbox[foot] = self._outbox[foot][-cap:]
        return n

    # ---------------- browser fan-out ----------------

    async def _flush_loop(self) -> None:
        while True:
            await asyncio.sleep(UI_FLUSH_S)
            now = time.monotonic()
            if now - self._last_decay > 1.0:
                dt = now - self._last_decay
                self._last_decay = now
                for st in self.feet.values():
                    st.engine.decay_autorange(dt)
            rec = self.recorder.active
            sid = self.recorder.session_id if rec else None
            for foot in FEET:
                batch = self._outbox[foot]
                if not batch:
                    continue
                self._outbox[foot] = []
                if not self.browsers:
                    continue
                await self.broadcast(
                    {
                        "type": "data",
                        "foot": foot,
                        "samples": batch,
                        "recording": rec,
                        "session_id": sid,
                    }
                )

    async def _state_loop(self) -> None:
        while True:
            await asyncio.sleep(STATE_PUSH_S)
            now = time.monotonic()
            for st in self.feet.values():
                st.mark_stale(now)
            if self.browsers:
                await self.broadcast(self.state_message())

    def state_message(self) -> dict:
        return {
            "type": "state",
            "source_mode": self.source_mode,
            "server_unix_ms": int(time.time() * 1000),
            "uptime_s": round((int(time.time() * 1000) - self.started_unix_ms) / 1000, 1),
            "feet": {f: self.feet[f].snapshot() for f in FEET},
            "capture": self.recorder.status(),
            "browsers": len(self.browsers),
        }

    async def broadcast(self, msg: dict) -> None:
        if not self.browsers:
            return
        text = json.dumps(msg, separators=(",", ":"))
        dead = []
        for ws in list(self.browsers):
            try:
                await ws.send_text(text)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.browsers.discard(ws)

    async def send_to_board(self, foot: str, msg: dict) -> bool:
        ws = self.sensor_sockets.get(foot)
        if ws is None:
            return False
        try:
            await ws.send_text(json.dumps(msg, separators=(",", ":")))
            return True
        except Exception:
            return False

    # ---------------- capture ----------------

    def recording_meta(self) -> dict:
        return {
            "source_mode": self.source_mode,
            "feet": {
                f: {
                    "connected": self.feet[f].connected,
                    "fw_version": self.feet[f].fw_version,
                    "mac": self.feet[f].mac,
                    "sample_rate_hz": self.feet[f].sample_rate_hz,
                    "adc_bits": self.feet[f].adc_bits,
                }
                for f in FEET
            },
            "calibration": {f: self.feet[f].cal.to_json() for f in FEET},
        }

    async def start_capture(self, session_id: str | None = None) -> dict:
        return await self.recorder.start(self.recording_meta(), session_id)

    async def stop_capture(self) -> dict:
        return await self.recorder.stop(self.recording_meta())

    # ---------------- calibration wizard ----------------

    def tare(self, foot: str, window_s: float = 1.0) -> dict:
        st = self.feet[foot]
        mean = st.mean_mv(window_s)
        if mean is None:
            return {"ok": False, "error": f"No samples from the {foot} foot yet."}
        for i, label in enumerate(CHANNELS):
            st.cal.channels[label].tare_mv = round(mean[i], 2)
        st.engine.reset_autorange()
        path = st.save_calibration()
        return {"ok": True, "tare_mv": [round(v, 2) for v in mean], "saved": path}

    def capture_point(self, foot: str, label: str, kg: float,
                      window_s: float = 0.6, mv: float | None = None) -> dict:
        if label not in CHANNELS:
            return {"ok": False, "error": f"Unknown channel {label!r}"}
        st = self.feet[foot]
        i = CHANNELS.index(label)
        if mv is not None:
            # Explicit reading: used to re-enter a point by hand, and by the
            # test suite to drive a deterministic fit.
            raw = float(mv) + st.cal.channels[label].tare_mv
            mean = [0.0] * len(CHANNELS)
            mean[i] = raw
        else:
            mean = st.mean_mv(window_s)
            if mean is None:
                return {"ok": False, "error": f"No samples from the {foot} foot yet."}
        tared = mean[i] - st.cal.channels[label].tare_mv
        newton = float(kg) * 9.80665
        if tared <= 0:
            return {
                "ok": False,
                "error": (
                    f"{label} read {mean[i]:.0f} mV, at or below its tare of "
                    f"{st.cal.channels[label].tare_mv:.0f} mV. Press the sensor "
                    "while capturing, or re-tare."
                ),
            }
        st.cal_points[label].append([round(tared, 2), round(newton, 3)])
        return {
            "ok": True,
            "label": label,
            "point": [round(tared, 2), round(newton, 3)],
            "raw_mv": round(mean[i], 1),
            "n_points": len(st.cal_points[label]),
        }

    def fit_channel(self, foot: str, label: str) -> dict:
        if label not in CHANNELS:
            return {"ok": False, "error": f"Unknown channel {label!r}"}
        st = self.feet[foot]
        st.cal.channels[label].points = [list(p) for p in st.cal_points[label]]
        res = st.cal.refit(label)
        path = st.save_calibration()
        st.engine.reset_autorange()
        c = st.cal.channels[label]
        res.update(
            {
                "label": label,
                "foot": foot,
                "saved": path,
                "points": [list(p) for p in c.points],
                "max_mv": c.max_mv,
                "tare_mv": c.tare_mv,
            }
        )
        return res

    def clear_channel(self, foot: str, label: str) -> dict:
        if label not in CHANNELS:
            return {"ok": False, "error": f"Unknown channel {label!r}"}
        st = self.feet[foot]
        st.cal_points[label] = []
        c = st.cal.channels[label]
        c.points, c.a, c.b, c.r2, c.max_mv, c.n_points = [], None, None, None, None, 0
        c.note = "cleared"
        path = st.save_calibration()
        st.engine.reset_autorange()
        return {"ok": True, "label": label, "saved": path}

    def remove_point(self, foot: str, label: str, idx: int) -> dict:
        if label not in CHANNELS:
            return {"ok": False, "error": f"Unknown channel {label!r}"}
        pts = self.feet[foot].cal_points[label]
        if not (0 <= idx < len(pts)):
            return {"ok": False, "error": "point index out of range"}
        pts.pop(idx)
        return {"ok": True, "label": label, "n_points": len(pts)}

    def reset_autorange(self, foot: str | None = None) -> dict:
        for f in ([foot] if foot else list(FEET)):
            self.feet[f].engine.reset_autorange()
        return {"ok": True}
