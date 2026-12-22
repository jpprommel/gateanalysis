"""End-to-end capture check against the real server, with file inspection.

This is the check that answers 'did Start/Stop actually write a usable
recording?'. It starts a real simulator-backed server, drives Start and Stop
over the browser's own WebSocket command channel, then opens the files on disk
and validates them column by column against PROTOCOL.md section 7.
"""

from __future__ import annotations

import asyncio
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import websockets  # noqa: E402

from harness import Checker, Server, free_port, fresh_tmp  # noqa: E402
from server.channels import CHANNELS  # noqa: E402

EXPECTED_COLUMNS = (
    ["seq", "t_host_unix_ms", "t_board_ms"]
    + [f"{c}_mv" for c in CHANNELS]
    + [f"{c}_n" for c in CHANNELS]
)

CAPTURE_SECONDS = 5.0


async def drive(port: int) -> tuple[dict, dict]:
    """Start a capture, let it run, stop it. Returns (start_ack, stop_ack)."""
    url = f"ws://127.0.0.1:{port}/ws/ui"
    async with websockets.connect(url) as ws:
        async def wait_ack(cmd: str, timeout: float = 5.0) -> dict:
            loop = asyncio.get_running_loop()
            deadline = loop.time() + timeout
            while loop.time() < deadline:
                msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=3))
                if msg.get("type") == "ack" and msg.get("cmd") == cmd:
                    return msg
            raise TimeoutError(f"no ack for {cmd}")

        # Let the simulator spin up so the capture does not start on a cold hub.
        await asyncio.sleep(1.0)
        await ws.send(json.dumps({
            "cmd": "start_capture", "notes": "test_capture_e2e"}))
        start = await wait_ack("start_capture")

        # Keep draining so the server's send queue cannot back up on us.
        loop = asyncio.get_running_loop()
        deadline = loop.time() + CAPTURE_SECONDS
        while loop.time() < deadline:
            try:
                await asyncio.wait_for(ws.recv(), timeout=1.0)
            except asyncio.TimeoutError:
                pass

        await ws.send(json.dumps({"cmd": "stop_capture"}))
        stop = await wait_ack("stop_capture")
        return start, stop


def check_csv(c: Checker, path: Path, foot: str) -> None:
    with path.open(newline="") as fh:
        rows = list(csv.reader(fh))

    c.ok(len(rows) > 2, f"{foot}.csv has rows ({len(rows) - 1} data rows)")
    c.eq(rows[0], EXPECTED_COLUMNS, f"{foot}.csv header matches the contract")
    c.eq(len(rows[0]), 15, f"{foot}.csv has 15 columns")

    body = rows[1:]
    seqs = [int(r[0]) for r in body]
    c.ok(all(b > a for a, b in zip(seqs, seqs[1:])),
         f"{foot}.csv seq is strictly increasing")

    hosts = [int(r[1]) for r in body]
    c.ok(all(b >= a for a, b in zip(hosts, hosts[1:])),
         f"{foot}.csv t_host_unix_ms is non-decreasing")
    c.ok(hosts[0] > 1_600_000_000_000,
         f"{foot}.csv t_host_unix_ms looks like Unix ms ({hosts[0]})")
    span_s = (hosts[-1] - hosts[0]) / 1000.0
    c.close(span_s, CAPTURE_SECONDS, 1.5,
            f"{foot}.csv host-clock span is about the capture length "
            f"({span_s:.2f} s)")

    boards = [int(r[2]) for r in body]
    c.ok(all(b > a for a, b in zip(boards, boards[1:])),
         f"{foot}.csv t_board_ms is increasing")

    mv_cols = list(zip(*[[float(v) for v in r[3:9]] for r in body]))
    for i, label in enumerate(CHANNELS):
        col = mv_cols[i]
        c.ok(all(0 <= v <= 3300 for v in col),
             f"{foot}.{label}_mv stays inside the ADC range "
             f"({min(col):.0f}-{max(col):.0f} mV)")
    c.ok(max(max(col) for col in mv_cols) > 200,
         f"{foot}.csv contains real loading, not just noise")

    # Uncalibrated run: every newton cell must be empty, never 0.
    n_cells = {r[j] for r in body for j in range(9, 15)}
    c.eq(n_cells, {""},
         f"{foot}.csv newton columns are empty while uncalibrated "
         "(never a fabricated 0)")


def check_session(c: Checker, path: Path, session_id: str) -> None:
    doc = json.loads(path.read_text())

    c.eq(doc.get("session_id"), session_id, "session.json session_id matches")
    c.eq(doc.get("channels"), list(CHANNELS), "session.json channel order")
    c.eq(doc.get("csv_columns"), EXPECTED_COLUMNS, "session.json csv_columns")
    c.eq(doc.get("gpio"), [36, 39, 34, 35, 32, 33], "session.json gpio map")
    c.eq(doc.get("protocol_version"), "1.0", "session.json protocol_version")
    c.eq(doc.get("source_mode"), "sim", "session.json source_mode")
    c.ok(isinstance(doc.get("duration_s"), (int, float))
         and doc["duration_s"] > 1, "session.json duration_s is sane")
    for key in ("started_unix_ms", "started_utc", "started_local",
                "stopped_unix_ms", "stopped_utc", "notes"):
        c.ok(key in doc, f"session.json has {key}")
    c.ok(doc["stopped_unix_ms"] > doc["started_unix_ms"],
         "session.json stop is after start")

    for foot in ("left", "right"):
        blk = doc["feet"][foot]
        c.ok(blk["samples_written"] > 100,
             f"session.json {foot} samples_written={blk['samples_written']}")
        c.eq(blk["rows_dropped_by_writer"], 0,
             f"session.json {foot} writer dropped nothing")
        c.eq(blk["dropped_samples"], 0,
             f"session.json {foot} no dropped samples")
        c.close(blk["achieved_hz"], 100.0, 6.0,
                f"session.json {foot} achieved_hz={blk['achieved_hz']}")
        c.eq(blk["seq_last"] - blk["seq_first"] + 1, blk["samples_written"],
             f"session.json {foot} seq range matches the row count")
        c.ok(blk["fw_version"], f"session.json {foot} records fw_version")

        cal = blk["calibration"]
        c.ok(isinstance(cal, dict) and "channels" in cal,
             f"session.json {foot} embeds the calibration in effect")
        c.eq(sorted(cal["channels"]), sorted(CHANNELS),
             f"session.json {foot} calibration covers all six channels")
        c.eq(cal.get("mac"), blk["mac"],
             f"session.json {foot} calibration snapshot is labelled with the "
             f"attached board ({cal.get('mac')})")
        c.ok(all(ch["a"] is None for ch in cal["channels"].values()),
             f"session.json {foot} honestly records 'no fit' for every channel")


def run() -> bool:
    c = Checker("capture end to end (sim -> files on disk)")
    port = free_port()
    rec_dir = fresh_tmp("rec-e2e")
    args = ["--source", "sim", "--port", str(port), "--host", "127.0.0.1",
            "--recordings", str(rec_dir),
            "--calibration", str(fresh_tmp("cal-e2e")),
            "--log-level", "warning"]

    with Server(args, port) as srv:
        start, stop = asyncio.run(drive(port))

        c.ok(start.get("ok") is True, "start_capture acked ok")
        session_id = start.get("session_id")
        c.ok(bool(session_id), f"start_capture returned a session_id ({session_id})")
        c.ok(stop.get("ok") is True, "stop_capture acked ok")
        c.eq(stop.get("session_id"), session_id,
             "stop_capture reports the same session_id")
        res = stop.get("result") or {}
        c.ok(res.get("samples", {}).get("left", 0) > 100,
             f"stop_capture reports left samples ({res.get('samples')})")
        c.ok(isinstance(stop.get("recordings"), list) and stop["recordings"],
             "stop_capture returns the updated recordings list")

        out = rec_dir / session_id
        c.ok(out.is_dir(), f"recording directory exists ({out.name})")
        for name in ("left.csv", "right.csv", "session.json"):
            c.ok((out / name).is_file(), f"{name} was written")

        if (out / "left.csv").is_file():
            check_csv(c, out / "left.csv", "left")
            check_csv(c, out / "right.csv", "right")
        if (out / "session.json").is_file():
            check_session(c, out / "session.json", session_id)

        c.ok("Traceback" not in srv.tail_log(), "no server tracebacks")

    return c.summary()


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
