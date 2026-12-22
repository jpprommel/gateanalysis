# Insole Firmware — ESP32

ESP32 firmware for the DIY plantar-pressure sensing insole.
Implements [`../PROTOCOL.md`](../PROTOCOL.md) v1.0.

**Both boards run the identical binary.** The only difference between the left
and right insole is one string stored in NVS. You never edit code per board.

---

## 1. What it does

| | |
|---|---|
| **Samples** | 6 FSR voltage dividers at a fixed **100 Hz**, all six read back-to-back inside each tick |
| **Transport A** | WebSocket client → laptop bridge, batched `data` frames every ~50 ms |
| **Transport B** | CSV over USB serial at 115200 baud — **always works, needs no network at all** |
| **Commands** | `set_foot`, `tare`, `set_rate` over WebSocket; the same plus provisioning over serial |
| **Storage** | Foot identity, WiFi credentials, bridge address and tare offsets in NVS (survive reboot *and* re-flashing) |
| **Recovery** | Automatic WiFi + WebSocket reconnect with exponential backoff; sampling never stops |
| **Feedback** | Onboard addressable RGB LED on **GPIO16** — colour *and* blink pattern per state, readable with no serial monitor attached (§6) |

### Why two FreeRTOS tasks

```
  core 1 (APP_CPU)  prio 5   "sampler"    ADC only. 100 Hz. Never blocked.
        |
        |  ring buffer, 512 samples (~5 s of slack)
        v
  core 0 (PRO_CPU)  prio 3   "transport"  WiFi, WebSocket, serial, NVS
  core 1            prio 1   loopTask     deliberately idle
```

Network work stalls — DHCP, TCP retransmits, flash writes — for hundreds of
milliseconds at a time. Putting the sampler alone on core 1 with a buffer in
between means those stalls cost buffer space, never sample timing. Gait event
timing is the whole point of this device, so timing jitter is not an acceptable
trade. If the buffer ever does overrun, the lost samples are counted and
reported (`status`, and the LED goes red at 10 Hz).

---

## 2. Hardware

**Board:** ESP32-DevKitC-32E (ESP32-WROOM-32E module), **38-pin variant**, **USB-C** socket,
**CH340K** (WCH) USB-serial bridge, **addressable RGB status LED on GPIO16** — the only
light-emitting part on the board. There is **no** power LED, so an unflashed board is
completely dark. On macOS 26.6.2 no driver install is required: Apple's built-in
`AppleUSBCHCOM` DriverKit extension covers the CH34x family. This board does **not** use a
CP210x.

> **This is a third-party board** using the DevKitC-32E name and the standard 38-pin
> footprint — see `docs/00_BUILD_MANUAL.md` §0.7. The pinout is the usual DevKitC pinout and
> every wiring instruction holds. It differs from Espressif's own DevKitC in three details
> (CP210x → CH340K, micro-USB → USB-C, blue GPIO2 LED → addressable RGB on GPIO16), which is
> why some online DevKitC guides will not match the hardware in hand.

| Ch | Label | Location | GPIO | **Printed on the board as** | Wire |
|----|-------|----------|------|------------------------------|------|
| 0 | `hallux` | Big toe pad | 36 | `36` | White |
| 1 | `met1` | 1st metatarsal head | 39 | `39` | Yellow |
| 2 | `met23` | 2nd–3rd metatarsal heads | 34 | `34` | Green |
| 3 | `met5` | 5th metatarsal head | 35 | `35` | Blue |
| 4 | `midfoot` | Midfoot / lateral arch | 32 | `32` | Purple |
| 5 | `heel` | Heel centre (calcaneus) | 33 | `33` | Grey |

Channel order in **every** payload is always
`[hallux, met1, met23, met5, midfoot, heel]`.

**Physical layout.** Hold the board with the antenna at the top and the USB-C socket at the
bottom. The six sensor pins are **six consecutive pins** down the **left** column, positions
**3–8 from the top**, in channel order, immediately below `3V3` (position 1) and `EN`
(position 2). `GND` is the top pin of the right column. Left column, top to bottom:
`3V3, EN, 36, 39, 34, 35, 32, 33, 25, 26, 27, 14, 12, GND, 13, 9, 10, 11, 5V`.

**GPIO16 is reserved.** It drives the onboard RGB LED (silkscreen beside the LED package
reads `RGB -[000]-> 16`, i.e. a 0 Ω link to GPIO16). It is broken out at position 12 of the
right column, but do not reuse it for anything — doing so fights the status LED.

> **There is no `A0`–`A5` or `D34` labelling on this board.** The DevKitC
> silkscreen prints raw GPIO numbers with no exceptions — GPIO36 is printed
> `36`, GPIO39 is printed `39`. Any tutorial or diagram showing `A0` is for
> a different board — ignore its pin names.

Each channel is one divider — more force → lower FSR resistance → **higher**
voltage. Firmware never inverts this.

```
  3V3 ---- FSR ----+---- 10 kΩ ---- GND
                   |
                   +---- GPIO (analog in)
```

### Four constraints that are not negotiable

1. **ADC2 cannot be used while WiFi is active.** The radio owns that hardware.
   All six channels are on **ADC1**, which on this module exposes exactly six
   usable pins. *There are no spare analog channels.* A 7th sensor needs an
   external ADC (e.g. ADS1115 over I²C).
2. **GPIO34/35/36/39 are input-only and have no internal pull-up/pull-down.**
   Fine here — the external 10 kΩ resistor defines the divider — but a
   **disconnected input floats, usually near full scale.** That is the single
   most common wiring fault on this circuit.
3. **GPIO16 belongs to the status LED.** It is not an ADC pin and is not
   otherwise used, so there is no conflict with WiFi — but it must not be
   reassigned while the RGB LED is the status indicator.
4. **GPIO6–11 must stay unconnected.** This 38-pin variant breaks them out at
   the bottom of both columns (`9, 10, 11` left; `8, 7, 6` right), so they look
   available. They are the SPI flash bus. Anything attached to them stops the
   board booting, causes a boot loop, or produces garbage on serial. The six
   sensor pins are at the opposite end of the board.

---

## 3. Arduino IDE setup

### Core version — read this

This firmware **targets ESP32 Arduino core 3.x** and was compiled clean against
**3.3.12**, which is what Board Manager installs by default today.

It also compiles on core 2.0.x. The one deliberate design choice made for
version portability:

> **No hardware timer is used.** `timerBegin()`, `timerAttachInterrupt()` and
> `timerAlarmWrite()`/`timerAlarm()` all changed signature incompatibly between
> core 2.x (IDF4) and core 3.x (IDF5). A dedicated FreeRTOS task with a
> `micros()`-based deadline scheduler is just as precise at 100 Hz, is identical
> on both cores, and can call `analogReadMilliVolts()` directly — which a timer
> ISR must *not* do, because that function takes a lock and touches the
> calibration driver.

Other v2/v3 notes that affect you:

* `ADC_11db` still exists in core 3.x (it is the alias for the 12 dB setting the
  IDF5 driver programs — same hardware behaviour).
* `analogReadMilliVolts()` needs core **≥ 2.0.0**. There is a clearly-marked
  uncalibrated fallback in `sampler.cpp` for older cores; you should not use it.
* **ArduinoJson 6 will not compile this sketch.** The sketch `#error`s with a
  readable message if you try. Use 7.x.

### Step by step

1. **Install the ESP32 core.**
   *File → Preferences → Additional Board Manager URLs*, add:
   ```
   https://espressif.github.io/arduino-esp32/package_esp32_index.json
   ```
   Then *Tools → Board → Boards Manager…*, search `esp32`, install
   **esp32 by Espressif Systems**, version **3.3.12** (or any 3.x).

2. **Install the two libraries.** *Tools → Manage Libraries…*

   | Library Manager name | Author | Version | Repo |
   |---|---|---|---|
   | **WebSockets** | Markus Sattler | **2.7.2** | `links2004/arduinoWebSockets` |
   | **ArduinoJson** | Benoit Blanchon | **7.4.3** | `bblanchon/ArduinoJson` |

   > Watch out: there is a *different* library called **ArduinoWebsockets** by
   > *gilmaimon*. That is not this one. You want **WebSockets** by **Markus
   > Sattler**. `WiFi.h` and `Preferences.h` ship with the core — do not install
   > anything for those.

3. **Select the board.** *Tools → Board → esp32 → **ESP32 Dev Module***
   (FQBN `esp32:esp32:esp32`). Leave everything at defaults, except:

   | Setting | Value | Why |
   |---|---|---|
   | Upload Speed | 921600 | or drop to 115200 if uploads fail |
   | Flash Size | 4MB (32Mb) | |
   | Partition Scheme | Default 4MB with spiffs | the sketch uses ~84% of the app partition |
   | **Erase All Flash Before Sketch Upload** | **Disabled** | **enabling it wipes your NVS settings on every upload** |
   | Core Debug Level | None | |

4. **Open `insole_firmware/insole_firmware.ino`** and upload. If upload fails
   with "Failed to connect", hold the **BOOT** button while it says
   "Connecting…", then release.

### Command-line build (optional)

```bash
arduino-cli core install esp32:esp32@3.3.12
arduino-cli lib install "WebSockets@2.7.2" "ArduinoJson@7.4.3"
arduino-cli compile --fqbn esp32:esp32:esp32 --warnings all insole_firmware
arduino-cli upload  --fqbn esp32:esp32:esp32 -p /dev/cu.usbserial-XXXX insole_firmware
```

---

## 4. If it does not compile

Four things account for almost every first-time failure.

| Error you see | Cause | Fix |
|---|---|---|
| `WebSocketsClient.h: No such file or directory` | WebSocket library missing, or you installed the wrong one | *Manage Libraries* → install **WebSockets** by **Markus Sattler** v2.7.2. Not "ArduinoWebsockets" by gilmaimon. |
| `This sketch needs ArduinoJson 7.x...` | ArduinoJson 6 installed | *Manage Libraries* → ArduinoJson → select **7.4.3** → Update |
| `'analogReadMilliVolts' was not declared` / `'ADC_11db' was not declared` / `Preferences.h: No such file` | Wrong board selected (an AVR/Uno board is active), or the ESP32 core is not installed | *Tools → Board → esp32 → **ESP32 Dev Module***. If the esp32 group is absent, redo step 1. |
| `xTaskCreatePinnedToCore was not declared` / errors about `portMUX_TYPE` | Board is set to ESP8266 or a non-ESP32 board | Same fix — select **ESP32 Dev Module** |
| `Sketch too big` | Non-default partition scheme | *Tools → Partition Scheme* → **Default 4MB with spiffs** |
| Compiles, but **settings vanish after every upload** | "Erase All Flash Before Sketch Upload" is **Enabled** | *Tools* → set it to **Disabled** |

Reference build on core 3.3.12:

```
Sketch uses 1105419 bytes (84%) of program storage space. Maximum is 1310720 bytes.
Global variables use 63528 bytes (19%) of dynamic memory, leaving 264152 bytes
for local variables. Maximum is 327680 bytes.
```

Zero warnings with `--warnings all`.

---

## 5. Serial command reference

**115200 baud. Set the Serial Monitor line ending to "Newline" (or "Both NL &
CR") or nothing will respond.**

Every `set` writes to NVS immediately and survives reboot.

| Command | Description |
|---|---|
| `help` / `?` | List commands |
| `status` | Config, live counters, WiFi/WS state, LED state, free heap |
| `header` | Re-print the `# foot=… fw=… rate=…` header block |
| `stream on` / `stream off` | Start/stop the CSV firehose (handy so you can read text) |
| `tare` | Average 1 s of **unloaded** readings → zero offset in NVS |
| `set foot left` / `set foot right` | **Which foot this board is.** Defaults to `left`. |
| `set ssid <name>` | WiFi network name |
| `set pass <password>` | WiFi password (leave blank for an open network) |
| `set host <ip>` | Laptop bridge address, e.g. `192.168.1.100` |
| `set port <n>` | Bridge port (default `8765`) |
| `set path </ws>` | Bridge WebSocket path (default `/ws`) |
| `set transport serial\|wifi\|both` | Which transports are active (default `both`) |
| `set rate <hz>` | Sample rate, 1–200. **PROTOCOL fixes this at 100** — changing it will likely confuse the bridge. |
| `reboot` | Restart |
| `factoryreset` | Erase **all** stored settings and restart |

Notes:
* `set ssid` / `set pass` take everything to the end of the line, so values may
  contain spaces. **Trailing** whitespace is stripped.
* `status` never prints your WiFi password, only whether one is set.
* All human-readable output is prefixed `# `, which PROTOCOL §5.5 defines as a
  comment — so logging can never corrupt a host parsing the CSV stream.

### WebSocket commands (from the bridge)

```json
{"type": "set_foot", "foot": "right"}
{"type": "tare"}
{"type": "set_rate", "hz": 100}
```

After any of these the firmware re-sends `hello`, so the bridge always has
current metadata. There is no separate ack message type — the contract does not
define one.

---

## 6. LED status colours and blink codes

The onboard **addressable RGB LED on GPIO16** — the small white-ish square part near the
USB-C end of the board, and the **only** light-emitting component on it (there is no power
LED). Driven at brightness `kStatusLedBrightness` (40). Every state has both a **colour** and
a **pattern**, and the two always agree, so you can read the state at a glance or from the
corner of your eye while walking.

| Colour | Pattern | State | Meaning |
|---|---|---|---|
| **White** | Solid on | Booting | Powering up (under 1 s) |
| **Magenta** | 2 fast blinks, 1.5 s pause | No config | No WiFi SSID stored. **Serial still works** — this is normal on a fresh board |
| **Blue** | Continuous fast blink (5 Hz) | Connecting | Trying to join the access point |
| **Orange** | Slow blink (1 Hz) | WiFi, no server | On WiFi, but the bridge is not reachable. Check the bridge is running and `set host` is right |
| **Green** | Brief flash every 2 s | Streaming | Connected, data flowing. **This is the good one** |
| **Cyan** | 3 fast blinks, 1.5 s pause | Serial only | `set transport serial` — the radio is off on purpose |
| **Red** | Frantic blink (10 Hz) | Error | Sample buffer overran; samples were lost. Clears after 3 s |

Relevant settings in `config.h`:

| Setting | Value | Meaning |
|---|---|---|
| `kStatusLedPin` | `16` | The RGB LED's data line on this board |
| `kStatusLedAddressable` | `true` | Use `rgbLedWrite()` / `neopixelWrite()` rather than `digitalWrite()` |
| `kStatusLedBrightness` | `40` | 0–255. Low on purpose: these LEDs are painfully bright |

`status_led.cpp` picks the right call at compile time —
`rgbLedWrite()` on core 3.x, `neopixelWrite()` on core 2.x, selected by
`#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3`, with the header
itself behind `#if __has_include(<esp32-hal-rgb-led.h>)`. It also only writes the LED when
the state actually changes, so the RMT peripheral is not hammered every loop.
`arduino-cli compile --fqbn esp32:esp32:esp32 --warnings all` builds **clean with zero
warnings** on core 3.3.12.

> **If the LED stays dark on some other board**, set `kStatusLedAddressable = false` and
> `kStatusLedPin = 2` in `config.h` and re-upload. The firmware then falls back to plain
> `digitalWrite()` blinking, and everything apart from the colour works exactly as before.

---

## 7. Flashing board #1 as left and board #2 as right

The binary is identical. Only NVS differs.

**Board #1 (left):**
1. Flash `insole_firmware.ino`.
2. Open Serial Monitor, 115200, line ending **Newline**.
3. Type:
   ```
   stream off
   set foot left
   set ssid YourNetworkName
   set pass YourPassword
   set host 192.168.1.100
   status
   stream on
   ```
4. Confirm `status` reports `foot=left`. Label the board physically.

**Board #2 (right):** flash the *same* sketch, then repeat with
`set foot right`. Everything else is identical.

If you ever swap boards and forget which is which, `status` tells you, and the
MAC address in `hello` uniquely identifies each board to the bridge.

---

## 8. Verifying it works with nothing but the Serial Monitor

No WiFi, no bridge, no dashboard, no Python. This is the guaranteed path.

1. Plug the board in with a **USB-C data cable** (charge-only cables are a
   common time sink). No driver install is needed on macOS 26.6.2 — Apple's
   built-in CH34x driver handles the board's CH340K chip.
2. *Tools → Port* → select the port. To be sure which one it is, run
   `ls /dev/cu.*` unplugged, plug the board in, wait 2 s and run it again — the
   **new** entry is the board. *Tools → Serial Monitor*, set **115200
   baud** and line ending **Newline**.
3. Press reset. You should immediately see:
   ```
   # foot=left fw=1.0.0 rate=100 ch=hallux,met1,met23,met5,midfoot,heel
   # mac=A1:B2:C3:D4:E5:F6 gpio=36,39,34,35,32,33 adc_bits=12 transport=both
   # tare_mv=0,0,0,0,0,0 (reported only -- D lines below are TRUE measured mV, NOT tare-subtracted)
   # type 'help' for commands
   D,0,312,118,97,104,101,88,133
   D,1,322,119,97,105,101,88,133
   ...
   ```
4. **Press one sensor with your thumb.** The matching column must rise —
   column 4 is `hallux`, column 9 is `heel`:
   ```
   D,<seq>,<t_ms>,<hallux>,<met1>,<met23>,<met5>,<midfoot>,<heel>
   ```
5. Type `stream off` then `status` to check the counters.
   `ring_dropped=0` and `tick_overruns=0` is what you want.
6. Sanity-check the rate: `seq` must advance by 100 every 1000 ms of `t_ms`.

**What a healthy unloaded channel looks like:** a low, steady value, typically
**50–250 mV**. A channel sitting near **3100–3300 mV and never moving** is
almost certainly **not connected** — see the troubleshooting note about
input-only pins floating high.

### Live bar readout (optional, nicer)

```bash
python3 -m pip install pyserial
python3 test/serial_monitor.py
```

It auto-detects the port and draws a live six-channel bar graph with per-channel
min/max, measured sample rate, and sequence-gap detection.

```
  INSOLE SERIAL MONITOR   foot=left   fw=1.0.0   rate=100 Hz
  mac=AA:BB:CC:DD:EE:FF   measured= 100.0 Hz   samples=1820
  ----------------------------------------------------------------------
    hallux   685 mV |#########...................................| min    0 max  799
      met1  1433 mV |###################.........................| min 1433 max 1433
     met23  1201 mV |################............................| min 1201 max 1201
      met5   640 mV |#########...................................| min  640 max  640
   midfoot   310 mV |####........................................| min  310 max  310
      heel  2428 mV |################################............| min 2104 max 2995
  ----------------------------------------------------------------------
  seq gaps=0  samples missing=0  unparsable lines=0
```

Useful flags: `--list` (show ports), `--port <dev>`, `--raw` (dump lines),
`--cmd "set foot right"` (send a command on connect).

---

## 9. Tare: what is and is not subtracted

**The firmware transmits TRUE MEASURED MILLIVOLTS. It never pre-subtracts the
tare offset.**

`tare` averages ~1 s of unloaded readings per channel and stores the result in
NVS. That stored value is then **reported**, not applied:

* in the `hello` frame, as an additive `tare_mv` array;
* in the serial `#` header block;
* in `status`.

This is deliberate and follows PROTOCOL §6, which puts calibration — explicitly
including `tare_mv` — in `dashboard/calibration/<foot>_<mac>.json` on the
laptop. **If the firmware also subtracted it, the bridge would subtract it a
second time** and every reading would be wrong by one tare offset.

So: the board measures, the bridge calibrates. See "Contract gaps" below.

---

## 10. Contract gaps and conflicts

Implemented to the contract as written. Three things the orchestrator should
know:

1. **`hello` carries one additive field, `tare_mv`.**
   PROTOCOL §5.1 does not list it. It was added because the tare has to be
   reported somewhere and §6 keeps the subtraction on the laptop. JSON consumers
   ignore unknown keys, so this cannot break a conforming bridge — but the
   bridge should read it rather than assume a zero offset. *Every contract field
   is present, correctly named, correctly typed, and in contract order.*

2. **PROTOCOL does not specify the bridge's TCP port or WebSocket path.**
   §1 and §5 define the payloads but never the endpoint. Defaults here are
   **port 8765, path `/ws`**, both runtime-configurable (`set port`, `set path`)
   with no re-flash. **If the dashboard agent picked something else, the user
   changes it with one serial command — but the contract should be amended to
   name the endpoint.**

3. **§6 wording vs §5.2 wording on tare.**
   §6 says tare is "subtracted from everything after", which read alone could
   imply board-side subtraction; §5.2 says `mv` is millivolts, and §6 stores
   `tare_mv` in the laptop-side calibration file. These are only consistent if
   the board transmits raw and the laptop subtracts, which is what this firmware
   does. Worth tightening the wording in §6.

Everything else — channel order, GPIO map, 100 Hz, 12-bit, `ADC_11db`,
`analogReadMilliVolts`, 50 ms batching, `seq`/`t_ms` semantics, the CSV format,
115200 baud, the command set — matches the contract exactly.

---

## 11. Source layout

| File | Purpose |
|---|---|
| `insole_firmware/insole_firmware.ino` | `setup()`/`loop()`, task creation, top-level docs |
| `insole_firmware/config.h` / `.cpp` | Pin map, channel names, all contract constants |
| `insole_firmware/settings.h` / `.cpp` | NVS (Preferences) storage of foot/WiFi/bridge/tare |
| `insole_firmware/sampler.h` / `.cpp` | ADC1 setup, 100 Hz task, ring buffer, tare averaging |
| `insole_firmware/transport.h` / `.cpp` | WiFi, WebSocket client, JSON frames, CSV output |
| `insole_firmware/commands.h` / `.cpp` | WebSocket JSON commands + serial text console |
| `insole_firmware/status_led.h` / `.cpp` | Non-blocking RGB colour + blink patterns (GPIO16) |
| `test/serial_monitor.py` | Host-side live bar readout (pyserial only) |

**Threading rule:** the transport task (core 0) is the *only* task that writes
NVS or mutates `g_settings`. That single-writer rule is why the settings struct
needs no lock. The sampler task touches only the ADC, the ring buffer and the
tare accumulator.

---

## 12. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| **A channel reads ~3100–3300 mV and never changes** | **That input is not connected.** GPIO34/35/36/39 are input-only with no internal pull-down, so a floating input drifts to near full scale | Check the sensor wire and the 10 kΩ resistor to GND on that channel |
| All channels read ~0 mV | 3V3 not connected to the FSR side of the dividers | Check the 3V3 rail |
| Nothing on the Serial Monitor | Wrong baud, or a charge-only USB-C cable | 115200 baud; try another cable |
| Commands do nothing | Serial Monitor line ending is "No line ending" | Set it to **Newline** |
| Board will not boot / boot-loops / garbage on serial | Something is wired to **GPIO6–11** (SPI flash bus) | Disconnect everything from `9, 10, 11` and `8, 7, 6` at the bottom of the two pin columns |
| Settings lost after every upload | "Erase All Flash Before Sketch Upload" enabled | *Tools* → **Disabled** |
| LED does 2 magenta blinks + pause forever | No SSID stored — expected on a fresh board | `set ssid` / `set pass`, or ignore it and use serial |
| LED blinks orange slowly (1 Hz) forever | On WiFi but the bridge is unreachable | Start the bridge; check `set host` / `set port`; confirm both are on the same subnet |
| LED never lights at all | Wrong LED pin/type for the board in hand | This board's RGB LED is on **GPIO16**. On a board with a plain LED instead, set `kStatusLedAddressable = false` and `kStatusLedPin = 2` in `config.h` and re-upload |
| `ring_dropped` climbing in `status` | Transport can't keep up (very weak WiFi, or a stalled USB host) | Expected briefly during a reconnect. If persistent, try `set transport wifi` to drop the CSV load |
| `measured` rate below 100 Hz in the Python tool | Host can't keep up, or `serial_dropped` is climbing | Close the Arduino Serial Monitor — only one program can hold the port |
| Board reboots repeatedly | Brownout — power bank can't supply enough current, or it auto-shut-off on low draw | Use a different bank / cable |
