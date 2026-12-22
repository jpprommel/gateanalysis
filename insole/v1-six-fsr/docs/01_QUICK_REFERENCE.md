# Quick Reference — one page

Print this. Keep it on the desk. Full detail: [`00_BUILD_MANUAL.md`](00_BUILD_MANUAL.md).

---

## Pin and channel map — fixed, never deviate

| Ch | Name | Foot location | GPIO | **Printed on board** | Wire | Breadboard signal hole |
|---|---|---|---|---|---|---|
| 0 | `hallux` | Big toe pad | 36 | **`36`** | White | `3C` |
| 1 | `met1` | Ball, big-toe side | 39 | **`39`** | Yellow | `6C` |
| 2 | `met23` | Ball, centre | 34 | **`34`** | Green | `9C` |
| 3 | `met5` | Ball, little-toe side | 35 | **`35`** | Blue | `12C` |
| 4 | `midfoot` | Outer arch | 32 | **`32`** | Purple | `15C` |
| 5 | `heel` | Heel centre | 33 | **`33`** | Grey | `18C` |

Payload order is **always** `[hallux, met1, met23, met5, midfoot, heel]`.

## Where those six pins are — six in a row

Hold the board with the **antenna at the TOP** and the **USB-C socket at the BOTTOM**.
Your board is the **38-pin DevKitC-32E**: 19 pins per edge.

| # from top | Left column | What it is |
|---|---|---|
| 1 | **`3V3`** | Power for all six sensors → `+` rail |
| 2 | `EN` | Reset. Not used |
| 3 | **`36`** | Ch 0 `hallux` |
| 4 | **`39`** | Ch 1 `met1` |
| 5 | **`34`** | Ch 2 `met23` |
| 6 | **`35`** | Ch 3 `met5` |
| 7 | **`32`** | Ch 4 `midfoot` |
| 8 | **`33`** | Ch 5 `heel` |
| 9 | `25` | ADC2 — **do not use**, dies when WiFi starts |
| 10 | `26` | ADC2 — **do not use**, dies when WiFi starts |

`3V3` is the top pin of the left column. The six sensor pins are the **3rd to 8th** pins down
that same column, in channel order, with no gaps. `GND` is the top pin of the right column.

> ### ⚠️ There is no `A0`–`A5` and no `D34` on this board
> The DevKitC silkscreen prints **raw GPIO numbers**, with no exceptions — GPIO36 is printed
> `36` and GPIO39 is printed `39`. Any tutorial or diagram showing `A0` is for a **different
> board** — ignore its pin names. Find each pin by its **position and its printed label
> together**: get your finger there by counting, confirm by reading.

> ### ⚠️ Never connect anything to `6`, `7`, `8`, `9`, `10`, `11`
> They are at the **bottom** of both columns (`9`, `10`, `11` left; `8`, `7`, `6` right) and
> they are wired to the internal flash memory. A wire on any of them means the board will not
> boot, boot-loops, or spews nonsense on serial. The six pins you use are at the **top** of
> the left column, as far away as possible.

> ### Also spoken for: `16`
> Pin `16` (12th down the **right** column) carries the data for the onboard RGB status LED.
> Do not borrow it. Pin `2` is free on this board — nothing is attached to it.

## Power colours (manual convention — not set by the contract)

| Wire | Means | Goes |
|---|---|---|
| **Red** | 3.3 V | ESP32 `3V3` → breadboard `+` rail (~col 20) |
| **Black** | Ground (0 V) | ESP32 `GND` → breadboard `−` rail (~col 22) |

## Breadboard, per channel

| Ch | Red jumper | 10 kΩ | FSR leads | Signal → pin |
|---|---|---|---|---|
| 0 | `+` → `2A` | `3A` → `−` | `2E`, `3E` | `3C` → `36` |
| 1 | `+` → `5A` | `6A` → `−` | `5E`, `6E` | `6C` → `39` |
| 2 | `+` → `8A` | `9A` → `−` | `8E`, `9E` | `9C` → `34` |
| 3 | `+` → `11A` | `12A` → `−` | `11E`, `12E` | `12C` → `35` |
| 4 | `+` → `14A` | `15A` → `−` | `14E`, `15E` | `15C` → `32` |
| 5 | `+` → `17A` | `18A` → `−` | `17E`, `18E` | `18C` → `33` |

Lower column = top of divider. Higher column = midpoint (resistor + signal).
Holes `nA`–`nE` are one electrical point. The centre gap breaks the connection.

## The circuit

```
  3V3 ──── FSR ────┬──── 10 kΩ ──── GND
                   │
                   └──── GPIO
```

**More force → FSR resistance falls → voltage RISES → number goes UP.** Never inverted.

## Normal values

| Condition | Reading |
|---|---|
| Unloaded, connected | **50–250 mV**, jittering ±20 mV |
| Firm thumb press | 2000–3000 mV |
| **3100–3300 mV, dead still** | **NOT CONNECTED — floating input** |
| Dead 0 mV | No 3V3 reaching the divider |

## The four things that cause damage

1. **`3V3` shorted to `GND`** — trace red and black with a finger before every power-up.
2. **5 V on any GPIO** — ESP32 GPIOs are 3.3 V and are **NOT 5 V tolerant**. Instant kill.
3. **Soldering FSR tabs** — melts the film in ~2 seconds. This build needs no soldering.
4. **Reversed power** — always power through the USB socket, which makes this impossible.

Everything else — wrong hole, backwards resistor, backwards FSR, hot-unplugging — is harmless.

## Checkpoint tests

| Ph | Test that must pass |
|---|---|
| 0 | Name both rails; know `12A`+`12C` are joined and `12E`+`12F` are not; know the six sensor pins run 3rd–8th down the left column |
| 1 | Board = **ESP32 Dev Module**; the `/dev/cu.*` port that **appeared when you plugged in** is selected; **Erase All Flash = Disabled** |
| 2 | Serial Monitor prints `on`/`off` at 115200 (the pass mark). The onboard RGB LED should also blink green |
| 3 | Press the sensor → number **rises**; release → **falls back**. Five times |
| 4 | Each of the six sensors moves **its own** channel; all six rest at 50–250 mV |
| 5 | Rock toes↔heels: `heel` and the `met` channels move oppositely. Ten steps, nothing shifts |
| 6 | One board reports `foot=left`, the other `foot=right`; both physically labelled |
| 7 | Both feet in the dashboard; capture writes non-empty CSVs. Both LEDs flashing **green** |

## Top ten failure symptoms

| # | Symptom | Most likely cause |
|---|---|---|
| 1 | **Channel pinned 3100–3300 mV, never moves** | **Disconnected signal wire.** GPIO34/35/36/39 have no internal pull-up/pull-down, so an unconnected input floats high. **By far the most common fault** |
| 2 | **No port in Tools → Port** | **Charge-only USB-C cable** — almost always. No driver is needed on this Mac |
| 3 | `Failed to connect … Timed out waiting for packet header` | Hold **`BOOT`** while it says "Connecting" |
| 4 | Serial Monitor gibberish | Baud not 115200 |
| 5 | Typed command ignored, no error | Line ending is "No Line Ending" — set it to **Newline** |
| 6 | Settings vanish after each upload | **Erase All Flash Before Sketch Upload** is Enabled |
| 7 | All six channels near 0 mV | `3V3` → `+` rail jumper missing, or wrong rail |
| 8 | Several channels pinned high at once | `GND` → `−` rail jumper missing, or a split rail not bridged |
| 9 | Pressing one sensor moves a different channel | Two signal wires swapped — produces convincing, wrong data |
| 10 | Slow **orange** 1 Hz LED blink — WiFi up, no bridge | Bridge not running, wrong `set host`, or the laptop firewall is blocking port 8765 |

## Serial commands (115200, line ending **Newline**)

```
help           status         header         reboot        factoryreset
stream on      stream off     tare
set foot left|right
set ssid <name>        set pass <password>
set host <ip>          set port <n>          set path </ws>
set transport serial|wifi|both
```

## LED codes (onboard RGB LED on pin `16`)

> The small white-ish square part near the USB-C end. **Colour and pattern always agree**, so
> either one tells you the state. Nothing is attached to GPIO2 on this board.

| Colour | Pattern | Meaning |
|---|---|---|
| White | Solid on | Booting — under 1 s |
| Magenta | 2 fast blinks, pause | No WiFi configured — normal on a fresh board |
| Blue | Fast 5 Hz | Joining WiFi |
| Orange | Slow 1 Hz | On WiFi, cannot reach the bridge |
| **Green** | **Brief flash every 2 s** | **Streaming — this is the good one** |
| Cyan | 3 fast blinks, pause | Serial-only mode on purpose |
| Red | Frantic 10 Hz | Buffer overran, samples lost. Clears after 3 s |

## Commands you will retype often

```bash
ls /dev/cu.*                                   # run before AND after: new entry = board
cd insole/v1-six-fsr/dashboard
python3 -m server                              # bridge + dashboard on :8765
python3 -m server --port 9000                  # ...only if 8765 is already in use
python3 firmware/test/serial_monitor.py        # live 6-channel bar graph (needs pyserial)
```

## Diagrams

| File | Use it to |
|---|---|
| [`diagrams/fig01_pinout_card.png`](diagrams/fig01_pinout_card.png) | Physically find a pin |
| [`diagrams/fig02_breadboard_one_sensor.png`](diagrams/fig02_breadboard_one_sensor.png) | Wire the first channel |
| [`diagrams/fig03_breadboard_all_six.png`](diagrams/fig03_breadboard_all_six.png) | Wire all six |
| [`diagrams/fig04_insole_placement.png`](diagrams/fig04_insole_placement.png) | Place sensors on the insole |
| [`diagrams/fig05_wearable_assembly.png`](diagrams/fig05_wearable_assembly.png) | Mount board, wires, power bank |
| [`diagrams/fig06_voltage_divider.png`](diagrams/fig06_voltage_divider.png) | Understand the circuit |
