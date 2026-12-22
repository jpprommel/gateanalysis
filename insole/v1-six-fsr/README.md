# v1: six loose force sensors per foot (superseded)

> **Superseded by [`../v2-ready-made`](../v2-ready-made).** Kept because its firmware, WiFi bridge, calibration maths, simulator and
> test suite are more complete than v2's, and because it is the fallback if the ready-made insoles do not work out.
> On real hardware, three of the six channels were wired and read correctly on a breadboard with small test sketches. The full firmware has not been run on a board.

Six force-sensing resistors per foot, read by an ESP32, streamed to a laptop, shown as a live
pressure map and recorded to CSV for gait analysis.

**Start here → [`docs/00_BUILD_MANUAL.md`](docs/00_BUILD_MANUAL.md)**. For a soldered version, then read
[`docs/03_PHASE_5B_PERMANENT_BUILD.md`](docs/03_PHASE_5B_PERMANENT_BUILD.md). It assumes you have
never built anything with electronics before.

---

## What's in here

| Folder | What it is |
|---|---|
| `docs/` | The build manual, quick reference, troubleshooting, and all figures |
| `firmware/` | The Arduino sketch that runs on each ESP32 |
| `dashboard/` | The laptop bridge server + browser dashboard (2D heatmap, 3D foot, capture) |
| `tools/` | `make_docx.py` — rebuilds the Word manual from the markdown |
| `PROTOCOL.md` | **The interface contract.** Firmware and dashboard were both built against it |
| `PROMPTING_GUIDE.md` | How to prompt an agent to extend this system without breaking it |

`PROTOCOL.md` is the single source of truth. If you change the pin map, the channel order, the
wire format or the port, change it there **first**, then update firmware, dashboard and docs
together — that is the one thing most likely to silently break this system.

---

## The 60-second version

**Hardware per foot:** 1× ESP32-DevKitC-32E (WROOM-32E module), 6× thin-film FSRs, 6× 10 kΩ
resistors, a USB power bank. No soldering. Each sensor forms a divider:

```
3V3 ──[ FSR ]──┬──[ 10 kΩ ]── GND
               └── GPIO (analog in)
```

**The six pins are forced and have no spares.** ESP32 ADC2 stops working the moment WiFi turns
on, so all six sensors must sit on ADC1, which exposes exactly six usable pins on this board:

| Ch | Sensor | GPIO | Printed on the board as | Where it is |
|---|---|---|---|---|
| 0 | `hallux` (big toe) | 36 | `36` | 3rd pin down the left column |
| 1 | `met1` | 39 | `39` | 4th pin down the left column |
| 2 | `met23` | 34 | `34` | 5th pin down the left column |
| 3 | `met5` | 35 | `35` | 6th pin down the left column |
| 4 | `midfoot` | 32 | `32` | 7th pin down the left column |
| 5 | `heel` | 33 | `33` | 8th pin down the left column |

There is **no `A0`–`A5` labelling on this board** — any tutorial showing `A0` is for a different
board. GPIO 34/35/36/39 are input-only with no internal pull-up, so an unconnected channel
floats high; "reads max and never changes" almost always means a loose wire.

---

## Running it

```bash
cd dashboard
python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt

./.venv/bin/python -m server --source sim    # no hardware needed - try this first
./.venv/bin/python -m server                 # real boards over WiFi
```

Then open **<http://127.0.0.1:8765/>**.

The board and the bridge both default to port **8765**, so a freshly flashed board connects
with no configuration. USB serial CSV at 115200 is always available as a fallback and needs no
WiFi at all.

---

## Status — read before trusting it

| Part | State |
|---|---|
| Build manual + figures | Complete, figures visually checked |
| Dashboard + bridge | Complete. **8 suites / 425 checks pass**, including a headless-browser run |
| Firmware | Compiles clean (ESP32 core 3.3.12, zero warnings) and is contract-verified |
| Firmware **on real hardware** | ❌ **Never run.** Only small three-channel test sketches have run on a board |
| End-to-end firmware ↔ bridge | Verified by replaying firmware-exact JSON and CSV through the real server |

The whole chain has been tested with the firmware's exact wire output, but **the full firmware has never
run on a real ESP32.** Expect first-run surprises in the physical build:
actual FSR voltage ranges, whether the power-law exponent lands in the usual 0.6–1.0 band, and
sustained 100 Hz over real WiFi with two boards.

Force readings are **not** newtons until you calibrate. Until then the dashboard shows `pct`
(0–100 of each channel's observed range) and reports newtons as empty — deliberately, so an
uncalibrated number is never mistaken for a real force.
