# Insole dashboard — bridge server + web UI

Real-time plantar-pressure visualisation and capture for the DIY insole
(2 × ESP32, 6 FSRs per foot). Implements `../PROTOCOL.md` exactly; read that
first if you are touching the firmware.

The bridge is the **only** place the authoritative clock lives. Each board runs
its own `millis()` and the two drift apart, so left/right comparison is only
valid against a single host clock. Every sample that arrives is stamped on
arrival, and that stamp (`t_host_unix_ms`) is what ends up in the CSV.

```
ESP32 left  ──┐
              ├─ WebSocket (or USB serial)  ─→  bridge (Python)  ─→  browser UI
ESP32 right ──┘                                    │
                                                   └─→ recordings/<id>/*.csv
```

---

## 1. Install

Python 3.11+ (developed on 3.13).

```bash
cd insole/v1-six-fsr/dashboard
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
```

Three dependencies: `fastapi`, `uvicorn[standard]`, `pyserial`. The frontend has
**no build step** — Three.js is vendored in `web/vendor/`, everything else is
vanilla ES modules. There is no `npm install`.

---

## 2. Run

### Simulator — start here, no hardware needed

```bash
./.venv/bin/python -m server --source sim
```

Open <http://127.0.0.1:8765>.

This synthesises physiologically plausible data for both feet: heel strike
loads `heel`, then `midfoot`, then the metatarsals, then `hallux` at push-off,
with the two feet ~50 % out of phase. Use it to learn the UI, and to tell
"my UI is broken" apart from "my wiring is broken".

```bash
--sim-pattern walk        # default, ~1.05 Hz cadence per foot
--sim-pattern calfraise   # bilateral forefoot loading, no heel
--sim-pattern stand       # quiet standing with postural sway
--sim-feet left           # single foot
--sim-rate 100            # Hz per foot
```

The pattern can also be changed live from the **simulate** dropdown above the
foot view.

### Serial — the first thing that will work on real hardware

You will have working USB serial long before you have working WiFi, so the
dashboard is fully usable in that state (everything except firmware-side
commands, which still work over serial if the firmware reads stdin).

```bash
# one board
./.venv/bin/python -m server --source serial --serial-port /dev/tty.usbserial-0001

# both boards at once
./.venv/bin/python -m server --source serial \
    --serial-port /dev/tty.usbserial-L --serial-foot left \
    --serial-port /dev/tty.usbserial-R --serial-foot right
```

`ls /dev/tty.*` to find the device on macOS (`/dev/ttyUSB*` on Linux,
`COM3` on Windows). 115200 baud per the contract.

The foot is taken from the stream's `# foot=left` comment header. Pass
`--serial-foot` only if your firmware does not emit it. `--serial-port` also
accepts pyserial URLs, e.g. `socket://127.0.0.1:5555`, which is how the test
suite exercises this path with no hardware.

### WebSocket — the real deployment

```bash
./.venv/bin/python -m server --source websocket --port 8765
```

Both boards connect **to** the bridge as clients. Point the firmware at
`ws://<your-laptop-ip>:8765/ws`. Any WebSocket path other than `/ws/ui` is
treated as a board connection; a `left`/`right` path tail (`/ws/left`) or a
`?foot=left` query acts as a hint if `hello` is slow or missing.

> The WebSocket ingest endpoint is open in **all** modes, so you can run
> `--source sim` and still plug a real board in to compare them side by side.

### Other flags

| flag | default | meaning |
|---|---|---|
| `--host` | `0.0.0.0` | bind address — must not be `127.0.0.1` or the ESP32s cannot reach it |
| `--port` | `8765` | HTTP + WebSocket port (matches the firmware default) |
| `--recordings` | `./recordings` | where captures land |
| `--calibration` | `./calibration` | where calibration JSON lives |
| `--log-level` | `info` | `debug` logs every frame; noisy |

---

## 3. What is on screen

### Header
Source mode, protocol version, channel order, a **Start capture** button, the
2D/3D toggle, **Calibrate…**, and a link dot that is green when at least one
foot is streaming.

### Pressure map
**2D map** (default) — both feet top-down, left foot on the left, toes up, as
if you were looking down at your own feet. The colour field is an
inverse-distance-weighted interpolation of the six sensors clipped to the foot
outline. Small rings mark the six actual sensor locations, coloured by the
contract's wire colours.

**3D foot** — the same data on an extruded foot mesh you can orbit (drag),
zoom (scroll) and pan (right-drag). Six emissive pads glow with load. *Reset
view* and *Top-down* restore known camera angles. If your browser has no WebGL
the panel says so and the 2D view keeps working.

**Colour = `pct`, not force.** `pct` is 0–100 relative to that channel's own
observed working range, so it is comparable *within* a channel over time but
not *between* channels or *between* feet. For absolute comparison, calibrate
and read newtons.

**COP** — the white dot is the centre of pressure, computed from the six
sensor positions weighted by load, with a ~1.6 s trail. Over a step it should
sweep heel → lateral midfoot → forefoot → hallux. It is deliberately **not**
drawn during swing phase, because a COP computed from six near-zero readings is
noise dressed up as a measurement. Gaps in the trail are real information:
they are the swing phases.

### Time series
10 s scrolling window, one panel per foot, all six channels in the contract's
wire colours. This is where gait events are actually visible: heel strike is
the grey trace rising, toe-off is the white one falling. Toggle `%` / `mV`.
Click a legend entry to hide/show a channel.

### Channels
Per-foot numeric readout: GPIO, live mV, newtons, `pct`, and a load bar.
**Uncalibrated channels show `uncal` in the newton column, never a number.**
If the whole foot is uncalibrated the card header says
*relative units only — not calibrated*.

### Connection & health
Per foot: connected state, achieved sample rate vs the nominal rate, dropped
packets (counted from gaps in the contract's `seq` field) with a percentage,
total samples, firmware version, MAC, whether the reported pin map matches the
contract, and a per-channel calibration chip.

- **Host tare** — rebaselines all six channels on the laptop from the current
  unloaded reading. Foot off the insole first.
- **Reset range** — clears the auto-range used for `pct`, which is useful after
  a tare or if a spike has squashed the colour scale.
- **Board tare (NVS)** — sends the contract's §5.3 tare command to the
  *firmware*, which stores it in the board's own flash. This is a different
  thing from the host tare; using both subtracts the baseline twice. Pick one.
  The host tare is the one the wizard uses and the one recorded in
  `session.json`.

### Capture
See §4. The recordings list reads `recordings/` on the server.

### Keyboard
`space` start/stop capture · `2` 2D view · `3` 3D view · `c` calibration ·
`esc` close dialog.

---

## 4. Recording

Press **Start capture** (or `space`). The button turns red, and elapsed time and
a per-foot sample count run live. Press again to stop.

Files land in `recordings/<session_id>/`, where `session_id` is
`YYYYmmdd-HHMMSS`:

```
recordings/20250614-153012/
├── left.csv
├── right.csv
└── session.json
```

Writing is done on a background thread with a queue, so disk I/O never stalls
the event loop or the live stream. If the writer ever cannot keep up, the
dropped count appears in `session.json` as `rows_dropped_by_writer` — it is not
silently lost.

### CSV columns (15, in this order)

| column | meaning |
|---|---|
| `seq` | the board's sequence counter — gaps mean dropped packets |
| `t_host_unix_ms` | **host** arrival time, Unix ms. Use this one. The only clock valid across both feet. |
| `t_board_ms` | the board's own `millis()`, kept for drift diagnosis |
| `hallux_mv` … `heel_mv` | tared millivolts, in contract channel order |
| `hallux_n` … `heel_n` | newtons, or empty if that channel is uncalibrated |

Channel order is always `hallux, met1, met23, met5, midfoot, heel` — the same
order everywhere in this system.

An empty `_n` cell means "not calibrated", never zero. Loading the CSV with
`pandas.read_csv` gives you `NaN`, which is correct.

### `session.json`

Start/stop times (Unix ms, UTC ISO, and local), duration, channel names, GPIO
map, the CSV column list, the source mode, protocol version, and a per-foot
block with sample counts, `seq` range, achieved Hz, firmware/MAC, and **the
calibration snapshot actually in effect at capture time** — including the tare.
A later edit to `calibration/*.json` therefore cannot retroactively change how a
past recording should be interpreted.

### Aligning with video

`t_host_unix_ms` is the laptop's wall clock. If you clap or stamp at the start
of a trial the way the `gaitkit` audio-sync pipeline does, you can find that
event in both the video audio track and the insole traces and offset from there.

---

## 5. Calibration

Two stages, per the contract. **Calibrate…** opens the wizard.

### Stage 1 — tare
Take all load off the insole and press **Capture tare (1 s average)**. The current reading
per channel becomes `tare_mv`, and every subsequent millivolt is reported
relative to it. Do this every session; FSRs drift with temperature and with how
the insole is sitting in the shoe.

### Stage 2 — known loads
Pick a channel. Apply a known load over that sensor — bathroom scales are the
usual method: stand so the sensor takes the load, read the scales, enter the
kilograms. Press **Capture point**. The wizard records (mV, newtons) and refuses
a reading at or below the tare, because that point carries no information.

Three points minimum, five or six is better, spread across the range you
actually care about (for a heel sensor, most of body weight; for the hallux,
much less). Then **Fit this channel**.

The fit is the contract's power law:

```
F = a · mv^b
```

fitted by least squares on `log F` vs `log mv`. You get `a`, `b`, and **r²**,
plus a plot of the fitted curve against your captured points.

- **r² ≥ 0.98** — good.
- **r² 0.95–0.98** — usable; look at the plot for an outlier.
- **r² < 0.95** — do not trust it. Usually one bad point, or the sensor moving
  under load. Delete the offending point and recapture.

`b` should land around 0.6–1.0 for an FSR in a voltage divider. A wildly
different exponent means the sensor was shifting.

Each channel is independent: **you can redo one channel without touching the
other five.** *Redo this channel* resets only that one.

Calibration is written to `calibration/<foot>_<mac>.json` and applied live from
then on. The file is keyed by MAC, so swapping boards does not silently apply
the wrong curve.

Uncalibrated channels keep producing a usable `pct` for the heatmap and traces,
and `newton: null` everywhere else. That is deliberate: the UI will show you
*relative* load from an uncalibrated sensor, but it will never print a number in
newtons that it cannot justify.

---

## 6. Tests

```bash
./.venv/bin/python test/run_all.py
```

Eight suites, 425 individual checks, no hardware and no network required
(~55 s):

| suite | what it checks |
|---|---|
| `test_protocol.py` | the contract's §5 example payloads, field by field, plus the serial CSV grammar |
| `test_calibration.py` | power-law fit accuracy, r², tare, the uncalibrated-means-null rule, file format |
| `test_frontend.py` | every element id the JS touches exists, every CSS class used is defined, `node --check` on each module |
| `test_live_sim.py` | starts a real server in sim mode, drives a WebSocket client, asserts frame shape, ~100 Hz, gapless `seq`, then runs a real capture and parses the resulting CSV and `session.json` |
| `test_capture_e2e.py` | drives Start/Stop over the browser's own command channel, then opens the files on disk: 15 columns in contract order, monotonic `seq`, Unix-ms host clock, ADC-range millivolts, empty (never zero) newton cells while uncalibrated, and a complete `session.json` |
| `test_ws_ingest.py` | fake ESP32s connecting over WebSocket, drop detection, §5.3 commands reaching the board |
| `test_serial.py` | the serial path end to end over `socket://`, including the `# foot=` header |
| `test_browser.py` | drives headless Chrome over CDP: no console errors, the store fills, the heat field renders hot where the load is, the 3D view creates a real WebGL canvas with both feet in it; writes screenshots to `test/screenshots/` |

`test_browser.py` needs Chrome (or Chromium/Edge); `run_all.py` skips it
cleanly if none is found. Set `CHROME=/path/to/binary` to point it somewhere
specific. Run a single suite by name:

```bash
./.venv/bin/python test/run_all.py capture browser
```

---

## 7. Layout

```
dashboard/
├── server/
│   ├── __main__.py        CLI
│   ├── app.py             FastAPI app, routes, browser command dispatch
│   ├── hub.py             per-foot state, host clock, fan-out, capture ops
│   ├── protocol.py        parse/validate the contract's messages
│   ├── calibration.py     tare, power-law fit, persistence
│   ├── recorder.py        threaded CSV writer + session.json
│   ├── channels.py        the channel map — single source of truth
│   └── sources/           serial_source.py, simulator.py
├── web/
│   ├── index.html
│   ├── css/style.css
│   ├── js/                vanilla ES modules, one per panel
│   └── vendor/            three.module.js, OrbitControls.js (r169, pinned)
├── test/                  run_all.py drives all eight suites
├── calibration/           written at runtime
└── recordings/            written at runtime
```

`server/channels.py` is the single source of truth for channel order, GPIO
numbers, wire colours and anatomy. The firmware has the same list; if they ever
disagree, the health panel's *pin map* row goes red.
