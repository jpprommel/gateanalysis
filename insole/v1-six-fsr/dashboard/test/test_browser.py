"""Drive the real page in headless Chrome over CDP and report console errors.

Included in run_all.py but skipped cleanly when no Chrome is installed.
It is how the UI was verified:
it loads the dashboard against a live simulator, collects console messages and
uncaught exceptions, then evaluates assertions inside the page.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import websockets  # noqa: E402

from harness import Checker, Server, free_port, fresh_tmp  # noqa: E402

def find_chrome() -> str | None:
    """Locate a Chrome/Chromium binary, or None so callers can skip cleanly."""
    env = os.environ.get("CHROME")
    cands = [env] if env else []
    cands += [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for name in ("google-chrome", "google-chrome-stable", "chromium",
                 "chromium-browser", "microsoft-edge"):
        found = shutil.which(name)
        if found:
            cands.append(found)
    for c in cands:
        if c and Path(c).exists():
            return c
    return None


CHROME = find_chrome()

PROBE = r"""
(() => {
  const s = window.insole && window.insole.store;
  if (!s) return {error: 'window.insole missing'};
  const f = s.feet.left;
  const t = f.trace;
  // Deterministic check of the IDW + colour-ramp pipeline: load one channel
  // hard, leave the rest at zero, and confirm that region renders hot while
  // the far end of the foot stays cold.
  function heatProbe(store) {
    const v2 = window.insole.view2d;
    if (!v2 || !v2.fields.left || !store.feet.left.positions) return null;
    const field = v2.fields.left;
    const pos = store.feet.left.positions;
    const W = field.canvas.width, H = field.canvas.height;
    const px = (p) => [
      Math.min(W - 1, Math.max(0, Math.round(((p[0] + 1) / 2) * W))),
      Math.min(H - 1, Math.max(0, Math.round((1 - p[1]) * H))),
    ];
    const readAt = (p) => {
      const [gx, gy] = px(p);
      const d = field.ctx.getImageData(gx, gy, 1, 1).data;
      return [d[0], d[1], d[2], d[3]];
    };
    const out = {};
    field.update([100, 0, 0, 0, 0, 0]);          // hallux only
    out.halluxHot = readAt(pos[0]);
    out.heelCold = readAt(pos[5]);
    field.update([0, 0, 0, 0, 0, 100]);          // heel only
    out.heelHot = readAt(pos[5]);
    out.halluxCold = readAt(pos[0]);
    return out;
  }
  return {
    meta: !!f.meta,
    metaLen: f.meta ? f.meta.length : 0,
    latest: !!f.latest,
    mv0: f.latest ? f.latest.mv[0] : null,
    pctMax: f.latest ? Math.max(...f.latest.pct) : null,
    traceCount: t ? t.n : -1,
    copTrail: f.cop ? f.cop.length : -1,
    numericRows: document.querySelectorAll('#numeric table.readout tbody tr').length,
    healthCards: document.querySelectorAll('#health .card').length,
    legend: document.querySelectorAll('#legend button').length,
    traceCanvasH: document.getElementById('traces').height,
    canvas3d: document.querySelectorAll('#foot3d canvas').length,
    heat: heatProbe(s),
  };
})()
"""


async def _cdp(c: Checker, ws_url: str, page_url: str) -> None:
    logs: list[str] = []
    async with websockets.connect(ws_url, max_size=16 << 20) as ws:
        msg_id = 0

        async def send(method, params=None):
            nonlocal msg_id
            msg_id += 1
            await ws.send(json.dumps({"id": msg_id, "method": method,
                                      "params": params or {}}))
            return msg_id

        async def wait_for(target_id, timeout=20):
            end = time.time() + timeout
            while time.time() < end:
                raw = json.loads(await asyncio.wait_for(ws.recv(), timeout=timeout))
                if raw.get("id") == target_id:
                    return raw
                m = raw.get("method")
                if m == "Runtime.consoleAPICalled":
                    args = " ".join(str(a.get("value", a.get("description", "")))
                                    for a in raw["params"].get("args", []))
                    logs.append(f"{raw['params']['type']}: {args}")
                elif m == "Runtime.exceptionThrown":
                    d = raw["params"]["exceptionDetails"]
                    logs.append("EXCEPTION: " + (d.get("exception", {}).get("description")
                                                 or d.get("text", "")))
            raise TimeoutError(f"no CDP reply to {target_id}")

        await wait_for(await send("Runtime.enable"))
        await wait_for(await send("Page.enable"))
        await wait_for(await send("Page.navigate", {"url": page_url}))

        async def pump(seconds):
            end = time.time() + seconds
            while time.time() < end:
                try:
                    raw = json.loads(await asyncio.wait_for(ws.recv(), timeout=0.4))
                except asyncio.TimeoutError:
                    continue
                m = raw.get("method")
                if m == "Runtime.consoleAPICalled":
                    args = " ".join(str(a.get("value", a.get("description", "")))
                                    for a in raw["params"].get("args", []))
                    logs.append(f"{raw['params']['type']}: {args}")
                elif m == "Runtime.exceptionThrown":
                    d = raw["params"]["exceptionDetails"]
                    logs.append("EXCEPTION: " + (d.get("exception", {}).get("description")
                                                 or d.get("text", "")))

        await pump(6.0)

        res = await wait_for(await send("Runtime.evaluate",
                                        {"expression": PROBE, "returnByValue": True}))
        v = res["result"]["result"].get("value") or {}
        print("  page probe:", json.dumps(v))

        c.ok(not any(line.startswith("EXCEPTION") or line.startswith("error:")
                     for line in logs),
             "no uncaught exceptions or console errors",
             " | ".join(logs[:6]))
        c.ok(v.get("meta"), "store received channel metadata")
        c.eq(v.get("metaLen"), 6, "six channels in the UI metadata")
        c.ok(v.get("latest"), "store has a latest sample")
        c.ok((v.get("mv0") or 0) > 0, f"live millivolts in the UI ({v.get('mv0')})")
        c.ok((v.get("pctMax") or 0) > 0, f"live pct in the UI ({v.get('pctMax')})")
        heat = v.get("heat") or {}
        hh, hc = heat.get("halluxHot"), heat.get("halluxCold")
        eh, ec = heat.get("heelHot"), heat.get("heelCold")
        c.ok(bool(hh and eh), "2D heat field is built for the left foot")
        if hh and eh:
            c.ok(hh[0] > 200 and hh[2] < 120,
                 f"hallux at 100% renders hot/red {tuple(hh[:3])}")
            c.ok(eh[0] > 200 and eh[2] < 120,
                 f"heel at 100% renders hot/red {tuple(eh[:3])}")
            c.ok(hc[0] < 90 and hc[2] > hc[0],
                 f"hallux at 0% renders cold/blue {tuple(hc[:3])}")
            c.ok(ec[0] < 90 and ec[2] > ec[0],
                 f"heel at 0% renders cold/blue {tuple(ec[:3])}")
        c.ok((v.get("traceCount") or 0) > 200,
             f"trace ring is filling ({v.get('traceCount')} samples)")
        c.ok((v.get("copTrail") or 0) > 10, f"COP trail has points ({v.get('copTrail')})")
        c.eq(v.get("numericRows"), 12, "numeric readout shows 6 channels x 2 feet")
        c.eq(v.get("healthCards"), 2, "health panel shows both feet")
        c.eq(v.get("legend"), 6, "trace legend has six channels")
        c.ok((v.get("traceCanvasH") or 0) > 50, "trace canvas was sized")

        # switch to the 3D view and let Three.js initialise
        await wait_for(await send("Runtime.evaluate",
                                  {"expression": "document.querySelector"
                                                 "('#view-toggle button[data-view=\"3d\"]')"
                                                 ".click()"}))
        await pump(4.0)
        res = await wait_for(await send("Runtime.evaluate", {
            "expression": "JSON.stringify({c: document.querySelectorAll"
                          "('#foot3d canvas').length, "
                          "w: document.querySelector('#foot3d canvas')?.width||0, "
                          "feet: window.insole.view3d.feet "
                          "? Object.keys(window.insole.view3d.feet).length : -1})",
            "returnByValue": True}))
        three = json.loads(res["result"]["result"]["value"])
        c.eq(three["c"], 1, "Three.js created a WebGL canvas")
        c.ok(three["w"] > 100, f"3D canvas has real pixels ({three['w']})")
        c.eq(three["feet"], 2, "3D scene holds both feet")
        c.ok(not any(line.startswith("EXCEPTION") for line in logs),
             "no exceptions after switching to the 3D view",
             " | ".join(line for line in logs if line.startswith("EXCEPTION"))[:400])

        shots = Path(__file__).resolve().parent / "screenshots"
        shots.mkdir(exist_ok=True)
        res = await wait_for(await send("Page.captureScreenshot", {"format": "png"}))
        (shots / "ui-3d.png").write_bytes(
            __import__("base64").b64decode(res["result"]["data"]))
        await wait_for(await send("Runtime.evaluate", {
            "expression": "document.querySelector"
                          "('#view-toggle button[data-view=\"2d\"]').click()"}))
        await pump(2.5)
        res = await wait_for(await send("Page.captureScreenshot", {"format": "png"}))
        (shots / "ui-2d.png").write_bytes(
            __import__("base64").b64decode(res["result"]["data"]))
        c.ok((shots / "ui-2d.png").stat().st_size > 20000
             and (shots / "ui-3d.png").stat().st_size > 20000,
             f"screenshots written to {shots}")

        for line in logs[:10]:
            print("  console:", line[:160])


def run() -> bool:
    c = Checker("browser (headless Chrome over CDP)")
    if not CHROME:
        c.ok(True, "no Chrome/Chromium found: browser check skipped")
        return c.summary()

    http_port = free_port()
    dev_port = free_port()
    profile = fresh_tmp("chrome-cdp")
    args = ["--source", "sim", "--port", str(http_port), "--host", "127.0.0.1",
            "--recordings", str(fresh_tmp("rec-ui")),
            "--calibration", str(fresh_tmp("cal-ui")), "--log-level", "warning"]

    with Server(args, http_port) as srv:
        chrome = subprocess.Popen(
            [CHROME, "--headless=new", "--no-sandbox", "--hide-scrollbars",
             "--enable-unsafe-swiftshader", "--window-size=1600,1000",
             f"--remote-debugging-port={dev_port}",
             f"--user-data-dir={profile}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            ws_url = None
            for _ in range(60):
                try:
                    with urllib.request.urlopen(
                            f"http://127.0.0.1:{dev_port}/json/list", timeout=1) as r:
                        tabs = json.loads(r.read())
                    page = next((t for t in tabs if t["type"] == "page"), None)
                    if page:
                        ws_url = page["webSocketDebuggerUrl"]
                        break
                except Exception:  # noqa: BLE001
                    time.sleep(0.4)
            if not ws_url:
                c.ok(False, "connected to Chrome's debugger")
            else:
                asyncio.run(_cdp(c, ws_url, srv.url("/")))
        except Exception as exc:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            c.ok(False, f"browser run raised {type(exc).__name__}", str(exc))
        finally:
            chrome.terminate()
            try:
                chrome.wait(timeout=8)
            except subprocess.TimeoutExpired:
                chrome.kill()
            shutil.rmtree(profile, ignore_errors=True)
        c.ok("Traceback" not in srv.tail_log(), "no server tracebacks during the UI run")
    return c.summary()


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
