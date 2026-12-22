"""Static checks on the web UI.

No build step and no browser automation, so these catch the things that
actually break a vanilla-ES-module frontend: a syntax error, a typo'd import
path, a getElementById for an id that does not exist in index.html, and a
channel/colour table that has drifted from the contract.

The JavaScript syntax pass is skipped automatically when node is unavailable.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness import Checker, fresh_tmp  # noqa: E402
from server.channels import CHANNELS, GPIO, WIRE_COLOUR_HEX  # noqa: E402

WEB = Path(__file__).resolve().parent.parent / "web"


def run() -> bool:
    c = Checker("web UI (static)")

    index = WEB / "index.html"
    c.ok(index.is_file(), "index.html exists")
    html = index.read_text(encoding="utf-8")

    js_files = sorted((WEB / "js").glob("*.js"))
    c.ok(len(js_files) >= 10, f"frontend modules present ({len(js_files)})")
    for name in ("main.js", "store.js", "bus.js", "view2d.js", "view3d.js",
                 "traces.js", "numeric.js", "health.js", "capture.js",
                 "calibration.js", "colour.js", "footshape.js"):
        c.ok((WEB / "js" / name).is_file(), f"js/{name} exists")
    c.ok((WEB / "css" / "style.css").is_file(), "css/style.css exists")

    for vendor, minimum in (("three.module.js", 500_000), ("OrbitControls.js", 10_000)):
        p = WEB / "vendor" / vendor
        c.ok(p.is_file() and p.stat().st_size > minimum,
             f"vendored {vendor} ({p.stat().st_size if p.is_file() else 0} bytes)")

    # --- import map ---------------------------------------------------------
    m = re.search(r'<script type="importmap">(.*?)</script>', html, re.S)
    c.ok(m is not None, "index.html declares an import map")
    if m:
        imap = json.loads(m.group(1))
        three = imap["imports"].get("three")
        c.ok(bool(three), "import map maps bare 'three'")
        c.ok((WEB / three.lstrip("./")).is_file(),
             f"import map target {three} exists on disk")
        c.ok("OrbitControls" in "".join(imap["imports"].values())
             or (WEB / "vendor" / "OrbitControls.js").is_file(),
             "OrbitControls reachable")
    c.ok("unpkg" not in html and "cdn" not in html.lower(),
         "no CDN fetch at runtime: everything is vendored")

    # --- import graph resolves ---------------------------------------------
    bad: list[str] = []
    for f in js_files:
        for spec in re.findall(r"""^\s*import\s[^'"]*['"]([^'"]+)['"]""",
                               f.read_text(encoding="utf-8"), re.M):
            if spec.startswith("."):
                if not (f.parent / spec).resolve().is_file():
                    bad.append(f"{f.name} -> {spec}")
            elif spec != "three" and not spec.startswith("three/"):
                bad.append(f"{f.name} -> bare {spec!r}")
    c.eq(bad, [], "every relative import resolves and no unmapped bare imports")

    entry = re.search(r'<script type="module" src="([^"]+)"', html)
    c.ok(entry is not None and (WEB / entry.group(1)).is_file(),
         "index.html entry script exists")

    # --- element ids referenced by JS exist in the HTML ---------------------
    ids_in_html = set(re.findall(r'id="([^"]+)"', html))
    # Panels build their own markup, so ids minted inside the JS count too.
    for f in js_files:
        ids_in_html.update(
            re.findall(r"""id=\\?['"]([A-Za-z][\w-]*)""", f.read_text(encoding="utf-8"))
        )
    missing: list[str] = []
    for f in js_files:
        src = f.read_text(encoding="utf-8")
        for wanted in re.findall(r"""getElementById\(['"]([^'"]+)['"]\)""", src):
            if wanted not in ids_in_html:
                missing.append(f"{f.name}: #{wanted}")
        for sel in re.findall(r"""querySelectorAll?\(['"]#([A-Za-z0-9_-]+)""", src):
            if sel not in ids_in_html:
                missing.append(f"{f.name}: #{sel}")
    c.eq(missing, [], "every id the JS looks up exists in index.html")

    # --- CSS classes used by the JS are defined -----------------------------
    css = (WEB / "css" / "style.css").read_text(encoding="utf-8")
    defined = set(re.findall(r"\.([a-zA-Z][\w-]*)", css))
    used: set[str] = set()
    for f in js_files:
        src = f.read_text(encoding="utf-8")
        for grp in re.findall(r"""(?:className|class)\s*=\s*['"]([^'"{}]+)['"]""", src):
            used.update(grp.split())
        for grp in re.findall(r"""el\(['"][a-z]+['"],\s*['"]([^'"]+)['"]""", src):
            used.update(grp.split())
    undefined = sorted(u for u in used if u not in defined and not u.startswith("ch-"))
    c.eq(undefined, [], "every CSS class the JS applies is styled")

    # --- contract tables mirrored correctly in the frontend ------------------
    hello_like = (WEB / "js" / "store.js").read_text(encoding="utf-8")
    for field in ("newton", "pct", "t_host", "seq", "mv"):
        c.ok(field in hello_like, f"store.js handles the section 5.4 field '{field}'")
    allsrc = "".join(f.read_text(encoding="utf-8") for f in js_files)
    for ch in CHANNELS:
        c.ok(ch in allsrc, f"frontend references channel '{ch}'")
    c.ok("uncal" in allsrc, "frontend has an explicit uncalibrated marker")
    c.ok(str(GPIO[0]) in allsrc or "gpio" in allsrc, "frontend surfaces GPIO numbers")
    c.ok(any(col.lower() in allsrc.lower() for col in WIRE_COLOUR_HEX),
         "frontend uses the contract wire colours")

    # --- syntax ------------------------------------------------------------
    node = shutil.which("node")
    if not node:
        c.ok(True, "node not installed: JS syntax check skipped")
    else:
        tmp = fresh_tmp("jscheck")
        errs = []
        for f in js_files + [WEB / "vendor" / "OrbitControls.js"]:
            dst = tmp / (f.stem + ".mjs")
            dst.write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
            r = subprocess.run([node, "--check", str(dst)],
                               capture_output=True, text=True)
            if r.returncode != 0:
                errs.append(f"{f.name}: {r.stderr.strip().splitlines()[-1][:160]}")
        c.eq(errs, [], f"all {len(js_files)} modules parse as ES modules (node --check)")
        shutil.rmtree(tmp, ignore_errors=True)

    return c.summary()


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
