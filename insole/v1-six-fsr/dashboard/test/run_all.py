"""Run every dashboard check. Usage: python test/run_all.py [name ...]"""

from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import test_browser  # noqa: E402
import test_calibration  # noqa: E402
import test_capture_e2e  # noqa: E402
import test_frontend  # noqa: E402
import test_live_sim  # noqa: E402
import test_protocol  # noqa: E402
import test_serial  # noqa: E402
import test_ws_ingest  # noqa: E402
from harness import TMP  # noqa: E402

SUITES = {
    "protocol": test_protocol,
    "calibration": test_calibration,
    "frontend": test_frontend,
    "sim": test_live_sim,
    "capture": test_capture_e2e,
    "ws": test_ws_ingest,
    "serial": test_serial,
    "browser": test_browser,
}


def main() -> int:
    wanted = sys.argv[1:] or list(SUITES)
    unknown = [w for w in wanted if w not in SUITES]
    if unknown:
        print(f"unknown suite(s) {unknown}; choose from {list(SUITES)}")
        return 2

    results: list[tuple[str, bool, float]] = []
    for name in wanted:
        print(f"\n\033[1m=== {name} ===\033[0m")
        t0 = time.time()
        try:
            ok = SUITES[name].run()
        except Exception as exc:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print(f"suite {name} crashed: {exc}")
            ok = False
        results.append((name, ok, time.time() - t0))

    print("\n\033[1m=== summary ===\033[0m")
    for name, ok, dt in results:
        mark = "\033[32mPASS\033[0m" if ok else "\033[31mFAIL\033[0m"
        print(f"  {mark}  {name:<12} {dt:5.1f}s")
    failed = [n for n, ok, _ in results if not ok]

    if not failed and TMP.exists():
        shutil.rmtree(TMP, ignore_errors=True)
        print("\n  (scratch dir test/.tmp removed)")
    elif failed:
        print(f"\n  artefacts from the failing run are in {TMP}")

    print()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
