"""Recording sessions.

PROTOCOL.md section 7: on start, open recordings/<session_id>/ and write
  left.csv, right.csv  -- one row per sample:
      seq,t_host_unix_ms,t_board_ms,hallux_mv,...,heel_mv,hallux_n,...,heel_n
  session.json         -- start/stop time, firmware versions, calibration
                          snapshot actually used, sample counts, dropped counts.

All file I/O happens on a worker thread via asyncio.to_thread, driven by a
bounded queue, so the sample path never blocks the event loop.
"""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from .channels import CHANNELS, GPIO

FEET = ("left", "right")

CSV_HEADER = (
    ["seq", "t_host_unix_ms", "t_board_ms"]
    + [f"{c}_mv" for c in CHANNELS]
    + [f"{c}_n" for c in CHANNELS]
)

_QUEUE_MAX = 20000  # ~200 s of 100 Hz samples before back-pressure


def new_session_id() -> str:
    """PROTOCOL.md example session_id is '2026-02-14T10-31-02' (local time)."""
    return datetime.now().strftime("%Y-%m-%dT%H-%M-%S")


def _fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.3f}".rstrip("0").rstrip(".") or "0"
    return str(v)


class _FootWriter:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.queue: asyncio.Queue[list | None] = asyncio.Queue(maxsize=_QUEUE_MAX)
        self.rows_written = 0
        self.rows_overflowed = 0
        self._task: asyncio.Task | None = None
        self._fh = None

    async def open(self) -> None:
        def _open():
            fh = self.path.open("w", encoding="utf-8", newline="\n")
            fh.write(",".join(CSV_HEADER) + "\n")
            return fh

        self._fh = await asyncio.to_thread(_open)
        self._task = asyncio.create_task(self._drain(), name=f"rec-{self.path.stem}")

    def submit(self, row: list) -> None:
        try:
            self.queue.put_nowait(row)
        except asyncio.QueueFull:
            self.rows_overflowed += 1

    async def _drain(self) -> None:
        buf: list[str] = []
        stop = False
        while not stop:
            item = await self.queue.get()
            if item is None:
                stop = True
            else:
                buf.append(",".join(_fmt(v) for v in item))
                self.rows_written += 1
            # Opportunistically coalesce whatever else is queued.
            while not stop and not self.queue.empty():
                nxt = self.queue.get_nowait()
                if nxt is None:
                    stop = True
                    break
                buf.append(",".join(_fmt(v) for v in nxt))
                self.rows_written += 1
            if buf and (stop or len(buf) >= 50):
                chunk = "\n".join(buf) + "\n"
                buf.clear()
                await asyncio.to_thread(self._fh.write, chunk)
            if not stop:
                await asyncio.sleep(0.05)
        if buf:
            await asyncio.to_thread(self._fh.write, "\n".join(buf) + "\n")
        await asyncio.to_thread(self._fh.close)

    async def close(self) -> None:
        if self._task is None:
            return
        await self.queue.put(None)
        try:
            await asyncio.wait_for(self._task, timeout=10.0)
        except asyncio.TimeoutError:
            self._task.cancel()


class Recorder:
    """One capture session at a time."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.active = False
        self.session_id: str | None = None
        self.dir: Path | None = None
        self.started_unix_ms: int | None = None
        self.started_mono: float | None = None
        self.writers: dict[str, _FootWriter] = {}
        self.meta_at_start: dict = {}
        self.counts: dict[str, int] = {f: 0 for f in FEET}
        self.seq_first: dict[str, int | None] = {f: None for f in FEET}
        self.seq_last: dict[str, int | None] = {f: None for f in FEET}
        self.dropped: dict[str, int] = {f: 0 for f in FEET}

    @property
    def elapsed_s(self) -> float:
        if not self.active or self.started_mono is None:
            return 0.0
        return time.monotonic() - self.started_mono

    async def start(self, meta: dict, session_id: str | None = None) -> dict:
        if self.active:
            raise RuntimeError("A capture is already running")
        sid = session_id or new_session_id()
        d = self.root / sid
        n = 1
        while d.exists():
            n += 1
            d = self.root / f"{sid}_{n}"
            sid = d.name
        await asyncio.to_thread(d.mkdir, 0o777, True, True)

        self.session_id = sid
        self.dir = d
        self.started_unix_ms = int(time.time() * 1000)
        self.started_mono = time.monotonic()
        self.counts = {f: 0 for f in FEET}
        self.seq_first = {f: None for f in FEET}
        self.seq_last = {f: None for f in FEET}
        self.dropped = {f: 0 for f in FEET}
        self.meta_at_start = meta
        self.writers = {}
        for foot in FEET:
            w = _FootWriter(d / f"{foot}.csv")
            await w.open()
            self.writers[foot] = w
        self.active = True
        return self.status()

    def submit(self, foot: str, seq: int, t_host_ms: int, t_board_ms: int,
               mv: list[int], newton: list) -> None:
        if not self.active:
            return
        w = self.writers.get(foot)
        if w is None:
            return
        w.submit([seq, t_host_ms, t_board_ms] + list(mv) + list(newton))
        self.counts[foot] += 1
        if self.seq_first[foot] is None:
            self.seq_first[foot] = seq
        else:
            prev = self.seq_last[foot]
            if prev is not None and seq > prev + 1:
                self.dropped[foot] += seq - prev - 1
        self.seq_last[foot] = seq

    async def stop(self, meta: dict) -> dict:
        if not self.active:
            raise RuntimeError("No capture is running")
        self.active = False
        stopped_unix_ms = int(time.time() * 1000)
        duration = (stopped_unix_ms - (self.started_unix_ms or stopped_unix_ms)) / 1000.0
        for w in self.writers.values():
            await w.close()

        feet_block = {}
        for foot in FEET:
            start_info = (self.meta_at_start.get("feet") or {}).get(foot, {})
            end_info = (meta.get("feet") or {}).get(foot, {})
            w = self.writers.get(foot)
            samples = self.counts[foot]
            feet_block[foot] = {
                "csv": f"{foot}.csv",
                "samples_written": samples,
                "rows_dropped_by_writer": w.rows_overflowed if w else 0,
                "dropped_samples": self.dropped[foot],
                "seq_first": self.seq_first[foot],
                "seq_last": self.seq_last[foot],
                "achieved_hz": round(samples / duration, 2) if duration > 0 else 0.0,
                "connected_at_start": bool(start_info.get("connected")),
                "connected_at_stop": bool(end_info.get("connected")),
                "fw_version": end_info.get("fw_version") or start_info.get("fw_version"),
                "mac": end_info.get("mac") or start_info.get("mac"),
                "sample_rate_hz": end_info.get("sample_rate_hz")
                or start_info.get("sample_rate_hz"),
                "adc_bits": end_info.get("adc_bits") or start_info.get("adc_bits"),
                "calibration": (meta.get("calibration") or {}).get(foot),
            }

        doc = {
            "session_id": self.session_id,
            "protocol_version": "1.0",
            "generator": "insole-dashboard bridge",
            "source_mode": meta.get("source_mode"),
            "started_unix_ms": self.started_unix_ms,
            "started_utc": datetime.fromtimestamp(
                (self.started_unix_ms or 0) / 1000, timezone.utc
            ).isoformat(),
            "started_local": datetime.fromtimestamp(
                (self.started_unix_ms or 0) / 1000
            ).isoformat(timespec="seconds"),
            "stopped_unix_ms": stopped_unix_ms,
            "stopped_utc": datetime.fromtimestamp(
                stopped_unix_ms / 1000, timezone.utc
            ).isoformat(),
            "duration_s": round(duration, 3),
            "channels": list(CHANNELS),
            "gpio": list(GPIO),
            "csv_columns": CSV_HEADER,
            "notes": (
                "t_host_unix_ms is the bridge's receive clock and is the "
                "authoritative time base for left/right comparison. t_board_ms "
                "is the ESP32's own millis() and is only useful for detecting "
                "gaps and jitter. Empty *_n cells mean that channel was not "
                "calibrated, so no newton value exists."
            ),
            "feet": feet_block,
        }

        path = self.dir / "session.json"
        await asyncio.to_thread(
            path.write_text, json.dumps(doc, indent=2) + "\n", "utf-8"
        )
        out = {
            "session_id": self.session_id,
            "dir": str(self.dir),
            "duration_s": doc["duration_s"],
            "samples": {f: self.counts[f] for f in FEET},
            "dropped": dict(self.dropped),
        }
        self.writers = {}
        return out

    def status(self) -> dict:
        return {
            "recording": self.active,
            "session_id": self.session_id if self.active else None,
            "elapsed_s": round(self.elapsed_s, 2),
            "samples": {f: self.counts[f] for f in FEET},
            "dropped": dict(self.dropped),
        }

    def list_sessions(self) -> list[dict]:
        out = []
        if not self.root.is_dir():
            return out
        for d in sorted(self.root.iterdir(), reverse=True):
            if not d.is_dir():
                continue
            item = {"session_id": d.name, "has_session_json": False}
            sj = d / "session.json"
            if sj.is_file():
                try:
                    doc = json.loads(sj.read_text(encoding="utf-8"))
                    item.update(
                        {
                            "has_session_json": True,
                            "started_local": doc.get("started_local"),
                            "duration_s": doc.get("duration_s"),
                            "source_mode": doc.get("source_mode"),
                            "samples": {
                                f: (doc.get("feet", {}).get(f, {}) or {}).get(
                                    "samples_written", 0
                                )
                                for f in FEET
                            },
                            "dropped": {
                                f: (doc.get("feet", {}).get(f, {}) or {}).get(
                                    "dropped_samples", 0
                                )
                                for f in FEET
                            },
                        }
                    )
                except Exception as exc:  # pragma: no cover - defensive
                    item["error"] = str(exc)
            else:
                item["note"] = "incomplete (no session.json) - capture may have crashed"
            for f in FEET:
                p = d / f"{f}.csv"
                item[f"{f}_bytes"] = p.stat().st_size if p.is_file() else 0
            out.append(item)
        return out[:100]
