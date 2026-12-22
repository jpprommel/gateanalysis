"""FastAPI application: sensor ingest, browser relay, static UI, control API."""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .channels import CHANNELS, GPIO, WIRE_COLOUR_HEX, WIRE_COLOUR_NAME, channel_meta
from .config import Config
from .hub import Hub
from .protocol import ProtocolError, parse_serial_line, validate_data, validate_hello
from .sources.simulator import Simulator

log = logging.getLogger("insole.app")

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


class NoCacheStatic(StaticFiles):
    """Dev-friendly: never serve a stale module out of the browser cache."""

    def is_not_modified(self, response_headers, request_headers) -> bool:  # noqa: D102
        return False

    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return resp


def create_app(cfg: Config) -> FastAPI:
    hub = Hub(cfg.calibration_dir, cfg.recordings_dir, cfg.source)
    sim: Simulator | None = None
    serial_sources: list = []

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        nonlocal sim
        hub.start_tasks()
        if cfg.source == "sim":
            sim = Simulator(
                hub,
                rate_hz=cfg.sim_rate,
                pattern=cfg.sim_pattern,
                feet=tuple(cfg.sim_feet),
            )
            sim.start()
            log.info("simulator started: pattern=%s rate=%d Hz feet=%s",
                     cfg.sim_pattern, cfg.sim_rate, ",".join(cfg.sim_feet))
        elif cfg.source == "serial":
            from .sources.serial_source import SerialSource

            if not cfg.serial_ports:
                log.error("--source serial needs at least one --serial-port")
            for i, port in enumerate(cfg.serial_ports):
                foot = cfg.serial_feet[i] if i < len(cfg.serial_feet) else (
                    "left" if i == 0 else "right"
                )
                s = SerialSource(hub, port, cfg.baud, foot)
                s.start()
                serial_sources.append(s)
                log.info("serial source: %s @ %d (default foot %s)", port, cfg.baud, foot)
        log.info(
            "ESP32 WebSocket ingest is listening on ws://<host>:%d/ws "
            "(any path except /ws/ui is accepted)", cfg.port,
        )
        try:
            yield
        finally:
            if sim:
                await sim.stop()
            for s in serial_sources:
                await s.stop()
            await hub.stop_tasks()

    app = FastAPI(title="Insole bridge", version="1.0.0", lifespan=lifespan)
    app.state.hub = hub

    # ------------------------------------------------------------- REST ---

    @app.get("/healthz")
    async def healthz():
        return {"ok": True, "source_mode": cfg.source}

    @app.get("/api/state")
    async def api_state():
        return hub.state_message()

    @app.get("/api/channels")
    async def api_channels():
        return {
            "channels": list(CHANNELS),
            "gpio": list(GPIO),
            "wire_colour": list(WIRE_COLOUR_NAME),
            "colour": list(WIRE_COLOUR_HEX),
            "left": channel_meta("left"),
            "right": channel_meta("right"),
        }

    @app.get("/api/recordings")
    async def api_recordings():
        return {"recordings": await asyncio.to_thread(hub.recorder.list_sessions)}

    @app.get("/api/recordings/{session_id}/{name}")
    async def api_recording_file(session_id: str, name: str):
        if "/" in session_id or "\\" in session_id or ".." in session_id:
            return JSONResponse({"error": "bad session id"}, status_code=400)
        if name not in ("left.csv", "right.csv", "session.json"):
            return JSONResponse({"error": "unknown file"}, status_code=404)
        p = cfg.recordings_dir / session_id / name
        if not p.is_file():
            return JSONResponse({"error": "not found"}, status_code=404)
        return FileResponse(p, filename=f"{session_id}_{name}")

    # -------------------------------------------------- sensor websocket ---

    async def _handle_sensor(ws: WebSocket, hint: str | None) -> None:
        await ws.accept()
        foot: str | None = hint if hint in ("left", "right") else None
        peer = f"{ws.client.host}:{ws.client.port}" if ws.client else "?"
        log.info("sensor socket opened from %s (path hint %r)", peer, hint)
        bad = 0
        try:
            while True:
                raw = await ws.receive_text()
                raw = raw.strip()
                if not raw:
                    continue

                # Defensive: a firmware may ship the serial CSV over the socket.
                if raw[0] in "#D" and not raw.startswith("{"):
                    try:
                        parsed = parse_serial_line(raw)
                    except ProtocolError as exc:
                        bad += 1
                        if bad < 5:
                            log.warning("sensor CSV frame rejected: %s", exc)
                        continue
                    if parsed is None:
                        continue
                    kind, payload = parsed
                    if kind == "meta":
                        foot = payload.get("foot") or foot or "left"
                        payload["foot"] = foot
                        hub.on_hello(foot, payload, "websocket")
                        hub.sensor_sockets[foot] = ws
                    elif foot:
                        hub.ingest_samples(foot, [payload], "websocket")
                    continue

                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    bad += 1
                    if bad < 5:
                        log.warning("sensor sent non-JSON: %.120r", raw)
                    continue
                if not isinstance(msg, dict):
                    continue
                mtype = msg.get("type")

                if mtype == "hello":
                    try:
                        h = validate_hello(msg)
                    except ProtocolError as exc:
                        log.warning("bad hello: %s", exc)
                        continue
                    foot = h["foot"]
                    for w in h.get("warnings") or []:
                        log.warning("[%s foot] %s", foot, w)
                    hub.on_hello(foot, h, "websocket")
                    hub.sensor_sockets[foot] = ws
                    await hub.broadcast(hub.state_message())

                elif mtype == "data":
                    try:
                        f, samples = validate_data(msg)
                    except ProtocolError as exc:
                        bad += 1
                        if bad < 5:
                            log.warning("bad data frame: %s", exc)
                        continue
                    foot = f
                    hub.sensor_sockets.setdefault(foot, ws)
                    hub.ingest_samples(foot, samples, "websocket")

                elif mtype in ("pong", "ack", "log", "status"):
                    log.info("board message %s: %s", mtype, msg)
                else:
                    log.warning("unknown frame type from sensor: %r", mtype)
        except WebSocketDisconnect:
            pass
        except Exception as exc:  # pragma: no cover - transport noise
            log.warning("sensor socket error: %s", exc)
        finally:
            if foot:
                if hub.sensor_sockets.get(foot) is ws:
                    hub.sensor_sockets.pop(foot, None)
                hub.on_disconnect(foot)
            log.info("sensor socket closed (%s foot)", foot)

    # ------------------------------------------------------ UI websocket ---

    @app.websocket("/ws/ui")
    async def ws_ui(ws: WebSocket):
        await ws.accept()
        hub.browsers.add(ws)
        try:
            await ws.send_text(
                json.dumps(
                    {
                        "type": "hello_ui",
                        "protocol_version": "1.0",
                        "source_mode": cfg.source,
                        "channels": list(CHANNELS),
                        "gpio": list(GPIO),
                        "channel_meta": {
                            "left": channel_meta("left"),
                            "right": channel_meta("right"),
                        },
                        "sim": cfg.source == "sim",
                        "sim_pattern": sim.pattern if sim else None,
                        "state": hub.state_message(),
                        "recordings": hub.recorder.list_sessions(),
                    },
                    separators=(",", ":"),
                )
            )
            while True:
                raw = await ws.receive_text()
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if not isinstance(msg, dict):
                    continue
                reply = await _handle_ui_command(msg, sim)
                if reply is not None:
                    await ws.send_text(json.dumps(reply, separators=(",", ":")))
        except WebSocketDisconnect:
            pass
        except Exception as exc:  # pragma: no cover
            log.debug("ui socket error: %s", exc)
        finally:
            hub.browsers.discard(ws)

    async def _handle_ui_command(msg: dict, sim_ref) -> dict | None:
        cmd = msg.get("cmd")
        rid = msg.get("rid")
        foot = msg.get("foot")

        def ack(ok: bool, **kw) -> dict:
            return {"type": "ack", "cmd": cmd, "rid": rid, "ok": ok, **kw}

        def ack_result(res: dict) -> dict:
            """Wrap a hub result dict that already carries its own 'ok'."""
            out = {"type": "ack", "cmd": cmd, "rid": rid, "ok": bool(res.get("ok"))}
            out.update({k: v for k, v in res.items() if k != "ok"})
            return out

        try:
            if cmd == "get_state":
                return {"type": "state", "rid": rid, **hub.state_message()}

            if cmd == "start_capture":
                if hub.recorder.active:
                    return ack(False, error="A capture is already running")
                info = await hub.start_capture(msg.get("session_id"))
                await hub.broadcast(hub.state_message())
                return ack(True, session_id=info.get("session_id"), capture=info)

            if cmd == "stop_capture":
                if not hub.recorder.active:
                    return ack(False, error="No capture is running")
                info = await hub.stop_capture()
                recs = await asyncio.to_thread(hub.recorder.list_sessions)
                await hub.broadcast({"type": "recordings", "recordings": recs})
                await hub.broadcast(hub.state_message())
                return ack(True, session_id=info.get("session_id"),
                           result=info, recordings=recs)

            if cmd == "list_recordings":
                recs = await asyncio.to_thread(hub.recorder.list_sessions)
                return {"type": "recordings", "rid": rid, "recordings": recs}

            if cmd == "tare":
                if foot not in ("left", "right"):
                    return ack(False, error="foot must be left or right")
                res = hub.tare(foot, float(msg.get("window_s") or 1.0))
                await hub.broadcast(hub.state_message())
                return ack_result(res)

            if cmd == "cal_point":
                raw_mv = msg.get("mv")
                res = hub.capture_point(
                    foot, str(msg.get("label")), float(msg.get("kg") or 0.0),
                    float(msg.get("window_s") or 0.6),
                    mv=None if raw_mv is None else float(raw_mv),
                )
                await hub.broadcast(hub.state_message())
                return ack_result(res)

            if cmd == "cal_fit":
                res = hub.fit_channel(foot, str(msg.get("label")))
                await hub.broadcast(hub.state_message())
                return ack_result(res)

            if cmd == "cal_clear":
                res = hub.clear_channel(foot, str(msg.get("label")))
                await hub.broadcast(hub.state_message())
                return ack_result(res)

            if cmd == "cal_remove_point":
                res = hub.remove_point(
                    foot, str(msg.get("label")), int(msg.get("idx") or 0)
                )
                await hub.broadcast(hub.state_message())
                return ack_result(res)

            if cmd == "cal_points":
                if foot not in ("left", "right"):
                    return ack(False, error="foot must be left or right")
                return {
                    "type": "cal_points",
                    "rid": rid,
                    "foot": foot,
                    "points": {
                        c: hub.feet[foot].cal_points[c] for c in CHANNELS
                    },
                }

            if cmd == "reset_autorange":
                return ack_result(hub.reset_autorange(
                    foot if foot in ("left", "right") else None))

            # --- PROTOCOL.md section 5.3 commands, forwarded to the board ---
            if cmd == "board_tare":
                ok = await hub.send_to_board(foot, {"type": "tare"})
                return ack(ok, error=None if ok else f"No board socket for {foot}")

            if cmd == "board_set_rate":
                hz = int(msg.get("hz") or 100)
                ok = await hub.send_to_board(foot, {"type": "set_rate", "hz": hz})
                return ack(ok, error=None if ok else f"No board socket for {foot}")

            if cmd == "board_set_foot":
                value = msg.get("value")
                if value not in ("left", "right"):
                    return ack(False, error="value must be left or right")
                ok = await hub.send_to_board(foot, {"type": "set_foot", "foot": value})
                return ack(ok, error=None if ok else f"No board socket for {foot}")

            if cmd == "sim_pattern":
                if sim_ref is None:
                    return ack(False, error="Not running in simulator mode")
                ok = sim_ref.set_pattern(str(msg.get("pattern")))
                return ack(ok, pattern=sim_ref.pattern)

            return ack(False, error=f"unknown command {cmd!r}")
        except Exception as exc:
            log.exception("command %r failed", cmd)
            return ack(False, error=f"{type(exc).__name__}: {exc}")

    # ------------------------------------------- sensor catch-all (last) ---
    # PROTOCOL.md does not name the ingest path, so every websocket path except
    # /ws/ui is treated as a board connection. Whatever the firmware picked
    # (/ws, /ws/left, /) will work.

    @app.websocket("/ws")
    async def ws_root(ws: WebSocket):
        await _handle_sensor(ws, ws.query_params.get("foot"))

    @app.websocket("/{full_path:path}")
    async def ws_any(ws: WebSocket, full_path: str):
        hint = ws.query_params.get("foot")
        if not hint:
            tail = full_path.rstrip("/").rsplit("/", 1)[-1].lower()
            if tail in ("left", "right"):
                hint = tail
        await _handle_sensor(ws, hint)

    # Static UI last so the websocket routes above win for websocket scopes.
    app.mount("/", NoCacheStatic(directory=str(WEB_DIR), html=True), name="web")
    return app
