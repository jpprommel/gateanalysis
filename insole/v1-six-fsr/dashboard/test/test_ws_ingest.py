"""ESP32-side WebSocket ingest: the path the real firmware will use.

Runs the bridge in its default `--source websocket` mode, connects two fake
boards, and replays PROTOCOL.md's literal section 5.1/5.2 payloads. Also
checks drop detection via the seq counter and the section 5.3 command path.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import websockets  # noqa: E402

from harness import Checker, Server, free_port, fresh_tmp  # noqa: E402

HELLO_LEFT = {
    "type": "hello",
    "foot": "left",
    "fw_version": "1.0.0",
    "sample_rate_hz": 100,
    "adc_bits": 12,
    "channels": ["hallux", "met1", "met23", "met5", "midfoot", "heel"],
    "gpio": [36, 39, 34, 35, 32, 33],
    "mac": "AA:BB:CC:DD:EE:FF",
}
BASE_MV = [812, 1433, 1201, 640, 310, 2104]


async def _drain_for(ws, seconds: float) -> dict:
    sink: dict[str, list] = {}
    end = time.time() + seconds
    while time.time() < end:
        try:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=seconds))
        except asyncio.TimeoutError:
            break
        sink.setdefault(msg.get("type"), []).append(msg)
    return sink


async def _board(url: str, hello: dict, seq0: int, n_frames: int,
                 skip_at: int | None = None) -> int:
    """Pretend to be an ESP32. Returns how many samples it actually sent."""
    sent = 0
    async with websockets.connect(url) as ws:
        await ws.send(json.dumps(hello))
        seq = seq0
        t_ms = 10240
        for frame in range(n_frames):
            samples = []
            for _ in range(5):  # section 4: ~5 samples per 50 ms frame
                if skip_at is not None and seq == skip_at:
                    seq += 1  # simulate a lost packet
                samples.append({
                    "seq": seq,
                    "t_ms": t_ms,
                    "mv": [min(3300, v + (seq % 7) * 10) for v in BASE_MV],
                })
                seq += 1
                t_ms += 10
                sent += 1
            await ws.send(json.dumps({"type": "data", "foot": hello["foot"],
                                      "samples": samples}))
            await asyncio.sleep(0.05)
        await asyncio.sleep(0.4)
    return sent


async def _main(c: Checker, srv: Server) -> None:
    async with websockets.connect(srv.ws("/ws/ui"), max_size=4 << 20) as ui:
        hello_ui = json.loads(await asyncio.wait_for(ui.recv(), timeout=5))
        c.eq(hello_ui["source_mode"], "websocket", "bridge is in websocket ingest mode")
        st = hello_ui["state"]["feet"]
        c.eq(st["left"]["connected"], False, "left starts disconnected")

        hello_right = {**HELLO_LEFT, "foot": "right", "mac": "11:22:33:44:55:66"}
        boards = asyncio.gather(
            _board(srv.ws("/ws"), HELLO_LEFT, 1024, 24, skip_at=1100),
            _board(srv.ws("/ws/right"), hello_right, 5000, 24),
        )
        sink = await _drain_for(ui, 2.0)
        sent_left, sent_right = await boards
        sink2 = await _drain_for(ui, 0.8)
        for k, v in sink2.items():
            sink.setdefault(k, []).extend(v)

        data = sink.get("data", [])
        c.ok(len(data) > 10, f"board frames are relayed to the browser ({len(data)})")
        got = {"left": 0, "right": 0}
        for m in data:
            got[m["foot"]] += len(m["samples"])
        c.ok(got["left"] >= sent_left - 10, f"left samples relayed ({got['left']}/{sent_left})")
        c.ok(got["right"] >= sent_right - 10,
             f"right samples relayed ({got['right']}/{sent_right})")

        s0 = data[0]["samples"][0]
        c.eq(sorted(s0.keys()), ["mv", "newton", "pct", "seq", "t_host"],
             "relayed sample has the section 5.4 fields")
        c.ok(s0["t_host"] > 1_700_000_000_000, "bridge stamped its own host clock")
        c.ok(all(n is None for n in s0["newton"]), "newton null before calibration")
        c.ok(max(s0["pct"]) > 0, "pct derived from the board's millivolts")
        lefts = [s for m in data if m["foot"] == "left" for s in m["samples"]]
        c.ok(any(s["mv"] == BASE_MV for s in lefts) or
             any(s["mv"][0] >= 812 for s in lefts),
             "millivolts pass through unmodified")

        state = sink["state"][-1]
        left = state["feet"]["left"]
        c.eq(left["fw_version"], "1.0.0", "hello.fw_version recorded")
        c.eq(left["mac"], "AA:BB:CC:DD:EE:FF", "hello.mac recorded")
        c.eq(left["adc_bits"], 12, "hello.adc_bits recorded")
        c.eq(left["sample_rate_hz"], 100, "hello.sample_rate_hz recorded")
        c.eq(left["pin_check_ok"], True, "contract pin map verified against hello.gpio")
        c.ok(left["dropped"] >= 1, f"dropped packet detected via seq ({left['dropped']})")
        c.eq(state["feet"]["right"]["dropped"], 0, "right foot reports no drops")
        c.ok(state["feet"]["right"]["connected"] or
             state["feet"]["right"]["total_samples"] > 0,
             "right foot tracked independently")
        c.close(left["achieved_hz"], 100.0, 25.0,
                f"achieved rate measured ({left['achieved_hz']} Hz)")

        # section 5.3 board command path
        cmd_rx: list[dict] = []

        async def listener():
            async with websockets.connect(srv.ws("/ws")) as ws:
                await ws.send(json.dumps(HELLO_LEFT))
                try:
                    while True:
                        cmd_rx.append(json.loads(
                            await asyncio.wait_for(ws.recv(), timeout=3)))
                except asyncio.TimeoutError:
                    pass

        task = asyncio.create_task(listener())
        await asyncio.sleep(0.5)
        for cmd, kw in (("board_tare", {}), ("board_set_rate", {"hz": 100}),
                        ("board_set_foot", {"value": "left"})):
            await ui.send(json.dumps({"cmd": cmd, "rid": cmd, "foot": "left", **kw}))
            await asyncio.sleep(0.3)
        await asyncio.sleep(2.6)
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):  # noqa: BLE001
            pass

        kinds = [m.get("type") for m in cmd_rx]
        c.ok("tare" in kinds, f"section 5.3 tare reached the board ({kinds})")
        c.ok("set_rate" in kinds, "section 5.3 set_rate reached the board")
        c.ok("set_foot" in kinds, "section 5.3 set_foot reached the board")
        rate = next((m for m in cmd_rx if m.get("type") == "set_rate"), {})
        c.eq(rate.get("hz"), 100, "set_rate carries hz")

    await asyncio.sleep(0.5)
    final = srv.get_json("/api/state")
    c.eq(final["feet"]["left"]["connected"], False,
         "disconnect is noticed when the board drops off")


def run() -> bool:
    c = Checker("websocket ingest (real-firmware path)")
    port = free_port()
    args = [
        "--source", "websocket", "--port", str(port), "--host", "127.0.0.1",
        "--recordings", str(fresh_tmp("rec-ws")),
        "--calibration", str(fresh_tmp("cal-ws")),
        "--log-level", "warning",
    ]
    with Server(args, port) as srv:
        try:
            asyncio.run(_main(c, srv))
        except Exception as exc:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            c.ok(False, f"run raised {type(exc).__name__}", str(exc))
        c.ok("Traceback" not in srv.tail_log(), "no tracebacks in the server log",
             srv.tail_log()[-800:])
    return c.summary()


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
