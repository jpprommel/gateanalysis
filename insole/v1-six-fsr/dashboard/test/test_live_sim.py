"""End-to-end check against a live bridge in simulator mode.

Starts `python -m server --source sim`, drives a headless browser-side
WebSocket client, verifies the section 5.4 frame shape and the achieved rate,
runs a real Start/Stop capture and then inspects the files on disk against
PROTOCOL.md section 7.
"""

from __future__ import annotations

import asyncio
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import websockets  # noqa: E402

from harness import Checker, Server, free_port, fresh_tmp  # noqa: E402
from server.channels import CHANNELS  # noqa: E402
from server.recorder import CSV_HEADER  # noqa: E402

CAPTURE_SECONDS = 5.0
MEASURE_SECONDS = 4.0


async def _request(ws, cmd: str, **kw) -> dict:
    """Send a command and wait for the matching rid-tagged reply."""
    rid = f"t{int(time.time()*1000)%100000}-{cmd}"
    await ws.send(json.dumps({"cmd": cmd, "rid": rid, **kw}))
    deadline = time.time() + 10
    while time.time() < deadline:
        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
        if msg.get("rid") == rid:
            return msg
    raise TimeoutError(f"no reply to {cmd}")


async def _collect(ws, seconds: float, sink: dict) -> None:
    end = time.time() + seconds
    while time.time() < end:
        try:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=2))
        except asyncio.TimeoutError:
            break
        sink.setdefault(msg.get("type"), []).append(msg)


async def _main(c: Checker, srv: Server, recdir: Path, caldir: Path) -> None:
    status, body = srv.get("/")
    c.eq(status, 200, "GET / serves the dashboard")
    html = body.decode("utf-8")
    c.ok("<title>" in html and "main.js" in html, "index.html looks like the UI shell")
    c.ok('"three"' in html, "index.html carries the Three.js import map")
    for asset in ("/js/main.js", "/js/view3d.js", "/css/style.css", "/vendor/three.module.js"):
        c.eq(srv.get(asset)[0], 200, f"GET {asset}")

    health = srv.get_json("/healthz")
    c.eq(health.get("ok"), True, "/healthz reports ok")
    c.eq(health.get("source_mode"), "sim", "/healthz reports the sim source")
    chan = srv.get_json("/api/channels")
    c.eq(chan["channels"], list(CHANNELS), "/api/channels uses the contract order")

    async with websockets.connect(srv.ws("/ws/ui"), max_size=4 << 20) as ws:
        hello = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
        c.eq(hello["type"], "hello_ui", "first UI frame is hello_ui")
        c.eq(hello["channels"], list(CHANNELS), "hello_ui channel order")
        c.eq(hello["gpio"], [36, 39, 34, 35, 32, 33], "hello_ui gpio map")
        c.eq(hello["source_mode"], "sim", "hello_ui source_mode")
        c.ok("left" in hello["channel_meta"] and "right" in hello["channel_meta"],
             "hello_ui carries per-foot channel metadata")
        meta0 = hello["channel_meta"]["left"][0]
        c.eq(meta0["label"], "hallux", "channel_meta[0] is hallux")
        c.eq(meta0["gpio"], 36, "channel_meta[0] gpio")
        c.eq(meta0["wire"], "White", "channel_meta[0] wire colour")

        # --- live stream shape + rate -------------------------------------
        sink: dict[str, list] = {}
        t0 = time.time()
        await _collect(ws, MEASURE_SECONDS, sink)
        elapsed = time.time() - t0

        data = sink.get("data", [])
        c.ok(len(data) > 20, f"data frames arrive ({len(data)} in {elapsed:.1f}s)")
        c.ok(any(m["type"] == "state" for m in sink.get("state", [])),
             "periodic state frames arrive")

        per_foot = {"left": 0, "right": 0}
        seq_runs: dict[str, list[int]] = {"left": [], "right": []}
        t_host_runs: dict[str, list[int]] = {"left": [], "right": []}
        for m in data:
            c.eq(m["type"], "data", "data frame type") if per_foot["left"] == 0 else None
            foot = m["foot"]
            per_foot[foot] += len(m["samples"])
            for s in m["samples"]:
                seq_runs[foot].append(s["seq"])
                t_host_runs[foot].append(s["t_host"])

        first = data[0]
        c.eq(sorted(first.keys()),
             ["foot", "recording", "samples", "session_id", "type"],
             "section 5.4 top-level field names")
        c.eq(first["recording"], False, "recording flag false before capture")
        c.eq(first["session_id"], None, "session_id null before capture")
        s0 = first["samples"][0]
        c.eq(sorted(s0.keys()), ["mv", "newton", "pct", "seq", "t_host"],
             "section 5.4 sample field names")
        c.eq(len(s0["mv"]), 6, "mv has 6 channels")
        c.eq(len(s0["newton"]), 6, "newton has 6 channels")
        c.eq(len(s0["pct"]), 6, "pct has 6 channels")
        c.ok(all(isinstance(v, int) for v in s0["mv"]), "mv values are integers")
        c.ok(all(n is None for n in s0["newton"]),
             "newton is null while uncalibrated (honesty requirement)")
        c.ok(all(0.0 <= p <= 100.0 for p in s0["pct"]), "pct within 0-100")
        c.ok(s0["t_host"] > 1_700_000_000_000, "t_host is a host unix-ms timestamp")

        for foot in ("left", "right"):
            hz = per_foot[foot] / elapsed
            c.close(hz, 100.0, 6.0, f"{foot} achieved rate is near 100 Hz ({hz:.1f} Hz)")
            seqs = seq_runs[foot]
            gaps = sum(1 for a, b in zip(seqs, seqs[1:]) if b != a + 1)
            c.eq(gaps, 0, f"{foot} seq is gapless across frames")
            ts = t_host_runs[foot]
            c.ok(all(b >= a for a, b in zip(ts, ts[1:])),
                 f"{foot} t_host is non-decreasing")

        loaded = max(max(s["pct"]) for m in data for s in m["samples"])
        c.ok(loaded > 40.0, f"simulator produces real loading (peak pct {loaded:.0f})")

        state = [m for m in sink.get("state", [])][-1]
        for foot in ("left", "right"):
            fs = state["feet"][foot]
            c.eq(fs["connected"], True, f"{foot} reported connected")
            c.close(fs["achieved_hz"], 100.0, 8.0, f"{foot} state achieved_hz near 100")
            c.eq(fs["dropped"], 0, f"{foot} no dropped samples in sim")
            c.eq(fs["fw_version"], "sim-1.0.0", f"{foot} firmware version reported")
            c.eq(len(fs["calibration"]), 6, f"{foot} calibration status for 6 channels")
            c.ok(all(not x["calibrated"] for x in fs["calibration"]),
                 f"{foot} channels reported uncalibrated")

        # --- capture -------------------------------------------------------
        rep = await _request(ws, "start_capture", note="automated test")
        c.ok(rep.get("ok"), "start_capture acknowledged", json.dumps(rep)[:200])
        session_id = rep.get("session_id")
        c.ok(bool(session_id), f"session_id returned ({session_id})")

        sink2: dict[str, list] = {}
        await _collect(ws, CAPTURE_SECONDS, sink2)
        during = sink2.get("data", [])
        c.ok(all(m["recording"] for m in during), "frames are flagged recording during capture")
        c.ok(all(m["session_id"] == session_id for m in during),
             "frames carry the session id during capture")
        cap = sink2["state"][-1]["capture"]
        c.ok(cap["recording"], "state reports capture active")
        c.eq(cap["session_id"], session_id, "state carries the live session id")
        c.ok(cap["elapsed_s"] > 1.0, "state reports elapsed time")
        c.ok(cap["samples"]["left"] > 100, f"left rows accumulating ({cap['samples']['left']})")

        rep = await _request(ws, "stop_capture")
        c.ok(rep.get("ok"), "stop_capture acknowledged", json.dumps(rep)[:200])

        await asyncio.sleep(0.6)
        after: dict[str, list] = {}
        await _collect(ws, 0.8, after)
        c.ok(all(not m["recording"] for m in after.get("data", [])),
             "recording flag clears after stop")

        rep = await _request(ws, "list_recordings")
        ids = [r["session_id"] for r in rep["recordings"]]
        c.ok(session_id in ids, "session appears in the recordings list")

        # --- calibration round trip over the live socket --------------------
        rep = await _request(ws, "tare", foot="left", window_s=0.4)
        c.ok(rep.get("ok"), "host tare acknowledged")
        tare = rep["tare_mv"]
        c.eq(len(tare), 6, "tare returns 6 channel offsets")
        c.ok(all(v >= 0 for v in tare), "tare offsets are non-negative")

        # The simulated heel is only loaded during stance, so retry across a
        # few gait cycles -- refusing to record an at-or-below-tare point is
        # correct behaviour, not a failure.
        live = {}
        for _ in range(12):
            live = await _request(ws, "cal_point", foot="left", label="heel", kg=40.0,
                                  window_s=0.3)
            if live.get("ok"):
                break
            await asyncio.sleep(0.25)
        c.ok(live.get("ok"), "cal_point captured from the live stream",
             json.dumps(live)[:200])
        c.ok(live.get("raw_mv", 0) > 0, "cal_point reports the raw mV it used")
        unloaded = await _request(ws, "cal_point", foot="left", label="heel", kg=40.0,
                                  mv=-5.0)
        c.ok(not unloaded.get("ok") and "tare" in unloaded.get("error", ""),
             "cal_point refuses a reading at or below tare")
        await _request(ws, "cal_clear", foot="left", label="heel")
        for mv, kg in ((300.0, 5.0), (900.0, 20.0), (1800.0, 55.0)):
            rep = await _request(ws, "cal_point", foot="left", label="heel", kg=kg, mv=mv)
            c.ok(rep.get("ok"), f"cal_point accepted ({kg} kg)", json.dumps(rep)[:160])
        c.eq(rep["n_points"], 3, "three points queued for heel")
        c.eq(rep["point"][1], round(55.0 * 9.80665, 3), "kg converted to newtons")
        rep = await _request(ws, "cal_fit", foot="left", label="heel")
        c.ok(rep.get("ok"), "cal_fit succeeded", json.dumps(rep)[:200])
        c.ok(rep.get("r2") is not None and rep["r2"] > 0.9,
             f"fit r2 reported ({rep.get('r2')})")
        c.ok(rep.get("a") is not None and rep.get("b") is not None,
             "fit returns the power-law coefficients")

        sink3: dict[str, list] = {}
        await _collect(ws, 1.0, sink3)
        hi = CHANNELS.index("heel")
        lsamp = [s for m in sink3["data"] if m["foot"] == "left" for s in m["samples"]]
        c.ok(lsamp and all(s["newton"][hi] is not None for s in lsamp),
             "heel now reports newtons after calibration")
        c.ok(all(s["newton"][0] is None for s in lsamp),
             "other channels still report null newtons")

        calfile = caldir / "left_SIMLEFT000000.json"
        c.ok(calfile.is_file() or any(caldir.glob("left_*.json")),
             "calibration written to disk under dashboard/calibration/")

        rep = await _request(ws, "cal_clear", foot="left", label="heel")
        c.ok(rep.get("ok"), "cal_clear acknowledged")
        sink4: dict[str, list] = {}
        await _collect(ws, 0.8, sink4)
        after_clear = [s for m in sink4["data"] if m["foot"] == "left" for s in m["samples"]]
        c.ok(after_clear and all(s["newton"][hi] is None for s in after_clear),
             "clearing one channel returns it to null newtons")

    # --- files on disk (PROTOCOL.md section 7) ------------------------------
    sdir = recdir / session_id
    c.ok(sdir.is_dir(), f"recordings/{session_id}/ created")
    for name in ("left.csv", "right.csv", "session.json"):
        c.ok((sdir / name).is_file(), f"{name} written")

    with (sdir / "left.csv").open() as fh:
        rows = list(csv.reader(fh))
    header, body = rows[0], rows[1:]
    c.eq(header, CSV_HEADER, "CSV header matches the contract column order")
    c.eq(header[:3], ["seq", "t_host_unix_ms", "t_board_ms"], "first three columns")
    c.eq(header[3:9], [f"{ch}_mv" for ch in CHANNELS], "six _mv columns in channel order")
    c.eq(header[9:], [f"{ch}_n" for ch in CHANNELS], "six _n columns in channel order")
    c.eq(len(header), 15, "15 columns")
    c.ok(all(len(r) == 15 for r in body), "every row has 15 fields")
    c.ok(len(body) > CAPTURE_SECONDS * 80,
         f"plausible row count for {CAPTURE_SECONDS}s at 100 Hz ({len(body)})")

    seqs = [int(r[0]) for r in body]
    c.ok(all(b == a + 1 for a, b in zip(seqs, seqs[1:])), "seq is contiguous in the CSV")
    hosts = [int(r[1]) for r in body]
    c.ok(all(b >= a for a, b in zip(hosts, hosts[1:])), "t_host_unix_ms is monotonic")
    span = (hosts[-1] - hosts[0]) / 1000.0
    c.close(len(body) / span, 100.0, 8.0, f"CSV sample rate near 100 Hz ({len(body)/span:.1f})")
    c.ok(abs(span - CAPTURE_SECONDS) < 2.0, f"capture duration about right ({span:.1f}s)")
    boards = [int(r[2]) for r in body]
    c.ok(all(b >= a for a, b in zip(boards, boards[1:])), "t_board_ms is monotonic")

    mvs = [[int(v) for v in r[3:9]] for r in body]
    flat = [v for row in mvs for v in row]
    c.ok(all(0 <= v <= 3300 for v in flat), "all mV inside the 0-3.3 V ADC range")
    c.ok(max(flat) > 800, f"loaded samples present (peak {max(flat)} mV)")
    heel_col = 3 + CHANNELS.index("heel")
    hallux_col = 3 + CHANNELS.index("hallux")
    heel_peak = max(int(r[heel_col]) for r in body)
    hallux_peak = max(int(r[hallux_col]) for r in body)
    c.ok(heel_peak > 500 and hallux_peak > 300,
         f"both heel ({heel_peak}) and hallux ({hallux_peak}) load during the cycle")
    c.ok(all(r[9] == "" for r in body[:50]),
         "uncalibrated newton columns are empty, never a fabricated number")

    with (sdir / "right.csv").open() as fh:
        rrows = list(csv.reader(fh))
    c.eq(rrows[0], CSV_HEADER, "right.csv header matches too")
    c.ok(len(rrows) > 1, "right.csv has rows")

    meta = json.loads((sdir / "session.json").read_text())
    c.eq(meta["session_id"], session_id, "session.json session_id")
    for k in ("started_unix_ms", "stopped_unix_ms", "started_utc", "stopped_utc",
              "duration_s", "feet", "csv_columns", "channels", "gpio", "source_mode",
              "protocol_version", "notes"):
        c.ok(k in meta, f"session.json has '{k}'")
    c.eq(meta["csv_columns"], CSV_HEADER, "session.json records the CSV columns")
    c.eq(meta["channels"], list(CHANNELS), "session.json records channel order")
    c.close(meta["duration_s"], CAPTURE_SECONDS, 2.0, "session.json duration")
    for foot in ("left", "right"):
        f = meta["feet"][foot]
        for k in ("csv", "samples_written", "dropped_samples", "rows_dropped_by_writer",
                  "fw_version", "achieved_hz", "seq_first", "seq_last", "calibration"):
            c.ok(k in f, f"session.json feet.{foot}.{k}")
        c.eq(f["csv"], f"{foot}.csv", f"session.json feet.{foot}.csv names the file")
        c.eq(f["dropped_samples"], 0, f"session.json feet.{foot} dropped count is 0 in sim")
        c.eq(f["rows_dropped_by_writer"], 0, f"session.json feet.{foot} writer dropped nothing")
        c.ok(f["samples_written"] > 100, f"session.json feet.{foot}.samples_written plausible")
        c.close(f["achieved_hz"], 100.0, 8.0, f"session.json feet.{foot}.achieved_hz")
        c.ok(f["calibration"] is not None, f"session.json feet.{foot} calibration snapshot")
        c.eq(list(f["calibration"]["channels"].keys()), list(CHANNELS),
             f"{foot} calibration snapshot covers all six channels in order")
    c.eq(meta["feet"]["left"]["samples_written"], len(body),
         "session.json sample count matches the CSV row count")
    c.eq(meta["feet"]["left"]["seq_last"] - meta["feet"]["left"]["seq_first"] + 1, len(body),
         "seq_first..seq_last spans exactly the rows written")

    dl = srv.get(f"/api/recordings/{session_id}/left.csv")
    c.eq(dl[0], 200, "recorded CSV is downloadable over HTTP")
    c.ok(dl[1].decode().startswith(",".join(CSV_HEADER)), "downloaded CSV starts with the header")


def run() -> bool:
    c = Checker("live simulator end-to-end")
    port = free_port()
    recdir = fresh_tmp("rec")
    caldir = fresh_tmp("cal-live")
    args = [
        "--source", "sim", "--port", str(port), "--host", "127.0.0.1",
        "--recordings", str(recdir), "--calibration", str(caldir),
        "--log-level", "warning",
    ]
    with Server(args, port) as srv:
        try:
            asyncio.run(_main(c, srv, recdir, caldir))
        except Exception as exc:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            c.ok(False, f"end-to-end run raised {type(exc).__name__}", str(exc))
        log = srv.tail_log()
        c.ok("Traceback" not in log, "no tracebacks in the server log", log[-800:])
    return c.summary()


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
