"""Serial ingest source (PROTOCOL.md section 5.5).

Reads the CSV fallback format from a USB serial port. This is the path that
works first in practice: firmware prints to serial long before WiFi is
configured, so the dashboard has to be fully usable from it.

pyserial is blocking, so the port is read on a worker thread and samples are
handed to the event loop with call_soon_threadsafe. `serial.serial_for_url` is
used rather than `serial.Serial`, which means a port can also be given as
`loop://` or `socket://host:port` for bench testing without a board.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time

from ..protocol import ProtocolError, parse_serial_line

log = logging.getLogger("insole.serial")


class SerialSource:
    def __init__(self, hub, port: str, baud: int = 115200,
                 default_foot: str = "left") -> None:
        self.hub = hub
        self.port = port
        self.baud = baud
        self.foot = default_foot
        self.default_foot = default_foot
        self.loop: asyncio.AbstractEventLoop | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.bad_lines = 0
        self.lines = 0
        self.last_error: str | None = None
        self._announced = False

    # ---------------- control ----------------

    def start(self) -> None:
        self.loop = asyncio.get_running_loop()
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._reader, name=f"serial-{self.port}", daemon=True
        )
        self._thread.start()

    async def stop(self) -> None:
        self._stop.set()
        if self._thread:
            await asyncio.to_thread(self._thread.join, 3.0)
            self._thread = None
        self.hub.on_disconnect(self.foot)

    # ---------------- worker thread ----------------

    def _post(self, fn, *args) -> None:
        if self.loop and not self.loop.is_closed():
            try:
                self.loop.call_soon_threadsafe(fn, *args)
            except RuntimeError:
                pass

    def _reader(self) -> None:
        try:
            import serial  # pyserial
        except ImportError:
            self.last_error = (
                "pyserial is not installed. pip install -r requirements.txt"
            )
            log.error(self.last_error)
            return

        while not self._stop.is_set():
            ser = None
            try:
                ser = serial.serial_for_url(self.port, baudrate=self.baud, timeout=1.0)
                log.info("serial open: %s @ %d", self.port, self.baud)
                self.last_error = None
                buf = []
                last_flush = time.monotonic()
                while not self._stop.is_set():
                    raw = ser.readline()
                    if not raw:
                        if buf:
                            self._flush(buf)
                            buf = []
                        continue
                    try:
                        line = raw.decode("utf-8", errors="replace")
                    except Exception:
                        self.bad_lines += 1
                        continue
                    self.lines += 1
                    try:
                        parsed = parse_serial_line(line)
                    except ProtocolError as exc:
                        self.bad_lines += 1
                        if self.bad_lines <= 5 or self.bad_lines % 200 == 0:
                            log.warning("bad serial line (#%d): %s", self.bad_lines, exc)
                        continue
                    if parsed is None:
                        continue
                    kind, payload = parsed
                    if kind == "meta":
                        foot = payload.get("foot")
                        if foot in ("left", "right"):
                            self.foot = foot
                        payload.setdefault("foot", self.foot)
                        payload.setdefault("mac", f"serial:{self.port}")
                        payload.setdefault("adc_bits", 12)
                        if buf:
                            self._flush(buf)
                            buf = []
                        self._post(self.hub.on_hello, self.foot, dict(payload), "serial")
                        self._announced = True
                        continue
                    if not self._announced:
                        # Data before any '#' header: synthesise a hello so the
                        # health panel is populated instead of blank.
                        self._post(
                            self.hub.on_hello,
                            self.foot,
                            {
                                "type": "hello",
                                "foot": self.foot,
                                "fw_version": "unknown (no # header seen)",
                                "sample_rate_hz": None,
                                "adc_bits": 12,
                                "mac": f"serial:{self.port}",
                            },
                            "serial",
                        )
                        self._announced = True
                    buf.append(payload)
                    now = time.monotonic()
                    if len(buf) >= 5 or now - last_flush > 0.05:
                        self._flush(buf)
                        buf = []
                        last_flush = now
                if buf:
                    self._flush(buf)
            except Exception as exc:
                self.last_error = f"{type(exc).__name__}: {exc}"
                log.warning("serial %s: %s - retrying in 2 s", self.port, self.last_error)
                self._post(self.hub.on_disconnect, self.foot)
                self._announced = False
                self._stop.wait(2.0)
            finally:
                if ser is not None:
                    try:
                        ser.close()
                    except Exception:
                        pass

    def _flush(self, batch: list[dict]) -> None:
        if batch:
            self._post(self.hub.ingest_samples, self.foot, list(batch), "serial")

    def status(self) -> dict:
        return {
            "port": self.port,
            "baud": self.baud,
            "foot": self.foot,
            "lines": self.lines,
            "bad_lines": self.bad_lines,
            "last_error": self.last_error,
        }
