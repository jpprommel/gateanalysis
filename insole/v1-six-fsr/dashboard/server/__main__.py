"""Entry point: python -m server [options]"""

from __future__ import annotations

import logging
import socket
import sys

import uvicorn

from .app import create_app
from .config import config_from_args


def _lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def main(argv: list[str] | None = None) -> int:
    cfg = config_from_args(argv)
    logging.basicConfig(
        level=getattr(logging, cfg.log_level.upper()),
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    log = logging.getLogger("insole")
    ip = _lan_ip()
    log.info("input source  : %s", cfg.source)
    log.info("dashboard     : http://127.0.0.1:%d/", cfg.port)
    log.info("ESP32 should connect to: ws://%s:%d/ws", ip, cfg.port)
    log.info("recordings    : %s", cfg.recordings_dir)
    log.info("calibration   : %s", cfg.calibration_dir)

    app = create_app(cfg)
    uvicorn.run(app, host=cfg.host, port=cfg.port, log_level=cfg.log_level,
                access_log=False, ws_ping_interval=20, ws_ping_timeout=20)
    return 0


if __name__ == "__main__":
    sys.exit(main())
