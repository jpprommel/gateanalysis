"""Serial ingest: PROTOCOL.md section 5.5 CSV lines over a port.

pyserial's `socket://host:port` URL handler speaks the same byte stream as a
real USB serial device, so this exercises the production code path end to end
without hardware: the bridge opens the "port", the fake board writes the
contract's `#` header and `D,` lines, and the browser socket must see live
data for that foot.
"""

from __future__ import annotations

import asyncio
import json
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import websockets  # noqa: E402

from harness import Checker, Server, free_port, fresh_tmp  # noqa: E402
from server.channels import CHANNELS  # noqa: E402
from server.protocol import serial_data_line, serial_meta_line  # noqa: E402

BASE_MV = [812, 1433, 1201, 640, 310, 2104]


class FakeBoard(threading.Thread):
    """TCP listener that streams contract CSV at 100 Hz once pyserial dials in.

    Deliberately plain blocking sockets on their own thread so the fake board
    keeps streaming no matter what the test's event loop is doing.
    """

    daemon = True

    def __init__(self, port: int, foot: str = "left") -> None:
        super().__init__(name="fake-serial-board")
        self.port = port
        self.foot = foot
        self.sent = 0
        self.connected = threading.Event()
        self._stop = threading.Event()
        self._srv = socket.socket()
        self._srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._srv.bind(("127.0.0.1", port))
        self._srv.listen(2)
        self._srv.settimeout(0.5)

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self._srv.accept()
            except (TimeoutError, OSError):
                continue
            self.connected.set()
            try:
                self._stream(conn)
            except OSError:
                pass
            finally:
                conn.close()

    def _stream(self, conn) -> None:
        conn.sendall((serial_meta_line(self.foot, "2.1.0", 100) + "\n").encode())
        seq, t_ms = 7000, 1234
        nxt = time.monotonic()
        while not self._stop.is_set():
            lines = []
            for _ in range(5):
                mv = [min(3300, v + (seq % 11) * 7) for v in BASE_MV]
                lines.append(serial_data_line(seq, t_ms, mv))
                seq += 1
                t_ms += 10
                self.sent += 1
            conn.sendall(("\n".join(lines) + "\n").encode())
            nxt += 0.05
            time.sleep(max(0.0, nxt - time.monotonic()))

    def stop(self) -> None:
        self._stop.set()
        try:
            self._srv.close()
        except OSError:
            pass


async def _main(c: Checker, srv: Server, board: FakeBoard, recdir: Path) -> None:
    c.ok(board.connected.wait(timeout=12),
         "bridge opened the serial port and the board accepted the connection")

    async with websockets.connect(srv.ws("/ws/ui"), max_size=4 << 20) as ui:
        hello = json.loads(await asyncio.wait_for(ui.recv(), timeout=5))
        c.eq(hello["source_mode"], "serial", "bridge reports serial ingest mode")

        sink: dict[str, list] = {}
        t0 = time.time()
        end = t0 + 3.0
        while time.time() < end:
            try:
                msg = json.loads(await asyncio.wait_for(ui.recv(), timeout=3))
            except asyncio.TimeoutError:
                break
            sink.setdefault(msg.get("type"), []).append(msg)
        elapsed = time.time() - t0

        data = sink.get("data", [])
        c.ok(len(data) > 10, f"serial lines are relayed to the browser ({len(data)} frames)")
        c.ok(all(m["foot"] == "left" for m in data), "frames tagged with the '# foot=' value")
        samples = [s for m in data for s in m["samples"]]
        hz = len(samples) / elapsed
        c.close(hz, 100.0, 10.0, f"serial achieved rate near 100 Hz ({hz:.1f} Hz)")
        s0 = samples[0]
        c.eq(sorted(s0.keys()), ["mv", "newton", "pct", "seq", "t_host"],
             "serial samples get the same section 5.4 shape")
        c.ok(s0["t_host"] > 1_700_000_000_000, "bridge stamps the host clock on serial input")
        c.ok(all(n is None for n in s0["newton"]), "newton null before calibration")
        c.ok(s0["seq"] >= 7000, f"seq from the CSV preserved ({s0['seq']})")
        seqs = [s["seq"] for s in samples]
        c.ok(all(b == a + 1 for a, b in zip(seqs, seqs[1:])), "seq contiguous over serial")
        c.ok(any(s["mv"][0] >= 812 for s in samples), "millivolts parsed from the D lines")

        state = sink["state"][-1]["feet"]["left"]
        c.eq(state["connected"], True, "left foot shows connected over serial")
        c.eq(state["fw_version"], "2.1.0", "fw version from the '# fw=' header")
        c.eq(state["sample_rate_hz"], 100, "rate from the '# rate=' header")
        c.eq(state["source"], "serial", "state records the serial source")
        c.eq(state["dropped"], 0, "no drops on a clean serial stream")
        c.eq(sink["state"][-1]["feet"]["right"]["connected"], False,
             "right foot correctly absent with one port configured")

        # capture works identically from a serial source
        rid = "cap"
        await ui.send(json.dumps({"cmd": "start_capture", "rid": rid}))
        sid = None
        deadline = time.time() + 6
        while time.time() < deadline:
            m = json.loads(await asyncio.wait_for(ui.recv(), timeout=4))
            if m.get("rid") == rid:
                c.ok(m.get("ok"), "start_capture works with a serial source")
                sid = m.get("session_id")
                break
        await asyncio.sleep(2.5)
        await ui.send(json.dumps({"cmd": "stop_capture", "rid": "stop"}))
        deadline = time.time() + 6
        while time.time() < deadline:
            m = json.loads(await asyncio.wait_for(ui.recv(), timeout=4))
            if m.get("rid") == "stop":
                c.ok(m.get("ok"), "stop_capture works with a serial source")
                break

    left = recdir / sid / "left.csv"
    c.ok(left.is_file(), "serial capture wrote left.csv")
    rows = left.read_text().strip().split("\n")
    c.eq(rows[0].split(",")[:3], ["seq", "t_host_unix_ms", "t_board_ms"],
         "serial CSV uses the contract header")
    c.ok(len(rows) > 150, f"serial CSV has a plausible row count ({len(rows) - 1})")
    first = rows[1].split(",")
    c.ok(int(first[0]) >= 7000, "CSV seq came from the serial stream")
    c.ok(int(first[2]) >= 1234, "CSV t_board_ms came from the serial stream")
    c.eq(len(first), 15, "serial CSV row has 15 fields")
    right = recdir / sid / "right.csv"
    c.ok(right.is_file() and len(right.read_text().strip().split("\n")) == 1,
         "right.csv exists with only a header when that foot is absent")


def run() -> bool:
    c = Checker("serial ingest (PROTOCOL.md section 5.5)")
    tcp_port = free_port()
    http_port = free_port()
    recdir = fresh_tmp("rec-serial")

    board = FakeBoard(tcp_port)
    board.start()
    try:
        args = [
            "--source", "serial", "--port", str(http_port), "--host", "127.0.0.1",
            "--serial-port", f"socket://127.0.0.1:{tcp_port}",
            "--serial-foot", "left",
            "--recordings", str(recdir),
            "--calibration", str(fresh_tmp("cal-serial")),
            "--log-level", "warning",
        ]
        with Server(args, http_port) as srv:
            try:
                asyncio.run(_main(c, srv, board, recdir))
            except Exception as exc:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                c.ok(False, f"run raised {type(exc).__name__}", str(exc))
            log = srv.tail_log()
            c.ok("Traceback" not in log, "no tracebacks in the server log", log[-800:])
    finally:
        board.stop()
    return c.summary()


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
