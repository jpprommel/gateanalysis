"""PROTOCOL.md section 6: tare, power-law fit, honesty requirement."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness import Checker, fresh_tmp  # noqa: E402
from server.calibration import (  # noqa: E402
    ChannelCal,
    FootCalibration,
    ForceEngine,
    fit_power_law,
)
from server.channels import CHANNELS  # noqa: E402

TRUE_A = 0.0031
TRUE_B = 1.72


def run() -> bool:
    c = Checker("calibration (PROTOCOL.md section 6)")

    # --- fit recovers known coefficients -----------------------------------
    pts = [(mv, TRUE_A * mv**TRUE_B) for mv in (200, 500, 900, 1500, 2400)]
    fit = fit_power_law(pts)
    c.ok(fit["ok"], "clean synthetic data fits")
    c.close(fit["a"], TRUE_A, TRUE_A * 1e-6, "recovers a")
    c.close(fit["b"], TRUE_B, 1e-6, "recovers b")
    c.close(fit["r2"], 1.0, 1e-9, "r2 is 1.0 on noiseless data")
    c.eq(fit["n_points"], 5, "counts usable points")

    noisy = [(mv, TRUE_A * mv**TRUE_B * s) for mv, s in
             zip((200, 500, 900, 1500, 2400), (1.05, 0.96, 1.03, 0.98, 1.01))]
    nf = fit_power_law(noisy)
    c.ok(nf["r2"] is not None and nf["r2"] > 0.99, "realistic noise still fits well",
         f"r2={nf['r2']}")

    c.ok(not fit_power_law([(500, 20.0)])["ok"], "single point refuses to fit")
    c.ok(not fit_power_law([(500, 20.0), (500, 25.0)])["ok"],
         "identical mV at two loads refuses to fit")
    two = fit_power_law([(500, 20.0), (1500, 90.0)])
    c.ok(two["ok"] and "2 points" in two["note"], "2-point fit warns that r2 is meaningless")
    drop = fit_power_law([(0, 0.0), (500, 20.0), (1500, 90.0), (2400, 180.0)])
    c.eq(drop["dropped"], 1, "zero-load point is dropped from the log fit")
    bad = fit_power_law([(200, 90.0), (800, 20.0), (1400, 140.0), (2000, 30.0)])
    c.ok(bad["r2"] is not None and bad["r2"] < 0.9 and "Poor fit" in bad["note"],
         "incoherent points produce a poor-fit warning", f"r2={bad['r2']}")

    # --- honesty requirement ------------------------------------------------
    cal = FootCalibration(foot="left", mac="AA:BB:CC:DD:EE:FF")
    eng = ForceEngine(cal)
    newton, pct, _ = eng.compute([800, 800, 800, 800, 800, 800])
    c.ok(all(n is None for n in newton), "uncalibrated channels give newton=None")
    c.ok(all(0.0 <= p <= 100.0 for p in pct), "uncalibrated channels still give usable pct")
    c.ok(any(p > 0.0 for p in pct), "pct is non-zero for a loaded uncalibrated channel")

    # --- tare is subtracted before the power law ----------------------------
    cal.channels["heel"] = ChannelCal(tare_mv=95.0, a=TRUE_A, b=TRUE_B, r2=0.99, max_mv=3100.0)
    eng = ForceEngine(cal)
    hi = CHANNELS.index("heel")
    newton, pct, adj = eng.compute([0, 0, 0, 0, 0, 1095])
    c.close(adj[hi], 1000.0, 1e-6, "tare_mv subtracted from raw mV")
    c.close(newton[hi], TRUE_A * 1000.0**TRUE_B, 0.01, "newton = a*(mv-tare)^b")
    c.close(pct[hi], 100.0 * 1000.0 / (3100.0 - 95.0), 0.05, "pct uses max_mv span")
    c.ok(newton[CHANNELS.index("hallux")] is None,
         "calibrating one channel does not fake the others")

    below, _, _ = eng.compute([0, 0, 0, 0, 0, 95])
    c.eq(below[hi], 0.0, "at/below tare the force is exactly 0 N, not a tiny artefact")

    clamped = eng.compute([0, 0, 0, 0, 0, 9999])[1]
    c.eq(clamped[hi], 100.0, "pct clamps at 100")

    # --- file format --------------------------------------------------------
    d = fresh_tmp("cal")
    path = cal.save(d)
    c.eq(path.name, "left_AABBCCDDEEFF.json", "file name is <foot>_<mac>.json")
    raw = json.loads(path.read_text())
    c.eq(sorted(raw.keys())[:4], ["channels", "created", "foot", "mac"],
         "top-level keys from the contract example")
    c.eq(list(raw["channels"].keys()), list(CHANNELS), "channels keyed in contract order")
    heel = raw["channels"]["heel"]
    for k in ("tare_mv", "a", "b", "r2", "max_mv"):
        c.ok(k in heel, f"channel JSON has '{k}'")
    c.eq(heel["tare_mv"], 95, "tare_mv persisted")

    back = FootCalibration.load(path)
    c.ok(back.channels["heel"].calibrated, "round-trips calibrated channel")
    c.close(back.channels["heel"].a, TRUE_A, 1e-9, "round-trips a")
    c.ok(not back.channels["met1"].calibrated, "round-trips uncalibrated channel")

    found = FootCalibration.load_for(d, "left", "AA:BB:CC:DD:EE:FF")
    c.ok(found is not None, "load_for finds the saved file by foot+mac")

    # --- single-channel redo -------------------------------------------------
    cal.channels["met1"].points = [[300.0, 15.0], [900.0, 70.0], [1800.0, 190.0]]
    res = cal.refit("met1")
    c.ok(res["ok"], "refit of one channel succeeds")
    c.ok(cal.channels["met1"].calibrated, "met1 becomes calibrated")
    c.close(cal.channels["heel"].a, TRUE_A, 1e-9, "refitting met1 leaves heel untouched")

    st = {s["label"]: s for s in cal.status()}
    c.eq(st["heel"]["calibrated"], True, "status reports heel calibrated")
    c.eq(st["met5"]["calibrated"], False, "status reports met5 uncalibrated")

    return c.summary()


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
