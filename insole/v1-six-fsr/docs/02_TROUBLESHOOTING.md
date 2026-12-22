# Troubleshooting

Symptom → cause → fix, organised by build phase.

**Read this first if a channel reads maximum and never changes — that is §A, and it accounts
for more faults in this build than everything else combined.**

Related: [`00_BUILD_MANUAL.md`](00_BUILD_MANUAL.md) ·
[`01_QUICK_REFERENCE.md`](01_QUICK_REFERENCE.md) ·
[`../firmware/README.md`](../firmware/README.md)

---

## A. The number one fault: a channel pinned at maximum

### Symptom

One channel reads **3100–3300 mV** (or close to 4095 in raw counts), is **completely steady**,
and does not respond to pressing the sensor at all. Often on a channel that worked an hour ago.

### Cause

**That GPIO is not connected to anything. The input is floating.**

GPIO34, GPIO35, GPIO36 and GPIO39 — which is **four of your six sensor pins** — are
**input-only** and have **no internal pull-up or pull-down resistor**. On most microcontroller
pins you can switch on an internal resistor that gently holds a disconnected input at a known
level. These four pins physically do not have that circuitry.

So when nothing is attached, the pin does not read zero. It picks up ambient electrical noise
and **settles near full scale**. A disconnected sensor therefore looks exactly like a sensor
being crushed under maximum force.

This is a property of the chip, not a fault in your build. The external 10 kΩ resistor is what
defines the divider, and it works perfectly — but **only once the wire actually reaches the
pin**.

### Fix — check in this order

1. **Is the signal wire in the correct breadboard hole?** Channel 0 → `3C`, 1 → `6C`,
   2 → `9C`, 3 → `12C`, 4 → `15C`, 5 → `18C`. Check against
   [`01_QUICK_REFERENCE.md`](01_QUICK_REFERENCE.md).
2. **Is the other end on the correct ESP32 pin, and fully seated?** `36`, `39`, `34`, `35`,
   `32`, `33` — the 3rd to 8th pins down the **left** column, in that order, with the antenna
   at the top and the USB-C socket at the bottom. Jumper sockets slip onto a neighbouring pin
   very easily. Pull it off and push it back on deliberately, reading the printed label as
   you do.
3. **Is it pushed all the way home?** A jumper that *looks* seated can be a millimetre short of
   contact. Press every end firmly.
4. **Is the FSR actually gripped by both M-F jumper sockets?** The tabs are thin and the
   sockets loosen with handling. Tug each one gently — it should not come off.
5. **Does the 10 kΩ resistor reach the `−` rail?** Without it the midpoint has no path to
   ground and floats just the same.
6. **Is the `−` rail connected to a `GND` pin?** If several channels are pinned high at once,
   this is the cause rather than any individual wire.
7. **Is the rail split?** Many large breadboards break each power rail in the middle. If the
   channels at one end work and the others do not, bridge the two halves with a short jumper.

### Confirm the diagnosis in ten seconds

Take a jumper wire and connect the suspect GPIO **directly to a `GND` pin**. The reading must
drop to roughly 0 mV. If it does, the pin and the ESP32 are fine and the problem is in your
wiring. If it stays at 3300 mV, that pin is damaged — move that channel to a spare ADC1 pin
(there are none) or use the other board.

> This is safe: connecting an input pin to ground is exactly what a pull-down resistor does.

---

## B. Phase 0–1 — software and ports

| Symptom | Cause | Fix |
|---|---|---|
| No `esp32` entry under Tools → Board | Board Manager URL missing or mistyped | Settings → Additional boards manager URLs must contain exactly `https://espressif.github.io/arduino-esp32/package_esp32_index.json`, all on one line. Then Boards Manager → install **esp32 by Espressif Systems** |
| Boards Manager download fails or stalls | Large download, flaky connection | Quit the IDE entirely, reopen, retry. It resumes from where it stopped |
| **Tools → Port is empty** | **Charge-only USB-C cable.** The most common cause by a wide margin | Swap to a known data cable — the one from an external drive or a phone you sync |
| Port still empty with a good cable | A hub, a dead USB port, or no power to the board — **not** a missing driver | Plug straight into the Mac, not a hub or dock. **The board has no power light, so do not try to diagnose this by looking at it** — see the note below this table. **No driver install is needed:** this board's USB chip is a **CH340K** and macOS 26.6.2 already carries Apple's driver for it |
| Port still empty after all of that | Genuinely rare | **Last resort only**, after the cable and port are ruled out: install WCH's package (<https://www.wch-ic.com/downloads/CH341SER_MAC_ZIP.html>), then **restart the Mac**. The port then typically appears as `/dev/cu.wchusbserial-…` instead |
| Driver installed, still no port | macOS blocked the kernel extension | System Settings → Privacy & Security → **Allow** the blocked system software → restart again |
| Only `/dev/cu.Bluetooth-Incoming-Port` listed | The board is not enumerating at all | Different cable, different port, no USB hub. A dark board is **not** evidence of anything — it has no power light |
| Two similar ports, unsure which | Normal — macOS lists `tty.` and `cu.` for the same device | Always choose the **`cu.`** one. `tty.` waits for a carrier signal the board never sends and will hang |
| Not sure which `cu.` entry is the board | Guessing from the name is unreliable | Run `ls /dev/cu.*` **unplugged**, plug in, wait 2 s, run it again. **The entry that is new is your board** — whatever it is called |
| Port appears then disappears repeatedly | Marginal cable or a loose socket | Reseat both ends. The USB-C socket is surface-soldered and can be rocked loose — if it only works at an angle, the socket is damaged; use the other board |
| `WebSocketsClient.h: No such file or directory` | Wrong WebSocket library | Manage Libraries → install **WebSockets** by **Markus Sattler** 2.7.2. *Not* "ArduinoWebsockets" by gilmaimon |
| `This sketch needs ArduinoJson 7.x` | ArduinoJson 6 installed | Manage Libraries → ArduinoJson → select **7.4.3** → Update |
| `'analogReadMilliVolts' was not declared` | An AVR/Uno board is selected, or the ESP32 core is not installed | Tools → Board → esp32 → **ESP32 Dev Module** |
| `xTaskCreatePinnedToCore was not declared` | Board set to ESP8266 or another non-ESP32 | Same fix — **ESP32 Dev Module** |
| `Sketch too big` | Non-default partition scheme | Tools → Partition Scheme → **Default 4MB with spiffs** |

> ### ⚠️ A board that shows no light at all is NORMAL before Phase 2
>
> **This board has no power LED.** The only light-emitting part anywhere on it is the RGB
> status LED near the USB-C socket, and that type of LED stays completely dark until a
> running program tells it what colour to be. Until you have uploaded firmware, it has
> nothing to say.
>
> So a **brand new, perfectly healthy, correctly powered board looks exactly like a dead
> one.** Most development boards do have a small red "I have power" light and most guides
> mention it, which is why this trips people up. Yours does not have one. **Do not go
> swapping cables, ports and boards hunting a fault that is not there.**
>
> **The only honest test of "does this board have power and a working USB connection?" is
> whether a new entry appears in `ls /dev/cu.*`.** If it does, everything is fine — power,
> cable and USB chip all work. From Phase 2 onwards the RGB LED lights up and becomes a real
> status indicator (§7.3).

### How to prove a cable carries data

```bash
ls /dev/cu.*          # unplugged
# plug the board in, wait 2 seconds
ls /dev/cu.*          # a new line = the cable works
```

This bypasses the IDE completely and is the definitive test. **The entry that is new is your
board**, whatever it is named. On this Mac the pre-existing entries are Bluetooth, the debug
console and audio devices, so the newcomer is unmistakable. It will probably look like
`/dev/cu.usbserial-` or `/dev/cu.wchusbserial-` plus a few characters — but trust the
before/after difference, not the name.

---

## C. Phase 2 — upload and blink

| Symptom | Cause | Fix |
|---|---|---|
| `Failed to connect to ESP32: Timed out waiting for packet header` | The board is not in upload mode | Click Upload; the moment it prints "Connecting", **press and hold `BOOT`** until the dots move, then release. Many DevKitC boards need this every time — it is normal |
| `A fatal error occurred: Could not open /dev/cu…` | The port is already in use | Close the Serial Monitor and any terminal holding the port, then re-select it |
| `Wrong boot mode detected` | `BOOT` held too long, or `GPIO0` held low by wiring | Release `BOOT` once the upload starts. Unplug anything connected to `GPIO0` |
| **Board will not boot, boot-loops, or prints garbage on serial after rewiring** | **Something is connected to `6`, `7`, `8`, `9`, `10` or `11`.** Those pins are wired to the ESP32's internal flash memory | Unplug the board and check that **nothing at all** is attached to `9`, `10`, `11` (bottom of the left column) or `8`, `7`, `6` (bottom of the right column). The six pins this build uses are at the **top** of the left column |
| Upload succeeds, no light at all on the board | The sketch is driving the wrong pin | On this board the onboard RGB LED is on **GPIO16**, and **GPIO2 has no LED attached** — see the note below this table. The Serial Monitor is the real test: if text scrolls, the upload worked |
| Compiles, prints `Sketch uses … bytes`, then nothing | Upload never started | Tools → Port deselects itself when the board is unplugged. Re-select it |
| Serial Monitor shows `���▒▒` | Baud mismatch | Set the dropdown to **115200** |
| Serial Monitor shows boot text, then silence | The old sketch is still running | Re-upload and watch for `Hard resetting via RTS pin` at the end |
| Upload fails only at 921600 | Marginal cable at high speed | Tools → Upload Speed → **115200** |
| `Brownout detector was triggered`, board restarts in a loop | Not enough current from the USB port | Use a port directly on the Mac, not a hub. Try a different cable |

> ### ⚠️ If a guide tells you to run the "Blink" sketch on GPIO2 to test your board
>
> **It will look like nothing happens, and that is not a fault.** Arduino's built-in *Blink*
> example, and almost every ESP32 tutorial, switches **GPIO2** on and off because most
> ESP32 boards have a plain blue LED soldered to that pin. **Your board does not.** GPIO2 is
> a perfectly ordinary free pin here with nothing attached, so switching it produces no
> light whatsoever — on a brand new, perfectly healthy board.
>
> Your board's onboard LED is a small **white-ish square part near the USB-C end** that
> lights up in **colour**. It is an **addressable RGB LED** on **GPIO16** (the silkscreen
> beside it reads `RGB -[000]-> 16`), and it needs `neopixelWrite(16, r, g, b)` rather than
> `digitalWrite()`. The Phase 2 sketch in the build manual (§2.1) already does this, which is
> why that one makes the board blink green. **Never conclude your board is dead because a
> GPIO2 blink sketch did nothing.** Judge by the Serial Monitor.

---

## D. Phase 3–4 — sensors on the breadboard

| Symptom | Cause | Fix |
|---|---|---|
| **One channel at 3100–3300 mV, dead still** | **Floating input** | **See [§A](#a-the-number-one-fault-a-channel-pinned-at-maximum)** |
| **Several channels pinned high together** | The `−` rail never reaches `GND`, so no resistor has a return path | Check the black jumper from `GND` to the `−` rail. If the rail is split mid-board, bridge both halves |
| **All six near 0 mV** | No 3.3 V at the top of the dividers | Check the red jumper `3V3` → `+` rail. Check you used the rail with `+` printed on it — the printed markings always win over position |
| Pressing `met1` moves `met23` | Two signal wires swapped | Recheck every signal wire against the table. **This fault produces data that looks completely healthy and is silently wrong** — it is worth checking all six deliberately |
| Pressing one sensor moves two channels | Two channels sharing a column, or bare resistor legs touching | Keep a one-column gap between channels. Bend or trim resistor legs so they cannot touch a neighbour |
| A channel sits mid-range and never moves | FSR tab lost contact inside the jumper socket | Reseat both sockets. Pinch a loose socket gently with pliers to tighten it |
| Readings jump wildly with nothing touching the sensors | A wire not fully seated | Press every jumper fully home, both ends |
| Value rises when pressed but never returns | Something resting on the pad, or the film is creased | Lift everything clear. A folded or kinked FSR is permanently damaged — use a new one |
| Full scale from the lightest fingertip touch | Normal for a 6 kg FSR point-loaded | Not a fault. The load-spreading disc in Phase 5 fixes it |
| Baseline creeps up over a minute of constant load | Normal FSR creep | Not a fault. `tare` sets the baseline once the build is finished |
| Readings change when you touch the breadboard | Body capacitance on a high-impedance node | Normal and harmless. It disappears once a real sensor is loaded |
| You used GPIO25/26/27 and it worked on the bench, then broke on WiFi | **Those are ADC2 pins. ADC2 stops working when the radio is on** | Move to the six contract pins. There is no workaround — ADC1 has exactly six usable pins on this module. `25`, `26`, `27` are the next three pins below `33`, so they are easy to reach for by mistake — **stop at `33`** |
| **The board stops booting, loops, or floods the Serial Monitor with nonsense right after you moved a wire** | **A wire reached `6`, `7`, `8`, `9`, `10` or `11`** — the pins wired to the internal flash memory | Unplug, then clear every wire off `9`, `10`, `11` (bottom left) and `8`, `7`, `6` (bottom right). Your six sensor pins live at the **top** of the left column; nothing in this build belongs at the bottom end |
| **The status LED stops working after you add a wire somewhere** | A wire has landed on pin `16` | Pin `16` (12th down the **right** column) is reserved — it carries the data for the onboard RGB LED. Take it off; nothing in this build uses it |

### What a healthy channel looks like

| State | Reading |
|---|---|
| Unloaded, connected | **50–250 mV**, drifting ±20 mV |
| Firm thumb | 2000–3000 mV |
| Body weight with a spreader disc | 1500–3000 mV |
| **3100–3300 mV and perfectly still** | **Disconnected** |
| 0 mV and perfectly still | No 3V3 reaching the divider |

---

## E. Phase 5 — on the insole

| Symptom | Cause | Fix |
|---|---|---|
| A channel that worked on the bench is now pinned high | A jumper shook loose during the move — floating input | [§A](#a-the-number-one-fault-a-channel-pinned-at-maximum). Expect this at least once; it is not a sign you did anything wrong |
| A channel reads high with the foot completely lifted | Tape is stretched over the sensing pad, pre-loading it | Tape the **tail only**, never across the pad |
| Same symptom, no tape on the pad | The load-spreading disc has slipped off-centre and is digging into the edge of the active area | Peel it off and re-centre it |
| `midfoot` reads nothing, ever | It is on the **medial** arch, which never touches the ground | Move it to the **outer** (lateral) edge of the foot |
| Every channel saturates the moment you stand | No load spreaders, or they are too small | Fit rigid discs 10–15 mm across — supplied washers, a coin, or discs cut from a plastic lid |
| Signal is mushy, peaks flattened | Spreaders are foam, felt or rubber | They must be **rigid**. Soft material absorbs the peaks you are trying to measure |
| A spike at heel strike, then the channel goes dead | A wire is being yanked at impact | Add 3–4 cm of slack at the ankle. Add a strain-relief tape strip 2 cm behind the sensor |
| Board resets while walking | USB cable pulled taut | Leave one loose loop between the power bank and the board. **The commonest cause of mid-walk resets** |
| You can feel the sensors underfoot, or the insole buckles | Wire tails crossing under the pad, or the bundle routed under the ball of the foot | Re-route so every tail points to the heel and the bundle runs down the **outer** edge |
| Fine standing, chaotic walking | The wire bundle is flapping | More tape — one strip every 4–5 cm, flat against the leg, never a standing loop |
| Readings differ between two runs of the same walk | The insole shifted inside the shoe | Tape the insole edge to the shoe, or use a snugger shoe |
| An FSR stopped working permanently | The film cracked at a fold, or it was soldered | FSRs do not survive sharp folds or heat. Replace it; you have twelve |

---

## F. Phase 6 — two boards

| Symptom | Cause | Fix |
|---|---|---|
| Typing a command does nothing, no error at all | **Serial Monitor line ending is "No Line Ending"** | Set the dropdown next to the baud rate to **Newline** (or "Both NL & CR"). This catches nearly everyone once |
| Still nothing | Baud is not 115200 | Set it |
| Output is an unreadable flood of `D,…` lines | The CSV stream is running | Type `stream off`, do your work, then `stream on` |
| Both boards report `foot=left` | The second board was flashed but never configured | `set foot right`, confirm with `status` |
| **The foot setting vanishes after every upload** | **Tools → Erase All Flash Before Sketch Upload is Enabled** | Set it to **Disabled**. It wipes NVS — your foot identity, WiFi credentials and tare offsets — on every single upload |
| You cannot tell which board is which | Nothing is labelled | Plug it in, type `status`. Then label it physically. Each board also reports a unique MAC address |
| The second board will not accept an upload | Needs the BOOT button | Hold **`BOOT`** while it says "Connecting" |
| Second insole's channels all read low | The `3V3` → `+` rail jumper was forgotten on the second build | Add it |

---

## G. Phase 7 — WiFi and the bridge

> **How to read the LED rows below.** The onboard LED is the small white-ish square part near
> the USB-C end. It shows a **colour** as well as a **pattern**, and the two always agree —
> green = streaming, orange = on WiFi but no bridge, blue = still joining WiFi, magenta = no
> WiFi configured, cyan = serial-only, red = samples lost. If the LED is ever dark or you
> cannot see it, `status` over serial, the bridge's terminal log and the dashboard all report
> the same state and are definitive.

| Symptom | Cause | Fix |
|---|---|---|
| LED 2 magenta blinks forever | No WiFi name stored | `set ssid` and `set pass` over serial |
| LED fast blue 5 Hz blink, never connects | Wrong SSID or password | Re-enter both. They are case-sensitive. `status` shows the SSID and whether a password is stored |
| Still never connects, credentials definitely right | **The network is 5 GHz. The ESP32 has no 5 GHz radio** | Join the 2.4 GHz network. If the router shows `MyNet` and `MyNet-5G`, use the one **without** `-5G`. If it is 5 GHz only, use a phone hotspot set to 2.4 GHz and put the laptop on it too |
| **LED slow orange 1 Hz blink — on WiFi, cannot reach the bridge** | Bridge not running, wrong `set host` IP, or the macOS firewall is blocking the port | Start the bridge, re-check `set host` against `ipconfig getifaddr en0`, and allow Python through the firewall. Board and bridge both default to port **8765** — if you override one with `--port`, run `set port <n>` on both boards to match |
| Orange slow blink, ports match | The bridge is not running | Start it: `cd insole/v1-six-fsr/dashboard && python3 -m server` |
| Orange slow blink, bridge running | Wrong IP in `set host` | Use the exact address the bridge printed. **It changes when your laptop rejoins WiFi** — re-check each session |
| Orange slow blink, IP correct | Laptop and board on different networks — often the laptop is on a guest or 5 GHz SSID | Put both on the same network. Guest networks usually block device-to-device traffic entirely |
| Orange slow blink, same network | macOS firewall blocking Python | System Settings → Network → Firewall → allow incoming connections for Python |
| Connects, then drops every few seconds | Weak signal at the ankle — your body absorbs 2.4 GHz | Move closer to the router. Signal through a leg is genuinely worse than signal through air |
| One foot appears, the other does not | The second board is unconfigured or unpowered | `status` on the missing board. Check its power bank |
| Both feet show as the same foot | Both boards have the same `foot` value | `set foot right` on the second |
| **Data flows, then stops after 30–60 s** | **The power bank auto-shut-off triggered.** An ESP32 draws so little current that many banks decide nothing is plugged in | Use a bank with a low-current or "small device" mode, or one without auto-off. Some banks stay awake if you press the button |
| Dashboard page will not load | Wrong port in the URL, or the bridge is not running | Use the exact URL the bridge printed — normally <http://127.0.0.1:8765/> |
| Dashboard loads but shows no feet | Boards connected to a different port, or not connected at all | Check the bridge's terminal log. It prints each board as it connects |
| Capture produces empty CSVs | Capture stopped before any data arrived | Confirm both LEDs are flashing **green** every 2 s *before* pressing Start |
| LED frantic red 10 Hz blinking | The sample buffer overran and samples were lost | Usually a long WiFi stall. It clears after 3 s. If it is constant, check signal strength; `status` reports `ring_dropped` |
| Numbers arrive but `seq` jumps | Dropped WebSocket frames | Signal strength. The bridge counts these in `session.json` so you can judge whether a trial is usable |
| **The LED never lights in any colour, in any state** | Rare: the firmware is driving it the wrong way for the part fitted | Everything else still works — diagnose with `status` and the dashboard. To get the light back, open `firmware/insole_firmware/config.h`, set `kStatusLedAddressable = false` and `kStatusLedPin = 2`, and re-upload. The firmware falls back to plain on/off blinking (no colours, same patterns) |
| Numbers arrive but `seq` jumps | Dropped WebSocket frames | Signal strength. The bridge counts these in `session.json` so you can judge whether a trial is usable |

---

## H. "Is my data actually good?"

Checks that catch problems no error message will tell you about.

| Check | How | What you want |
|---|---|---|
| Sample rate is real | `status` over serial | `seq` advances by **100** per 1000 ms of `t_ms`. `ring_dropped=0`, `tick_overruns=0` |
| Channels are not swapped | Press each sensor individually and watch the names | The pressed sensor's own name moves. **Do all six — swapped channels look perfectly healthy** |
| The gait pattern is physiological | Walk, then look at a trace | `heel` rises first → `met5`/`met23`/`met1` as the foot flattens → `hallux` last at push-off → all drop during swing |
| Baselines are sane | Lift the foot and watch all six | All six in **50–250 mV**. Anything at 3100+ is disconnected |
| Both feet share one clock | Check `session.json` | Both feet present, dropped counts low. The bridge timestamps both — that is the entire reason it exists |
| The numbers mean what you think | Check the dashboard's calibration markers | Before calibration you have a **normalised 0–100%**, not newtons. Timing and left/right comparison are trustworthy long before absolute force is. Never quote an uncalibrated percentage as a weight |

---

## I. Starting over

| Goal | How |
|---|---|
| Wipe a board's stored settings | `factoryreset` over serial — erases WiFi, foot identity and tare offsets, then restarts |
| Re-upload cleanly without losing settings | Keep **Erase All Flash = Disabled** and just upload again |
| Rule out the board entirely | Load the Phase 2 blink sketch. If the Serial Monitor prints `on`/`off`, the board and toolchain are fine and the fault is in your wiring. The onboard LED should blink green too, but the text is the proof |
| Rule out a sensor | Swap in another FSR. You have twelve |
| Rule out one GPIO | Jumper the pin straight to `GND`. It must read ~0 mV. If not, that pin is damaged |
| Test the whole laptop side with no hardware | `python3 -m server --source sim` — synthesises both feet so you can check the bridge and dashboard independently |
| Regenerate the diagrams in this manual | `cd docs/diagrams && python3 make_all.py` |
