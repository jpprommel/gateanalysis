"""Tiny zero-dependency test harness.

Deliberately not pytest: the dashboard's requirements.txt stays lean and the
user can run these with the same interpreter that runs the server.
"""

from __future__ import annotations

import json
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

DASHBOARD = Path(__file__).resolve().parent.parent
TMP = DASHBOARD / "test" / ".tmp"


class Checker:
    def __init__(self, name: str) -> None:
        self.name = name
        self.passed = 0
        self.failed: list[str] = []

    def ok(self, cond: bool, label: str, detail: str = "") -> bool:
        if cond:
            self.passed += 1
            print(f"  \033[32mPASS\033[0m {label}")
        else:
            self.failed.append(label)
            print(f"  \033[31mFAIL\033[0m {label}" + (f"  -- {detail}" if detail else ""))
        return bool(cond)

    def eq(self, got, want, label: str) -> bool:
        return self.ok(got == want, label, f"got {got!r}, want {want!r}")

    def close(self, got, want, tol, label: str) -> bool:
        try:
            cond = abs(float(got) - float(want)) <= tol
        except (TypeError, ValueError):
            cond = False
        return self.ok(cond, label, f"got {got!r}, want {want}+-{tol}")

    def summary(self) -> bool:
        if self.failed:
            print(f"\n{self.name}: {self.passed} passed, {len(self.failed)} FAILED")
            for f in self.failed:
                print(f"   - {f}")
            return False
        print(f"\n{self.name}: all {self.passed} checks passed")
        return True


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def fresh_tmp(sub: str) -> Path:
    d = TMP / sub
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True, exist_ok=True)
    return d


class Server:
    """Runs `python -m server ...` as a subprocess and waits for /healthz."""

    def __init__(self, args: list[str], port: int) -> None:
        self.args = args
        self.port = port
        self.proc: subprocess.Popen | None = None
        self.log_path = TMP / f"server-{port}.log"

    def __enter__(self) -> "Server":
        TMP.mkdir(parents=True, exist_ok=True)
        self.log = self.log_path.open("w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "server", *self.args],
            cwd=str(DASHBOARD),
            stdout=self.log,
            stderr=subprocess.STDOUT,
        )
        deadline = time.time() + 25
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(
                    f"server exited early ({self.proc.returncode}):\n"
                    + self.log_path.read_text(encoding='utf-8')[-3000:]
                )
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{self.port}/healthz", timeout=1
                ) as r:
                    if r.status == 200:
                        return self
            except (urllib.error.URLError, ConnectionError, TimeoutError, OSError):
                time.sleep(0.2)
        raise RuntimeError("server did not become healthy in time")

    def __exit__(self, *exc) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        try:
            self.log.close()
        except Exception:
            pass

    def url(self, path: str = "/") -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def ws(self, path: str) -> str:
        return f"ws://127.0.0.1:{self.port}{path}"

    def get(self, path: str) -> tuple[int, bytes]:
        with urllib.request.urlopen(self.url(path), timeout=5) as r:
            return r.status, r.read()

    def get_json(self, path: str) -> dict:
        return json.loads(self.get(path)[1].decode("utf-8"))

    def tail_log(self, n: int = 2500) -> str:
        try:
            return self.log_path.read_text(encoding="utf-8")[-n:]
        except Exception:
            return ""
