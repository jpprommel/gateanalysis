# Insole System — Shared Interface Contract (v1.4)

**This file is the single source of truth.** The build manual, the ESP32 firmware, and the
dashboard are all written against this document. If any one of them disagrees with this file,
this file wins. Do not change anything here without updating all three.

---

## 1. System architecture

```
  LEFT FOOT                                    LAPTOP
  ESP32 #1 ──┐                        ┌──────────────────────────┐
  6x FSR     │   WiFi (WebSocket)     │  bridge server (Python)  │
  USB bank   ├───────────────────────►│  - timestamps on 1 clock │     browser
             │                        │  - writes CSV recordings ├────► dashboard
  RIGHT FOOT │                        │  - relays live to UI     │     (foot heatmap,
  ESP32 #2 ──┘                        └──────────────────────────┘      record button)
  6x FSR
  USB bank
```

Both ESP32s are **WebSocket clients**. The laptop runs **one** server. This matters: it puts
both feet on a single clock, which is what makes left/right asymmetry measurements valid.
Per-board timestamps alone would drift apart.

A **USB serial fallback** must also exist in firmware (same CSV payload, printed to serial at
115200 baud). This is the guaranteed-working path for bench testing before WiFi is configured.

---

## 2. Sensor channel map — FIXED, DO NOT DEVIATE

Six sensors per foot. The ESP32 has two ADC blocks; **ADC2 is unusable while WiFi is on**, so
every sensor must land on an ADC1 pin. ADC1 exposes exactly six usable pins on the
ESP32-DevKitC-32E, so the mapping below is forced — there are no spare analog channels.

| Ch | Label  | Anatomical location          | ESP32 GPIO | Printed on board as | Physical position | Wire colour |
|----|--------|------------------------------|-----------|----------------------|-------------------|-------------|
| 0  | `hallux`   | Big toe pad               | **GPIO36** | `36`                 | Left col, 3rd from top | White  |
| 1  | `met1`     | 1st metatarsal head       | **GPIO39** | `39`                 | Left col, 4th from top | Yellow |
| 2  | `met23`    | 2nd–3rd metatarsal heads  | **GPIO34** | `34`                 | Left col, 5th from top | Green  |
| 3  | `met5`     | 5th metatarsal head       | **GPIO35** | `35`                 | Left col, 6th from top | Blue   |
| 4  | `midfoot`  | Midfoot / lateral arch    | **GPIO32** | `32`                 | Left col, 7th from top | Purple |
| 5  | `heel`     | Heel centre (calcaneus)   | **GPIO33** | `33`                 | Left col, 8th from top | Grey   |

**The six sensor pins are six consecutive pins** running down the left-hand header, starting
immediately below `3V3` and `EN`. Read top to bottom: `3V3`, `EN`, then `36 39 34 35 32 33`.
The `3V3` pin the sensors are powered from is at the very top of that same column.

Channel order in all data payloads is **always** `[hallux, met1, met23, met5, midfoot, heel]`.

**Power wire colours (convention, also FIXED so docs and diagrams agree):**

| Signal | Wire colour | Board pin |
|---|---|---|
| 3V3 supply to every FSR | **Red** | `3V3` |
| Ground return from every 10 kΩ resistor | **Black** | `GND` |

Red and black are reserved for power and must never be used for a sensor signal; the six
signal colours above are reserved for sensors and must never be used for power.

Notes that must appear in the manual:
- **There is no Arduino-style `A0`–`A5` or `D34` labelling on this board.** The silkscreen
  prints the raw GPIO numbers directly. Any tutorial or diagram showing `A0` is for a
  different board. The manual must not use `A0`–`A5` naming anywhere.
- **All six sensor pins are printed as plain numbers** — `36`, `39`, `34`, `35`, `32`, `33`.
  Confirmed against a photograph of the actual board in use (see §2.1). Earlier revisions of
  this contract claimed GPIO36/39 are printed `VP`/`VN`; that is true of some *other* DevKitC
  revisions but **not** of this board. Do not reintroduce `VP`/`VN` naming.
- GPIO34/35/36/39 are **input-only** and have **no internal pull-up or pull-down**. Fine for
  our sensors — the external 10 kΩ resistor is what defines the divider — but it also means a
  disconnected input floats, which is the classic cause of a channel reading pinned high.

### 2.1 The confirmed board — ESP32-DevKitC-32E, 38-pin, USB-C

Verified from a photograph of the user's board. Hold the board with the **antenna at the top**
and the **USB-C socket at the bottom**; then the silkscreen reads:

| Left column (top → bottom) | Right column (top → bottom) |
|---|---|
| `3V3`, `EN`, **`36`**, **`39`**, **`34`**, **`35`**, **`32`**, **`33`**, `25`, `26`, `27`, `14`, `12`, `GND`, `13`, `9`, `10`, `11`, `5V` | `GND`, `23`, `22`, `1`, `3`, `21`, `GND`, `19`, `18`, `5`, `17`, `16`, `4`, `0`, `2`, `15`, `8`, `7`, `6` |

19 pins per side, 38 total. Fixed facts about this specific board:

| Property | Value | Why it matters |
|---|---|---|
| Module | **ESP32-WROOM-32E** | Printed on the metal can |
| USB socket | **USB-C** | Not micro-USB; cable must be USB-C **data**, not charge-only |
| USB-serial chip | **CH340K** (WCH) | Determines driver + port name. **Not** a CP210x |
| macOS driver | **None required** | macOS ships `AppleUSBCHCOM.dext`; verified present on the user's macOS 26.6.2 |
| Buttons | `BOOT` (left of USB), `RST(EN)` (right of USB) | `BOOT` is the manual-download button |
| Onboard LED | **Addressable RGB (WS2812 style) on GPIO16** | Silkscreen reads `RGB -[000]-> 16`. There is **no** plain LED on GPIO2. Needs `rgbLedWrite()`, never `digitalWrite()` |
| Board origin | **Third-party clone** of the Espressif DevKitC-32E | Genuine Espressif boards have CP2102N + micro-USB + a blue GPIO2 LED. This is why online DevKitC guides disagree with this table. Pinout and footprint still match exactly, so all wiring guidance holds |

> **Never use GPIO 6, 7, 8, 9, 10, 11.** This 38-pin variant breaks them out at the bottom of
> both columns, which makes them look available. They are wired to the ESP32's internal SPI
> flash. Connecting anything to them will crash or brick the board. The six pins we use are
> all at the **top** of the left column, nowhere near these.

> **GPIO16 is reserved** by the onboard RGB status LED. Do not reuse it.
> GPIO2 is free on this board — it simply has no LED attached. A "Blink sketch on GPIO2"
> test, which many ESP32 guides open with, will appear to do nothing here. That is not a fault.

---

## 3. Analog front end

Each sensor is one voltage divider:

```
  3V3 ──── FSR ────┬──── 10 kΩ ──── GND
                   │
                   └──── GPIO (analog in)
```

More force → FSR resistance drops → divider midpoint voltage **rises** → ADC value rises.
This polarity is fixed; firmware must not invert it.

- Fixed resistor: **10 kΩ**, 1/4 W.
- ADC resolution: **12-bit (0–4095)**, attenuation `ADC_11db` for full 0–3.3 V range.
- Firmware must read with `analogReadMilliVolts()` where available, because the raw ESP32 ADC
  is significantly nonlinear and this applies the factory eFuse calibration.
- Sensors are 6 kg-rated FSRs. A rigid load-spreading disc (~10–15 mm) is glued over each
  sensing area so body weight spreads across the pad instead of point-loading it.

---

## 4. Sampling

- **Sample rate: 100 Hz** per foot (all 6 channels sampled per tick).
- All 6 channels read as close together as possible within one tick.
- Each sample carries a monotonically increasing `seq` counter (resets only on reboot) so the
  bridge can detect dropped packets.
- `t_ms` is the ESP32's own `millis()` since boot. The bridge overwrites/augments this with its
  own receive timestamp — ESP32 time is used only for detecting gaps and jitter, never as the
  authoritative clock.
- To keep WiFi efficient, firmware **batches** samples: send one WebSocket frame every ~50 ms
  containing the samples collected in that window (so ~5 samples per frame at 100 Hz).

---

## 5. Wire format

### 5.0 Transport — FIXED

| Thing | Value |
|---|---|
| Bridge TCP port | **8765** (firmware default **and** `python -m server` default) |
| Board ingest path | **`/ws`** |
| Browser UI path | **`/ws/ui`** |
| Dashboard URL | `http://<laptop-ip>:8765/` |

Both ESP32s are WebSocket **clients**; the laptop bridge is the only server. The board
default and the bridge default are the same number on purpose, so a freshly flashed board
connects with no configuration. If port 8765 is already taken, change **both** ends
(`python -m server --port N` and `set port N` on each board).

The bridge treats any WebSocket path other than `/ws/ui` as a board connection, so
`/ws/left` or `/ws?foot=right` also work and act as a foot hint if `hello` is slow.

### 5.1 ESP32 → bridge: `hello` (sent once on connect)

```json
{
  "type": "hello",
  "foot": "left",
  "fw_version": "1.0.0",
  "sample_rate_hz": 100,
  "adc_bits": 12,
  "channels": ["hallux", "met1", "met23", "met5", "midfoot", "heel"],
  "gpio": [36, 39, 34, 35, 32, 33],
  "mac": "AA:BB:CC:DD:EE:FF",
  "tare_mv": [0, 0, 0, 0, 0, 0]
}
```

`foot` is `"left"` or `"right"` and is a compile-time/NVS-stored setting on each board.

`tare_mv` is **informational only** — see §6. The board reports the tare it has stored but
does **not** subtract it; the bridge is what applies tare.

### 5.2 ESP32 → bridge: `data` (every ~50 ms)

```json
{
  "type": "data",
  "foot": "left",
  "samples": [
    {"seq": 1024, "t_ms": 10240, "mv": [812, 1433, 1201, 640, 310, 2104]},
    {"seq": 1025, "t_ms": 10250, "mv": [820, 1440, 1198, 644, 312, 2110]}
  ]
}
```

`mv` is **millivolts, integer**, in the fixed channel order from §2. Raw ADC counts are not
transmitted — millivolts are board-independent and already calibration-corrected.

### 5.3 bridge → ESP32: commands

```json
{"type": "set_foot", "foot": "right"}
{"type": "tare"}
{"type": "set_rate", "hz": 100}
```

`tare` captures the current unloaded reading per channel as a zero offset, stored in NVS.

### 5.4 bridge → browser

The bridge relays frames to the dashboard with its own clock and derived force added:

```json
{
  "type": "data",
  "foot": "left",
  "samples": [
    {"seq":1024, "t_host": 1739... , "mv":[...], "newton":[...], "pct":[...]}
  ],
  "recording": true,
  "session_id": "2026-02-14T10-31-02"
}
```

`newton` is calibrated force (null until that channel is calibrated). `pct` is 0–100 normalised
to that channel's observed working range — this is what drives the heatmap colour, so the UI
stays useful even before calibration is done.

### 5.5 Serial fallback format

One CSV line per sample, newline-terminated, at 115200 baud:

```
# foot=left fw=1.0.0 rate=100 ch=hallux,met1,met23,met5,midfoot,heel
D,1024,10240,812,1433,1201,640,310,2104
```

Lines beginning `#` are metadata/comments. Data lines begin `D,` then `seq,t_ms,` then the six
millivolt values in channel order.

---

## 6. Calibration

FSRs are nonlinear and drift. Two-stage approach:

1. **Tare (zero):** unloaded reading per channel. **The bridge subtracts this, not the board.**
   The board always transmits true measured millivolts in §5.2 `mv`. It may *store* a tare in
   NVS and reports it in `hello.tare_mv`, but it must never pre-subtract it — if both ends
   subtracted, the tare would be applied twice. Treat `hello.tare_mv` as a display/diagnostic
   value; `calibration/<foot>_<mac>.json` is authoritative.
2. **Point calibration:** user presses each sensor while standing on a bathroom scale, recording
   (known kg → mV) pairs. Fit a power-law `F = a * (mv)^b` per channel — this is the standard
   FSR response shape and fits better than a straight line.

Calibration is stored on the **laptop**, not the ESP32, as
`dashboard/calibration/<foot>_<mac>.json`:

```json
{
  "foot": "left",
  "mac": "AA:BB:CC:DD:EE:FF",
  "created": "2026-02-14T10:31:02",
  "channels": {
    "hallux": {"tare_mv": 95, "a": 0.0031, "b": 1.72, "r2": 0.98, "max_mv": 3100},
    "...": {}
  }
}
```

**Honesty requirement:** the UI must visibly mark uncalibrated channels and must never present
an uncalibrated `pct` value as if it were newtons. Relative timing and left/right comparison are
trustworthy long before absolute force is.

---

## 7. Recording / capture sessions

The dashboard needs an explicit **Start / Stop capture**. On start, the bridge opens
`recordings/<session_id>/` and writes:

- `left.csv`, `right.csv` — one row per sample:
  `seq,t_host_unix_ms,t_board_ms,hallux_mv,met1_mv,...,heel_mv,hallux_n,...,heel_n`
- `session.json` — start/stop time, firmware versions, calibration snapshot actually used,
  sample counts, dropped-packet counts per foot.

CSV with a host-clock column is deliberate: it lets these recordings be aligned later against
the existing video pipeline in the video sessions (`walking/`) using the same audio/timestamp sync approach
already used for multi-camera work.

---

## 8. Directory ownership

```
insole/v1-six-fsr/
  PROTOCOL.md      <- this file (orchestrator owns; agents read only)
  docs/            <- build manual + diagrams
  firmware/        <- ESP32 Arduino sketch
  dashboard/       <- bridge server + web UI
```

Each agent writes **only** inside its own directory.

---

## 9. Changelog

**v1.4** — Resolved the status-LED question from the same photograph, at 9× zoom.

1. **The onboard RGB LED is on GPIO16, not GPIO2.** The silkscreen beside the LED reads
   `RGB -[000]-> 16`: the data input is tied to GPIO16 through a 0 Ω link. v1.3 correctly said
   the LED was addressable but did not say where it was, and the firmware was still driving
   GPIO2 with `digitalWrite()` — so every documented blink code was dead code. Firmware now
   uses `rgbLedWrite()` on GPIO16 (core 2.x falls back to `neopixelWrite()`), and each state
   carries a **colour as well as a pattern**, which is far easier to read than counting blinks.
2. **GPIO16 reserved**; GPIO2 noted as free-but-LED-less, including the specific trap that the
   standard "Blink on GPIO2" smoke test does nothing on this board and does not indicate a fault.
3. **Board identified as a third-party clone** of the DevKitC-32E. This is the root cause of
   items 3–4 in v1.3 and item 1 here: genuine Espressif boards really do have CP2102N,
   micro-USB and a blue GPIO2 LED. The pinout and footprint match, so no wiring advice changes.

**v1.3** — Corrected §2 against a **photograph of the actual board**, plus a check of the
user's own Mac. Five claims in v1.2 were wrong or unverifiable for this hardware:

1. **`VP`/`VN` naming removed.** The board prints plain `36` and `39`. v1.1 had replaced
   `A0`–`A5` with `VP`/`VN`; that was closer but still wrong for this board. Now matches the
   silkscreen exactly.
2. **Board pinned down** as the 38-pin USB-C variant; full silkscreen map added as §2.1. The
   old "could be 30-pin or 38-pin, locate by label not position" hedge is gone — positions are
   now known and are the *easier* instruction, since all six sensor pins are consecutive.
3. **USB-serial chip is CH340K**, not CP210x. Drivers and port names differ.
4. **No macOS driver is needed.** `AppleUSBCHCOM.dext` was confirmed present on the user's
   macOS 26.6.2. The old "install CP210x first, it is more likely" advice was wrong twice over.
5. **GPIO 6–11 hazard documented.** This variant breaks out the SPI-flash pins, which look
   available and are not.

**v1.2** — Closed two gaps that the firmware and dashboard agents both independently flagged.
Added **§5.0 Transport**, which the contract previously left undefined: the bridge port is
**8765** and the board ingest path is **`/ws`**. The firmware had defaulted to 8765 and the
bridge to 8000, so the two would not have connected out of the box; the **bridge** was changed
to 8765 (rather than the firmware) because the board's default is baked into flash while the
server's is a one-line default, so a freshly flashed board now needs no port configuration.
Also disambiguated **tare** in §6: the board transmits true measured mV and never pre-subtracts
its stored tare — the bridge applies it — because §5.2 and §6 together could previously be read
as licensing both ends to subtract, which would double-count. `hello` gained an informational
`tare_mv` array. Docs, `dashboard/server/config.py`, and the troubleshooting tables were
updated; all 8 dashboard suites (425 checks) still pass.

**v1.1** — Corrected §2. The original table listed Arduino-style pin names (`A0`–`A5`,
`D34`, `D32`). That was wrong for this board: the ESP32-DevKitC-32E silkscreen prints raw GPIO
numbers, with GPIO36/39 printed as `VP`/`VN`. GPIO assignments and channel order were **not**
changed — only the human-facing labels. Added the 30-pin/38-pin variant warning and the
floating-input note. `04_full_system_wiring_diagram.png` was regenerated to match (the v1 image
also incorrectly showed a SparkFun Thing Plus with a LiPo/JST battery; the real board is a
DevKitC powered from a USB power bank).

**v1.0** — Initial contract.

