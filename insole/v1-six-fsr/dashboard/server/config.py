"""Runtime configuration for the bridge."""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path

DASHBOARD_DIR = Path(__file__).resolve().parent.parent

SOURCES = ("websocket", "serial", "sim")


@dataclass
class Config:
    source: str = "websocket"
    host: str = "0.0.0.0"
    port: int = 8765
    calibration_dir: Path = field(default_factory=lambda: DASHBOARD_DIR / "calibration")
    recordings_dir: Path = field(default_factory=lambda: DASHBOARD_DIR / "recordings")
    serial_ports: list[str] = field(default_factory=list)
    serial_feet: list[str] = field(default_factory=list)
    baud: int = 115200
    sim_rate: int = 100
    sim_pattern: str = "walk"
    sim_feet: list[str] = field(default_factory=lambda: ["left", "right"])
    log_level: str = "info"

    def ensure_dirs(self) -> None:
        self.calibration_dir.mkdir(parents=True, exist_ok=True)
        self.recordings_dir.mkdir(parents=True, exist_ok=True)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m server",
        description=(
            "Insole bridge server: one host clock for both feet, live relay to "
            "the browser dashboard, and CSV capture (see PROTOCOL.md)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  python -m server --source sim\n"
            "  python -m server --source serial --serial-port /dev/tty.usbserial-0001\n"
            "  python -m server --source serial \\\n"
            "       --serial-port /dev/tty.usbserial-L --serial-foot left \\\n"
            "       --serial-port /dev/tty.usbserial-R --serial-foot right\n"
            "  python -m server --source websocket --port 8765\n"
        ),
    )
    p.add_argument(
        "--source", choices=SOURCES, default="websocket",
        help=(
            "Primary input. 'websocket' waits for the ESP32s to connect "
            "(default); 'serial' reads the CSV fallback from USB; 'sim' "
            "synthesises both feet with no hardware. The WebSocket ingest "
            "endpoint is always open regardless of this setting."
        ),
    )
    p.add_argument("--host", default="0.0.0.0",
                   help="bind address (default 0.0.0.0 so the ESP32s can reach it)")
    p.add_argument("--port", type=int, default=8765,
                   help="HTTP/WebSocket port (default 8765, matches the "
                        "firmware's built-in default so no board config is needed)")
    p.add_argument("--serial-port", action="append", default=[], dest="serial_ports",
                   metavar="PORT",
                   help="serial device; repeat for two feet. Accepts pyserial URLs "
                        "such as socket://127.0.0.1:5555 for bench testing.")
    p.add_argument("--serial-foot", action="append", default=[], dest="serial_feet",
                   choices=["left", "right"], metavar="FOOT",
                   help="foot for the matching --serial-port when the stream has "
                        "no '# foot=' header")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--sim-rate", type=int, default=100, help="simulator sample rate (Hz)")
    p.add_argument("--sim-pattern", choices=["walk", "calfraise", "stand"],
                   default="walk")
    p.add_argument("--sim-feet", default="left,right",
                   help="which feet the simulator produces (default left,right)")
    p.add_argument("--recordings", default=None, help="recordings directory")
    p.add_argument("--calibration", default=None, help="calibration directory")
    p.add_argument("--log-level", default="info",
                   choices=["critical", "error", "warning", "info", "debug"])
    return p


def config_from_args(argv: list[str] | None = None) -> Config:
    ns = build_parser().parse_args(argv)
    cfg = Config(
        source=ns.source,
        host=ns.host,
        port=ns.port,
        serial_ports=list(ns.serial_ports),
        serial_feet=list(ns.serial_feet),
        baud=ns.baud,
        sim_rate=ns.sim_rate,
        sim_pattern=ns.sim_pattern,
        sim_feet=[f.strip() for f in ns.sim_feet.split(",") if f.strip() in ("left", "right")],
        log_level=ns.log_level,
    )
    if ns.recordings:
        cfg.recordings_dir = Path(ns.recordings).expanduser().resolve()
    if ns.calibration:
        cfg.calibration_dir = Path(ns.calibration).expanduser().resolve()
    if not cfg.sim_feet:
        cfg.sim_feet = ["left", "right"]
    cfg.ensure_dirs()
    return cfg
