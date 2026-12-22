# Build Manual — DIY Plantar-Pressure Sensing Insoles

**For someone who has never built anything with electronics.**

You already write Python and run a computer-vision pipeline. None of that helps here, and
none of it is needed. This manual assumes you have never pushed a wire into a hole before.
Every term is defined before it is used.

This manual implements [`../PROTOCOL.md`](../PROTOCOL.md). Where this manual and that file
disagree, **that file wins** — tell the project owner so this one gets fixed.

---

## How to use this manual

There are eight phases. Each one ends with a **Checkpoint**. Do not start the next phase
until the current checkpoint passes. This is not politeness — it is the entire debugging
strategy. If you wire all twelve sensors and then nothing works, you have twelve suspects.
If you check after each step, you always have exactly one.

| Phase | What you do | Time |
|---|---|---|
| 0 | Orientation and safety — read, touch nothing | 20 min |
| 1 | Install the software | 30–45 min |
| 2 | Blink an LED — prove the computer can talk to the board | 15 min |
| 3 | One sensor on a breadboard | 30 min |
| 4 | All six sensors on the breadboard | 60–75 min |
| 5 | Move the sensors onto a real insole | 90–120 min |
| 6 | Build the second foot | 45–60 min |
| 7 | Go wireless, see real data | 30–45 min |

Total: roughly **6 to 8 hours**. Spread it over several sessions. Phase 5 is the longest and
the fiddliest; do it when you are not tired.

**Companion files**

- [`01_QUICK_REFERENCE.md`](01_QUICK_REFERENCE.md) — one page. Print it. Keep it next to you.
- [`02_TROUBLESHOOTING.md`](02_TROUBLESHOOTING.md) — when something is wrong.
- [`../firmware/README.md`](../firmware/README.md) — the full firmware reference.

---
---

# Phase 0 — Orientation and safety

**Time: 20 minutes. Nothing to build yet. Read this.**

## 0.1 What you are building

Six pressure sensors go under each foot, inside your shoe. Each sensor's signal goes to a
small computer strapped to your shin. That computer samples all six sensors 100 times per
second and sends the numbers over WiFi to your laptop. Two feet, two sets of six, one laptop.

That is the whole system. There are only four kinds of part.

## 0.2 The parts, in plain language

### The ESP32-DevKitC-32E board (you have 2)

![Your board, annotated](diagrams/fig01_pinout_card.png)

**That is a photograph of your actual board, with everything you need ringed and labelled** —
the six sensor pins, `3V3`, `GND`, the two buttons, the USB chip, the USB-C socket and the
pins you must never touch. **Keep that page open or printed beside you for the whole build**;
it will answer "which pin is that?" faster than any amount of reading. The thing to notice
straight away is that **the six sensor pins are six consecutive pins running down the left
edge**, near the top — you are not going to be hunting all over the board.

![Figure 1 — pinout card](diagrams/fig01_pinout_card.png)

A small circuit board about the size of two sticks of chewing gum, with a silver metal box
on it and two rows of pins sticking out of the long edges. The silver box is the actual
computer and the WiFi radio. The pins are how you connect things to it.

It is a complete computer: processor, memory, WiFi, Bluetooth. It costs a few pounds. It
runs one program at a time, which you load from your laptop over a USB cable.

**One board per foot.** They never connect to each other. Each one talks only to your laptop.

> **"Pin" means one metal post on the edge of the board.** Each pin does a different job and
> each one has its job printed next to it on the board in tiny white letters. That printing
> is called the **silkscreen**. You will be reading it a lot. A phone camera's zoom is the
> easiest way to read it.

**Hold the board the same way every time.** Lay it flat on the desk with the **silver metal
box and the zig-zag printed antenna at the TOP**, and the **USB-C socket at the BOTTOM**,
nearest to you. Every instruction in this manual — "the left column", "the 3rd pin down" —
assumes that exact orientation. Turn the board around and left becomes right.

Held that way, your board has **19 pins down the left edge and 19 down the right edge**, and
this is exactly what is printed beside each one:

| # from top | Left column | Right column |
|---|---|---|
| 1 | **`3V3`** | `GND` |
| 2 | `EN` | `23` |
| 3 | **`36`** | `22` |
| 4 | **`39`** | `1` |
| 5 | **`34`** | `3` |
| 6 | **`35`** | `21` |
| 7 | **`32`** | `GND` |
| 8 | **`33`** | `19` |
| 9 | `25` | `18` |
| 10 | `26` | `5` |
| 11 | `27` | `17` |
| 12 | `14` | `16` |
| 13 | `12` | `4` |
| 14 | `GND` | `0` |
| 15 | `13` | `2` |
| 16 | `9` | `15` |
| 17 | `10` | `8` |
| 18 | `11` | `7` |
| 19 | `5V` | `6` |

**Now the good news, and it is very good news.** Every pin shown in **bold** above is a pin
this build uses, and they are all in the **left column**, all clustered at the top:

- The six sensor pins — **`36`, `39`, `34`, `35`, `32`, `33`** — are **six consecutive pins**,
  positions **3rd through 8th from the top** of the left column, in that order. Channel 0 is
  the first of them and channel 5 is the last. You will not have to hunt around the board.
- The **`3V3`** pin that powers all six sensors is at the **very top of that same left
  column**, two above the first sensor pin.
- A `GND` pin sits at the **top of the right column** — directly opposite `3V3`.

So the entire sensor side of this build happens along one edge of the board, in one short run
of pins. Find `3V3` at the top left, and everything else you need is immediately below it.

> ### ⚠️ Never connect anything to `6`, `7`, `8`, `9`, `10` or `11`
>
> Look at the **bottom** of the two columns in the table above. You will see pins printed
> `9`, `10`, `11` on the left and `8`, `7`, `6` on the right. They look like six perfectly
> good spare pins going begging. **They are not spare.** They are wired to the memory chip
> inside the silver box — the chip that stores your program. Connect anything to them and the
> board will refuse to start, restart over and over in a loop, or pour nonsense characters
> into the Serial Monitor.
>
> Nothing in this build goes anywhere near them, and avoiding them is easy: **the six pins
> you use are at the TOP of the left column** and these six are at the **BOTTOM of both
> columns**, as far away as it is physically possible to be on this board. If one of your
> jumper wires has ended up down at the bottom end, you are working on the wrong end of the
> board — move it back up.

**There is exactly one light on this board**, near the USB-C end: a small **white-ish square
part** that lights up in **colour** — green, blue, red, magenta and so on. That is an
**addressable RGB LED**, and once the real firmware is running it is how the board tells you
what it is doing without any cable or screen (the full colour list is in §7.3). It is wired
to the pin printed `16`, and the silkscreen next to it says so: `RGB -[000]-> 16`.

> ### Before you load a program, the board stays completely dark. That is normal.
>
> **There is no separate red "power" light on this board**, even though most development
> boards have one and most tutorials mention it. An addressable RGB LED stays dark until a
> running program tells it what colour to be, so a brand new, perfectly healthy board shows
> **no light whatsoever** when you first plug it in.
>
> Do not read anything into that, and above all do not start swapping cables and boards
> because "nothing lit up". The real test that your board has power and a working connection
> comes in §1.5, and it is done on your laptop, not by looking at the board.

> **Leave the pin printed `16` alone.** It is spoken for — it carries the data for that RGB
> LED. It is the 12th pin down the **right** column, nowhere near the six you use, so you are
> very unlikely to touch it by accident. Just do not borrow it for anything.

### The FSRs — force-sensitive resistors (you have 12)

Thin plastic strips, roughly the thickness of two sheets of paper, with a round pad at one
end and two flat metal tabs at the other. The round pad is the part that senses. The tabs
are where you connect wires.

An FSR is a **variable resistor**. Resistance is how hard it is for electricity to get
through something — measured in **ohms**. With nothing pressing on the pad, an FSR's
resistance is enormous (over a million ohms, effectively "blocked"). Press on the pad and the
resistance falls, down to a couple of thousand ohms under body weight.

The FSR does not produce a voltage. It does not produce a number. It only changes how hard it
is for electricity to pass. Turning that into a number is what Phase 3 is about.

> **FSRs are not precision instruments.** They are repeatable enough to tell you *when* your
> heel struck and *roughly* how hard. They are not a laboratory force plate. The honest value
> of this system is timing and left/right comparison, not absolute newtons.

### The 10 kΩ resistors (you need 12 — one per sensor)

Small beige or blue cylinders with a wire coming out of each end and coloured stripes around
the body. A **fixed resistor** — its resistance never changes. "10 kΩ" means ten thousand ohms.

**Resistors have no front and no back.** You can put them in either way round. This is one of
the few things in this build you genuinely cannot get wrong.

To check a resistor is 10 kΩ, read its stripes. The common 4-stripe version reads
**brown, black, orange**, then a gold or silver stripe set slightly apart from the others.
The 5-stripe version reads **brown, black, black, red**, then gold/silver. If you are unsure,
it does not matter much: anything from 4.7 kΩ to 22 kΩ will work for this circuit, as long as
**every channel uses the same value**. Mixed values give you six channels that cannot be
compared to each other.

### The breadboard

A white plastic rectangle covered in several hundred small holes. It lets you build circuits
by pushing wires into holes instead of soldering. Nothing is permanent. **This is a workbench,
not part of the final product** — in Phase 5 everything moves onto the insole.

**How a breadboard is wired inside — this is the only thing you must understand about it.**

```
   + - - - - - - - - - - - - - - - - - - - - - +     <- power rail: ALL holes
   - - - - - - - - - - - - - - - - - - - - - - -        in this long line are
                                                        joined to each other
     1  2  3  4  5  6  7  8 ...
  A  o  o  o  o  o  o  o  o           ^
  B  o  o  o  o  o  o  o  o           |  these five holes
  C  o  o  o  o  o  o  o  o           |  (column 1, rows A-E)
  D  o  o  o  o  o  o  o  o           |  are joined to each other
  E  o  o  o  o  o  o  o  o           v  and to nothing else
     ======== centre channel ========        <- the gap BREAKS the connection
  F  o  o  o  o  o  o  o  o
  G  o  o  o  o  o  o  o  o
  H  o  o  o  o  o  o  o  o
  I  o  o  o  o  o  o  o  o
  J  o  o  o  o  o  o  o  o

   - - - - - - - - - - - - - - - - - - - - - - -
   + - - - - - - - - - - - - - - - - - - - - - +
```

Three rules:

1. **Hole 1A, 1B, 1C, 1D and 1E are the same electrical point.** A metal clip under the
   plastic joins them. Put a wire in 1A and another in 1C and those two wires are connected.
2. **The gap down the middle breaks the connection.** 1A–1E is one point; 1F–1J is a
   completely separate point. They are not joined.
3. **The long lines at the top and bottom edges — the "power rails" — run the whole length of
   the board.** Every hole in the red `+` line is one point. Every hole in the blue `−` line
   is another. They exist so that you can get power to many places without a rat's nest.

That is it. Everything else about breadboards follows from those three rules.

> **Which rail is which?** Boards vary. Some print `+` outermost, some innermost. **The
> printed `+` and `−` markings always win over any rule of thumb.** Look at your actual board
> before you plug anything in. On many large breadboards the rails are also split in the
> middle — if a rail seems dead halfway along, that is why. Bridging the two halves with a
> short jumper is the fix.

### Jumper wires

Short wires with a plug on each end. Two kinds:

- **M-M (male-male)** — a metal pin on both ends. Goes breadboard-to-breadboard.
- **M-F (male-female)** — a pin on one end, a small socket on the other. The socket end grips
  a flat FSR tab. This is how you connect sensors with no soldering.

### USB power banks and USB cables

The power bank is the battery. It plugs into the ESP32 with a USB cable and runs it.

> **Not all USB cables carry data.** Many cables that come with phones and power banks are
> charge-only — they have power wires but no data wires. A charge-only cable will power the
> board perfectly and your laptop will never see it. This wastes a lot of people's evening.
> You need at least one known **data** cable. Phase 2 is the test for this.

## 0.3 You cannot break it by getting this wrong

Read this before you start worrying.

- **Plugging a wire into the wrong hole does nothing.** You get a wrong reading. You move the
  wire. Nothing is damaged.
- **Resistors cannot go in backwards.** There is no backwards.
- **FSRs cannot go in backwards.** Their two tabs are interchangeable.
- **Unplugging things while powered is fine** for this circuit. Nothing here stores enough
  energy to matter.
- **You cannot get an electric shock.** The whole circuit runs at 3.3 volts. A 9 V battery on
  your tongue is nearly three times this. Your skin will not even notice it.
- **You cannot brick the board with bad code.** If your program crashes the board, you upload
  a different one. The board has a permanent bootloader you cannot erase from the IDE.
- **Pressing the wrong button on the board does nothing worse than restart it.**

## 0.4 The genuine short list of things that cause damage

Four things. Only four. Learn these and stop worrying about the rest.

| Do not | Why | What happens |
|---|---|---|
| **Connect `3V3` directly to `GND`** with a wire or a resistor-free path | This is a **short circuit** — power flowing straight back to ground with nothing in the way | Board gets hot, your laptop's USB port shuts itself off, possible permanent damage to the board's regulator. **Always check before plugging the USB in.** |
| **Put `5V` (or `VIN`) onto any GPIO pin** | **ESP32 GPIO pins are 3.3 V and are NOT 5 V tolerant.** This is the single most common way people destroy an ESP32 | Instantly and permanently kills that pin, often the whole chip. There is no recovery |
| **Solder onto FSR tabs** | The FSR is a plastic film sandwich. The tabs conduct heat straight into it | The plastic melts, the layers deform, the sensor is ruined in about two seconds. **This build requires no soldering at all** |
| **Connect the power bank's `+` to the board's `GND`** (reversed power) | Current flows backwards through the board | Usually destroys the regulator. Using the USB socket makes this impossible — which is why we only ever power the board through USB |

Everything on that list involves **power**. Signal wires in the wrong hole are harmless. So:

> **The habit that prevents all four: before you plug the USB cable in, trace the red wire
> and the black wire with your finger, from end to end. Red must never arrive at a black
> hole. That one check, every time, is the whole safety procedure.**

## 0.5 What "ground" means

Voltage is always a *difference* between two points, like altitude is always measured from
some reference. **Ground is the agreed zero point.** Every voltage in the circuit is measured
relative to it.

Practically: **every part of the circuit must share the same ground**, or the numbers are
meaningless. In this build that is automatic, because everything connects to the same board's
`GND` pins. The pin is labelled `GND` on the silkscreen. There are several `GND` pins and they
are all the same point internally — use whichever is convenient.

In this manual, **black wire always means ground, red wire always means 3.3 V power.**

> **Note for the record:** `PROTOCOL.md` fixes the six *sensor* wire colours but does not
> specify colours for power and ground. Red = 3V3 and black = GND is a near-universal
> convention and is what this manual and all its diagrams use.

## 0.6 ⚠️ The pin-naming warning — read this now, save yourself an hour

You will search for ESP32 tutorials. Most of what you find will show pins called
**`A0`, `A1`, `A2`…** or **`D34`, `D32`**.

**Your board has no such pins.** Not hidden, not alternative names — they do not exist.

The ESP32-DevKitC-32E prints **raw GPIO numbers** on its silkscreen. Where a tutorial says
`A0`, that tutorial is about a *different board* (a SparkFun Thing Plus, an Adafruit Feather,
a NodeMCU clone). Its pin names do not transfer.

The only two exceptions on your board: **there are none.** Every pin is printed as its plain
number, including the two that some other ESP32 boards give special names to. Here are the
six you will use, with where to put your finger:

| GPIO | What is actually printed next to the pin | Where it is |
|---|---|---|
| GPIO36 | **`36`** | 3rd pin down the left column |
| GPIO39 | **`39`** | 4th pin down the left column |
| GPIO34 | **`34`** | 5th pin down the left column |
| GPIO35 | **`35`** | 6th pin down the left column |
| GPIO32 | **`32`** | 7th pin down the left column |
| GPIO33 | **`33`** | 8th pin down the left column |

Six pins, one after the other, straight down the left edge, starting two below `3V3`.

> If you find yourself looking for a pin called `A0`, stop. You are reading the wrong
> tutorial. Come back to [Figure 1](diagrams/fig01_pinout_card.png).

**There is also a stale diagram in this repository.**
`04_full_system_wiring_diagram.png` was originally drawn with `A0`–`A5`
labels, a SparkFun Thing Plus board and a LiPo battery. None of those are correct for your
hardware. It has since been regenerated — but if you are looking at an old copy, **ignore its
pin names, its board shape and its battery.** This manual and `PROTOCOL.md` are correct.

## 0.7 Your board: the 38-pin DevKitC with a USB-C socket

You have the **ESP32-DevKitC-32E, 38-pin variant**, built around an **ESP32-WROOM-32E**
module, with a **USB-C** socket. This manual is written for exactly that board. There is no
"if yours is different" — we know what yours is.

Confirm it in ten seconds, so you know you are reading the right instructions:

1. Hold the board the standard way: **silver box and antenna at the top**, **USB-C socket at
   the bottom**.
2. Count the pins down **one** long edge — just one side. You should get **19**.
3. Read the top three labels on the **left** edge. They should say **`3V3`**, **`EN`**,
   **`36`**.

If all three match, every pin position in this manual applies to your board exactly.

> **One thing worth knowing, so online guides do not confuse you.** Your board is a
> **third-party board** that uses the DevKitC-32E name and the standard 38-pin footprint. The
> pin layout is the normal DevKitC layout, so every wiring instruction in this manual holds
> exactly. Three small details differ from the boards Espressif themselves sell, and those
> three differences are behind most of the confusing advice you will hit online:
>
> 1. Those guides say the USB chip is a **CP210x** and tell you to install its driver. Yours
>    is a **CH340K**, and this Mac already has what it needs — see §1.5.
> 2. They say the socket is **micro-USB**. Yours is **USB-C**.
> 3. They say there is a plain **blue LED on GPIO2**. Yours has an **addressable RGB LED on
>    GPIO16** instead, and nothing at all on GPIO2 — see §2.1.
>
> None of this makes your board worse — it is a perfectly good board, and in two of those
> three ways a nicer one. It just means that when a guide tells you to do something about a
> driver, a micro-USB cable or a blue LED, **this manual is right and the guide is talking
> about a different board.**

> **You can trust the position *and* the label.** Some ESP32 development boards come in
> several layouts, which is why so much advice online says "never count pin positions". Your
> board is a known quantity, so from here on each instruction gives you **both** — for
> example *"the 3rd pin down the left column, printed `36`"*. Use the position to get your
> finger to the right place, then read the printed label to confirm before you push a wire
> on. Position gets you there; the label proves you are there.

## 0.8 Check what you actually have

Some of your kit was reported from memory. Check these four things now, before you need them.

**1. How are your FSRs terminated?** Look at the tab end of one sensor.

| What you see | What to do |
|---|---|
| Two flat metal tabs, about 2.5 mm apart (a 0.1-inch header footprint) | Perfect. The **female end of an M-F jumper** pushes straight onto a tab. Use one jumper per tab |
| Two bare stranded wires | Also fine. Twist each one tight, then push it into the female end of an M-F jumper and tape the joint |
| A small 2-pin plastic plug | Easiest of all if you have a matching socket; if not, treat it as the tab case and clip onto the metal inside |

In all three cases the method is the same: **never insert the FSR's own tabs into the
breadboard.** The tabs are too thin to grip, they fall out, and levering them bends the film.
Always go sensor → M-F jumper → breadboard.

**2. Do you have load-spreading discs?** Look for small rigid discs or washers, roughly
10–15 mm across, in with the sensors.

You need one per sensor. The reason is mechanical: a 6 kg-rated FSR with your whole body
weight on a sharp point will read maximum constantly and tell you nothing. A rigid disc glued
over the sensing pad spreads that weight across the full active area, which is what the sensor
is calibrated to measure.

If you do not have them, any of these works as well:

- **A coin.** A UK 5p or a US dime is close to the right size. Cheapest option.
- **Nylon or metal washers**, 12 mm outer diameter.
- **Discs cut from a plastic lid** (a yoghurt pot or milk-bottle cap) with scissors. Free, and
  easy to make exactly the diameter of your sensor pad.

The disc must be **rigid and flat**, must be **slightly smaller than or equal to the sensing
pad**, and must be **centred on it**. Glue it on with a dab of superglue or double-sided tape.
Rigid matters: foam, felt and rubber all spread the load but also absorb it, which flattens
your signal.

**3. Do you have USB-C cables?** Your board's socket is **USB-C** — the small oval one that
plugs in either way up. Check that you have at least one cable that fits it, and plan to buy
a **short** USB-C cable for the final wearable build.

**4. Do you have a data cable?** You cannot tell by looking. Phase 2 is the test.

---

### ✅ Checkpoint 0 — do not continue until this works

**The test:** answer these five questions out loud without looking anything up.

1. Which rail on your breadboard is `+` and which is `−`? *(Look at your actual board.)*
2. Are holes **12A and 12C** connected to each other? *(Yes — same column, same side.)*
3. Are holes **12E and 12F** connected to each other? *(No — the centre gap separates them.)*
4. Where are the six sensor pins, and which six pins must never be touched? *(Six in a row
   down the left column, 3rd to 8th from the top, printed `36`, `39`, `34`, `35`, `32`, `33`.
   Never `6`, `7`, `8`, `9`, `10` or `11`, at the bottom of both columns.)*
5. Name the four things that can actually damage the hardware.

| If you cannot answer | Do this |
|---|---|
| Q1 — rails | Look along your breadboard's long edges for a printed `+` and `−`. If there is no printing, the red line is `+` and the blue line is `−` |
| Q2 / Q3 — holes | Re-read §0.2, "How a breadboard is wired inside". This is the single most important concept in the build |
| Q4 — the pins | Re-read the pin table in §0.2. Short answer: the six you use sit immediately below `3V3` and `EN` at the top of the left column; the six you must avoid are at the bottom of both columns |
| Q5 — damage list | Re-read §0.4. Short answer: short 3V3 to GND, 5 V on a GPIO, soldering an FSR, reversed power |

---
---

# Phase 1 — Software setup

**Time: 30–45 minutes, most of it downloads. You need internet.**

Nothing is wired yet. This phase installs the tool that sends programs to the board.

## 1.1 Install the Arduino IDE

1. Go to **<https://www.arduino.cc/en/software>**.
2. Download **Arduino IDE 2.x** for macOS. Pick the build matching your Mac:
   **Apple Silicon** for M1/M2/M3/M4, **Intel** otherwise. If unsure: Apple menu → *About This
   Mac*. "Chip: Apple M…" means Apple Silicon.
3. Open the downloaded `.dmg` and **drag the Arduino icon into Applications**.
4. Launch it from Applications. The first launch is slow and macOS may ask you to confirm you
   want to open an app downloaded from the internet. Click **Open**.

> **What the Arduino IDE is:** a text editor plus a compiler plus an uploader. You write a
> program ("sketch"), it converts it into something the ESP32 understands, and it pushes it
> down the USB cable. That is all it does.

## 1.2 Teach the IDE about ESP32 boards

Out of the box the IDE knows nothing about ESP32. You add it.

1. In the menu bar: **Arduino IDE → Settings…** (on some versions: *File → Preferences*).
2. Find the box labelled **Additional boards manager URLs**.
3. Paste in exactly:
   ```
   https://espressif.github.io/arduino-esp32/package_esp32_index.json
   ```
4. Click **OK**.
5. Open **Tools → Board → Boards Manager…**. A panel appears on the left.
6. Type `esp32` in its search box.
7. Find **"esp32" by Espressif Systems**. Click **Install**.

> This downloads about 200 MB of compiler and takes several minutes. The progress bar stalls
> at various points — that is normal, leave it. Install version **3.3.12** or any 3.x.

## 1.3 Install the two libraries

A **library** is reusable code someone else wrote. This project needs exactly two.

1. Open **Tools → Manage Libraries…**.
2. Search `WebSockets`. Install **"WebSockets" by Markus Sattler**, version **2.7.2**.
3. Search `ArduinoJson`. Install **"ArduinoJson" by Benoit Blanchon**, version **7.4.3**.

> **Read the author names.** There is a different library called **ArduinoWebsockets** by
> *gilmaimon*. It is not the one you want and the sketch will not compile against it. You want
> **WebSockets** by **Markus Sattler**.
>
> **ArduinoJson must be 7.x.** Version 6 will not compile this project — the sketch stops with
> a readable error telling you so.

## 1.4 Select the board

1. Plug the ESP32 into your Mac with a **USB-C data cable**. **Nothing will light up** — that
   is completely normal, see §1.5.
2. **Tools → Board → esp32 → ESP32 Dev Module**.

> **"ESP32 Dev Module" is correct**, even though your board is called a DevKitC. "ESP32 Dev
> Module" is the generic entry that covers it. Do not pick anything with another vendor's name.

3. Set these under **Tools**. Leave everything else alone:

| Setting | Value | Why it matters |
|---|---|---|
| Upload Speed | `921600` | Drop to `115200` if uploads fail |
| Flash Size | `4MB (32Mb)` | |
| Partition Scheme | `Default 4MB with spiffs` | The sketch needs ~84% of the app partition |
| **Erase All Flash Before Sketch Upload** | **`Disabled`** | **If this is Enabled, every upload wipes your WiFi settings and your left/right identity.** Check it |
| Core Debug Level | `None` | |

## 1.5 Find the serial port

The **serial port** is the name macOS gives your USB-connected board. You must select the
right one or the upload goes nowhere.

> ### Your board will not light up yet. That is normal.
>
> **There is no power light on this board.** The only light-emitting part anywhere on it is
> the RGB LED described in §0.2, and that kind of LED stays completely dark until a program
> tells it what colour to be. You have not loaded a program yet.
>
> So when you plug the board in and **absolutely nothing happens**, your board is fine. This
> catches people out badly, because most development boards do have a little red "I have
> power" light, and most guides mention it. Yours does not have one.
>
> **The real proof that the board has power, a data cable and a working USB chip is that a
> new serial port appears** — which is exactly what the rest of this section is about. From
> Phase 2 onwards the RGB LED lights up and becomes a genuine status indicator.

> ### You do not need to install a driver. Really.
>
> The small black chip beside the USB-C socket is what converts USB into serial. On your
> board it is a **CH340K**, made by a company called **WCH** — hold the board under a good
> light and you can read `CH340K` printed on it.
>
> Your Mac runs **macOS 26.6.2**, and we have checked it directly: **Apple's own driver for
> that family of chips is already installed and active.** Plug the board in and a new serial
> port simply appears, with no setup at all.
>
> So: **download nothing, install nothing, restart nothing.** Most ESP32 guides open with a
> driver download. Skip that step — on this Mac with this board it is not needed, and
> installing drivers you do not need is a good way to create problems you did not have.

**The reliable way to identify the port — a before-and-after comparison.** Do not try to
guess which name belongs to your board. Make the Mac tell you.

1. **Unplug the board.** Open **Terminal** (Applications → Utilities → Terminal) and run:
   ```bash
   ls /dev/cu.*
   ```
   Look at the list it prints. These are the ports your Mac already has on its own —
   Bluetooth, the debug console, audio devices. **None of them is your board.**
2. **Plug the board in** with a USB-C data cable and **wait about two seconds.**
3. Run exactly the same command again:
   ```bash
   ls /dev/cu.*
   ```
4. **Compare the two lists. One entry is new. That new entry is your board.** It does not
   matter what it is called; it matters that it was not there thirty seconds ago.

The new entry will **probably** look like `/dev/cu.usbserial-` or `/dev/cu.wchusbserial-`
followed by a few characters. Treat that as "probably looks like", not a promise — the name
depends on which driver macOS used and the trailing characters differ board to board.
**The before-and-after comparison is the fact; the name is just a label.**

5. Back in the Arduino IDE, open **Tools → Port** and select that same entry.

> **Why `cu.` and not `tty.`?** macOS shows both for the same device. Always pick **`cu.`**.
> The `tty.` version waits for a hardware signal the board does not send, and will hang.
>
> **Ignore `/dev/cu.Bluetooth-Incoming-Port`.** It is always there and is never your board.

### If no port appears at all

Work through these in order. The first one is the answer far more often than everything else
put together.

1. **Try a different USB-C cable.** You need a **data** cable, and a great many USB-C cables
   — the ones that come with phones, power banks and headphones especially — carry power
   only. A charge-only cable powers the board perfectly happily and your laptop still never
   sees it. Borrow the cable from an external hard drive, or from a phone you sync rather
   than just charge.
2. **Try a different USB port**, directly on the Mac, not through a hub or a dock.
3. **Re-run the before-and-after test above**, slowly and carefully, allowing a full two
   seconds after plugging in. It bypasses the Arduino IDE completely and is the definitive
   answer to "is the Mac seeing this board at all?".
4. **Do not judge by looking at the board.** There is no separate power light on it, so a
   healthy, properly powered board looks exactly like a dead one until our firmware is
   running. A new name in `ls /dev/cu.*` is the only honest test.
5. **Last resort, and you will almost certainly never need it: WCH's own driver package.**
   Apple's built-in driver already handles the CH340K on your Mac, so only consider this
   after the cable and the USB port have both genuinely been ruled out. The official package
   is <https://www.wch-ic.com/downloads/CH341SER_MAC_ZIP.html>. If you install it, **restart
   the Mac**; if macOS blocks it, go to **System Settings → Privacy & Security**, click
   **Allow** for the blocked system software, and restart again. With that package installed
   the port name typically changes to something like `/dev/cu.wchusbserial-` plus a few
   characters — which is one more reason to trust the before-and-after comparison rather than
   any particular name.

> **For the record: your board does not use a CP210x chip.** Many ESP32 guides tell you to
> install the Silicon Labs CP210x driver first. That advice is for different boards. Yours is
> a **CH340K**, and it needs nothing installed on this Mac.

---

### ✅ Checkpoint 1 — do not continue until this works

**The test:** all four of these are true at the same time.

1. **Tools → Board** shows **"ESP32 Dev Module"**.
2. **Tools → Port** shows a `/dev/cu.*` entry that is **not** Bluetooth, and it is selected.
3. **Tools → Erase All Flash Before Sketch Upload** is **Disabled**.
4. `ls /dev/cu.*` in a terminal lists an entry that **was not there** before you plugged the
   board in.

| Symptom | Likely cause | Fix |
|---|---|---|
| No `esp32` group under Tools → Board | Boards Manager URL wrong or install failed | Re-check the URL in Settings for typos, then re-run Boards Manager. The whole URL must be on one line |
| Port list is empty | Charge-only USB-C cable | Swap cables. Test with `ls /dev/cu.*` before and after plugging in |
| Port still empty with a known data cable | USB port or hub, not a driver | Plug straight into the Mac, never a hub or dock. **Do not try to judge this by looking at the board — it has no power light.** Only after trying another cable and port, consider the WCH package (§1.5, step 5) |
| Only `/dev/cu.Bluetooth-Incoming-Port` listed | The board is not enumerating | Different cable, different port, no hub. The board staying dark tells you nothing — there is no power light on it |
| Board Manager download fails partway | Flaky connection | Quit the IDE completely, reopen, retry. It resumes |
| Two ports appear and you do not know which | Normal — macOS lists `tty.` and `cu.` for one device | Pick the **`cu.`** one |

---
---

# Phase 2 — First contact: blink

**Time: 15 minutes. Still no wiring.**

This phase does one thing: proves your laptop can send a program to the board. It is
deliberately first. Once it passes, "my computer cannot talk to the board" is permanently
eliminated as an explanation for anything that goes wrong later.

## 2.1 Type the sketch

1. **File → New Sketch**.
2. Delete everything in the window.
3. Type or paste this exactly:

```cpp
// Phase 2 - prove the toolchain works. No wiring needed.
#define RGB_LED_PIN 16

void setup() {
  Serial.begin(115200);
}

void loop() {
  rgbLedWrite(RGB_LED_PIN, 0, 40, 0);   // green, dim
  Serial.println("on");
  delay(500);
  rgbLedWrite(RGB_LED_PIN, 0, 0, 0);    // off
  Serial.println("off");
  delay(500);
}
```

> **What it does:** `setup()` runs once at power-on. `loop()` runs forever after that.
> `rgbLedWrite` sets the colour of the onboard RGB LED — the three numbers are red, green
> and blue, each from 0 (off) to 255 (blindingly bright). `0, 40, 0` is a gentle green.
> `delay(500)` waits half a second. `Serial.println` sends text up the USB cable.

> **Which light to watch, and why it is not blue.** Your board's onboard LED is an
> **addressable RGB LED**: one small white-ish square part near the USB-C end of the board,
> which can light up in any colour. It is wired to **GPIO16** — the silkscreen right next to
> it reads `RGB -[000]-> 16`. Most ESP32 tutorials instead promise "the blue LED on GPIO2
> will flash". **On your board GPIO2 has no LED attached at all**, so that tutorial sketch
> would look dead even on a perfectly healthy board. The sketch above drives the real LED on
> the real pin, so you should see a green blink.
>
> You may also see `neopixelWrite` used for this in older examples. It still works, but the
> ESP32 core now calls it `rgbLedWrite` and warns if you use the old name, so this manual
> uses the new one.
>
> Even so, **the Serial Monitor is the test that counts**, which is why the checkpoint below
> is built around it. Light is a nice bonus; text is proof.

4. **File → Save**, name it `blink_test`, save anywhere.

## 2.2 Upload it

1. Click the **→ (right arrow)** button in the top-left of the IDE. That is **Upload**.
2. Watch the black panel at the bottom. You will see compiling messages, then:
   ```
   Connecting........_____
   ```
   then a progress bar of dots, then **`Hard resetting via RTS pin...`**

> **If it sits on `Connecting......._____` and then fails:** your board needs help entering
> upload mode. Find the button on the board labelled **`BOOT`** (sometimes `IO0`). Click
> **Upload**, and the moment the IDE prints "Connecting", **press and hold `BOOT`** until the
> dots start moving, then let go. Many DevKitC boards need this every single time. It is normal
> and not a fault.

## 2.3 Watch it

1. Open **Tools → Serial Monitor**.
2. Set the baud rate (the dropdown at the right of the Serial Monitor) to **115200**.
3. You should see `on` / `off` scrolling once per second. **This is the result that matters.**
4. Now look at the board. You should **also** see the small white-ish square part near the
   USB-C end blinking **green**, in time with the text. That is the onboard RGB LED. It is a
   welcome confirmation, but the text is what you judge by.

> **"Baud" is the speed of the serial connection.** Both ends must use the same number or you
> get gibberish. 115200 is used everywhere in this project.

---

### ✅ Checkpoint 2 — do not continue until this works

**The test:** the Serial Monitor prints `on` and `off` alternately, once per second, at
115200 baud.

That one test proves both directions at once: the upload reached the board, and the board can
talk *back* to your laptop, which every later phase depends on. You should **also** see the
onboard RGB LED blinking green near the USB-C end — pleasant confirmation, but the scrolling
text is the pass mark. If the text scrolls and the light does not, you have still passed.

| Symptom | Likely cause | Fix |
|---|---|---|
| `Failed to connect to ESP32: Timed out waiting for packet header` | Board not in upload mode | Hold **`BOOT`** while it says "Connecting", release when dots move |
| `A fatal error occurred: Could not open /dev/cu...` | Port in use, or wrong port | Close the Serial Monitor, close any other terminal using it, re-select the port |
| `'rgbLedWrite' was not declared in this scope` | The ESP32 core you installed is older than 3.x | Boards Manager → **esp32 by Espressif Systems** → update to **3.3.12** (§1.2) |
| Text scrolls but no green light | Harmless | You have passed. The LED is a bonus; the text is the proof |
| Serial Monitor shows `���▒▒` gibberish | Wrong baud | Set the dropdown to **115200** |
| Serial Monitor shows boot text then nothing | Sketch did not actually upload | Re-upload; watch for "Hard resetting" at the end |
| `Sketch uses … bytes` then nothing happens | Compile succeeded, upload never started | Check **Tools → Port** is still selected. It unselects when the board is unplugged |
| Board restarts over and over, or the Serial Monitor fills with nonsense | **Something is connected to `6`, `7`, `8`, `9`, `10` or `11`** — the pins wired to the internal memory chip | Unplug the board and remove every wire from those six pins at the bottom of the two columns. Nothing in this build belongs there (§0.2) |
| Everything works, then the port vanishes mid-session | Cable or connector wiggle | Reseat both ends. The USB-C socket is soldered to the surface of the board and can be rocked loose — be gentle with it |

---
---

# Phase 3 — One sensor on a breadboard

**Time: 30 minutes. First actual wiring.**

One sensor. One resistor. Four wires. Get this working and the remaining five are the same
thing again.

## 3.1 What you are building and why

![Figure 6 — the voltage divider](diagrams/fig06_voltage_divider.png)

The ESP32 can measure a **voltage**, but the FSR changes **resistance**. The circuit that
converts one into the other is a **voltage divider**.

**The analogy.** Imagine 3.3 volts as water pressure pushing down a pipe. Put two narrow
sections in that pipe, one after the other, and measure the pressure at the point between
them. If the *upper* narrow section opens up, more pressure gets through to the middle, so the
reading rises.

**The circuit.**

```
  3V3 ──── FSR ────┬──── 10 kΩ ──── GND
                   │
                   └──── GPIO (the ESP32 measures here)
```

**The behaviour, which is fixed by the contract and never inverted in firmware:**

> **More force → FSR resistance falls → the voltage at the middle RISES → the number goes UP.**

Press harder, get a bigger number. That is the only direction you need to remember.

With nothing pressing, the FSR's resistance is enormous, almost nothing gets through, and the
middle sits near 0 V — typically **50–250 mV**. Stand on it and the middle climbs toward
2500–3000 mV.

## 3.2 Wire it

![Figure 2 — one sensor on the breadboard](diagrams/fig02_breadboard_one_sensor.png)

Work with **the USB cable unplugged**. Plug it in only at step 9.

**Reading hole addresses:** `2A` means the hole in **column 2**, **row A**. Column numbers are
printed along the middle channel of the breadboard. Row letters are printed down the sides.

1. Put the **breadboard** in front of you, long edge horizontal, with the column numbers
   readable.
2. Take a **red M-M jumper**. Push one end into the **`+` power rail** and the other end into
   **hole `2A`**.
3. Take a **10 kΩ resistor**. Push one leg into **hole `3A`** and the other leg into the
   **`−` power rail**. Either way round. Bend the legs gently with your fingers if they do not
   reach; they are soft.
4. Take **two M-F jumpers**. Push the **male (pin) ends** into **hole `2E`** and **hole `3E`**.
5. Push the **female (socket) ends** onto the **two metal tabs of one FSR**, one per tab.
   Either tab to either jumper — the FSR has no polarity.
6. Take a **white M-M jumper** (channel 0 is `hallux`, white). Push one end into
   **hole `3C`**.
7. Push its other end onto the ESP32 pin printed **`36`** — the **3rd pin down the left
   column**, with the antenna at the top and the USB-C socket at the bottom. It sits two
   below `3V3` and directly below `EN`. Read the label before you push it on.
   *(See [Figure 1](diagrams/fig01_pinout_card.png).)*
8. Take a **red M-M jumper** from the ESP32 pin printed **`3V3`** — the **very top pin of the
   left column** — to the **`+` rail**, and a **black M-M jumper** from a pin printed **`GND`**
   — the **top pin of the right column** is the handiest — to the **`−` rail**.
9. **Trace the red wire and the black wire with your finger, end to end.** Red must go
   `3V3` → `+` rail → `2A`. Black must go `GND` → `−` rail → the resistor. They must never
   meet. **Now** plug the USB cable in.

> **Why `3C` and not `3B` or `3D`?** It does not matter electrically — `3A` through `3E` are
> all the same point. `3C` is used because the diagrams use it and because it keeps the hole
> above and below free. Consistency makes mistakes visible.

> **Why does the signal wire come off column 3 and not column 2?** Column 3 is the *middle* of
> the divider — the point between the FSR and the 10 kΩ resistor. Column 2 is the top, which is
> just 3.3 V. Measuring there would tell you nothing.

## 3.3 Read it

1. **File → New Sketch**, delete everything, paste this:

```cpp
// Phase 3 - read one sensor on GPIO36, the pin printed "36" on the board.
#define SENSOR_PIN 36

void setup() {
  Serial.begin(115200);
  analogSetPinAttenuation(SENSOR_PIN, ADC_11db);  // full 0-3.3 V range
}

void loop() {
  int mv = analogReadMilliVolts(SENSOR_PIN);
  Serial.print("mV = ");
  Serial.println(mv);
  delay(100);
}
```

2. **Upload** it. Open the **Serial Monitor** at **115200**.
3. Numbers scroll past, ten per second.
4. **Press the FSR's round pad with your thumb.** The number must rise.
5. Let go. It must fall back.

> **What good looks like:** resting somewhere in **50–250 mV**, rising smoothly to
> **2000–3000 mV** under a firm thumb, falling back within a second of release.
>
> **The number will never be perfectly still.** ±20 mV of jitter at rest is normal and
> expected. The firmware's job is to handle that, not yours.

> **If it sits at 3100–3300 mV and does nothing:** your wire is not actually connected.
> GPIO36 is an *input-only* pin with no internal pull-up or pull-down, so when nothing is
> attached it floats high. **A pinned-high channel means a broken connection, every time.**
> This is by far the most common fault in this build.

---

### ✅ Checkpoint 3 — do not continue until this works

**The test:** press the sensor pad and the number in the Serial Monitor **rises**. Release it
and the number **falls back**. Repeat five times and get the same behaviour each time.

| Symptom | Cause | Fix |
|---|---|---|
| **Stuck at 3100–3300 mV, never moves** | **Nothing connected to GPIO36 — the pin is floating high.** The single most common fault | Check all of: the white wire really is in `3C`; its other end is on the pin printed `36`, the 3rd down the left column, and not a neighbouring pin; the FSR's tabs are gripped by the jumper sockets; the 10 kΩ resistor reaches the `−` rail |
| Stuck near 0 mV, never moves | No power reaching the top of the divider | Check the red wire goes `3V3` → `+` rail, and that the other red jumper goes `+` rail → `2A`. Check your `+` rail is the one with the `+` printed on it |
| Number moves, but only between 0 and 50 mV | FSR tab not properly gripped — intermittent contact | Reseat both jumper sockets. Squeeze them gently with pliers if they are loose |
| Jumps around wildly with nothing touching it | Loose wire somewhere | Push every jumper fully home. A jumper that looks seated can still be a millimetre short |
| Rises when pressed but never comes back down | Something is resting on the pad, or the sensor is creased | Lift the sensor clear. If it is folded or kinked, the film is damaged — use another |
| Reads full scale as soon as you touch the pad at all | Normal for a 6 kg FSR under a fingertip | Not a fault. Phase 5's load-spreading disc fixes this for real use |
| Numbers scroll but are gibberish | Wrong baud | Set the Serial Monitor to **115200** |

---
---

# Phase 4 — All six sensors on the breadboard

**Time: 60–75 minutes. Repetitive, not difficult.**

Six copies of Phase 3, side by side, in a fixed order you must not change.

## 4.1 The channel map — this is the contract

Channel order is fixed by `PROTOCOL.md` and every other part of the system depends on it. Wire
them in this order.

| Ch | Name | Where it goes on the foot | GPIO | **Printed on the board as** | Wire colour |
|---|---|---|---|---|---|
| 0 | `hallux` | Big toe pad | GPIO36 | **`36`** — 3rd down the left column | **White** |
| 1 | `met1` | 1st metatarsal head — ball, big-toe side | GPIO39 | **`39`** — 4th down the left column | **Yellow** |
| 2 | `met23` | 2nd–3rd metatarsal heads — ball, centre | GPIO34 | **`34`** — 5th down the left column | **Green** |
| 3 | `met5` | 5th metatarsal head — ball, little-toe side | GPIO35 | **`35`** — 6th down the left column | **Blue** |
| 4 | `midfoot` | Midfoot / lateral arch | GPIO32 | **`32`** — 7th down the left column | **Purple** |
| 5 | `heel` | Heel centre | GPIO33 | **`33`** — 8th down the left column | **Grey** |

> **Read that right-hand column again — the six pins are in a row.** Channel 0 to channel 5
> runs straight down the left edge of the board without a single gap, starting two pins below
> `3V3`. Wire them top to bottom in channel order and the six signal wires will fan out in a
> neat row with nothing crossing.

> **Why these six pins and no others.** The ESP32 has two analog-to-digital converter blocks,
> ADC1 and ADC2. **ADC2 stops working the moment WiFi turns on** — the radio takes that
> hardware. ADC1 exposes exactly six usable pins on this module. So this mapping is *forced*.
> There are no spare analog channels and no alternatives to swap to. A seventh sensor would
> need an external ADC chip.

> **Do not substitute a "nearby" pin.** `25`, `26` and `27` — which on your board are the
> next three pins straight down the left column, immediately below `33` — are also analog
> pins and look like reasonable alternatives. They are on ADC2. They will read beautifully on
> the bench and then return garbage the instant the board joins WiFi. **Stop at `33`.** Use
> the six pins in the table and no others.

## 4.2 The breadboard layout

![Figure 3 — all six sensors](diagrams/fig03_breadboard_all_six.png)

Each channel uses **two adjacent columns**. There is a one-column gap between channels so you
can tell them apart at a glance.

**Build one channel completely, then the next.** Do not run all the red wires first — if you
make a mistake you will not know which channel it is in.

| Ch | Colour | Red jumper | 10 kΩ resistor | FSR lead 1 | FSR lead 2 | Signal wire → pin |
|---|---|---|---|---|---|---|
| 0 `hallux` | White | `+` rail → **`2A`** | **`3A`** → `−` rail | **`2E`** | **`3E`** | **`3C`** → **`36`** |
| 1 `met1` | Yellow | `+` rail → **`5A`** | **`6A`** → `−` rail | **`5E`** | **`6E`** | **`6C`** → **`39`** |
| 2 `met23` | Green | `+` rail → **`8A`** | **`9A`** → `−` rail | **`8E`** | **`9E`** | **`9C`** → **`34`** |
| 3 `met5` | Blue | `+` rail → **`11A`** | **`12A`** → `−` rail | **`11E`** | **`12E`** | **`12C`** → **`35`** |
| 4 `midfoot` | Purple | `+` rail → **`14A`** | **`15A`** → `−` rail | **`14E`** | **`15E`** | **`15C`** → **`32`** |
| 5 `heel` | Grey | `+` rail → **`17A`** | **`18A`** → `−` rail | **`17E`** | **`18E`** | **`18C`** → **`33`** |

The six pins in that last column are the 3rd, 4th, 5th, 6th, 7th and 8th pins down the left
edge of the board, in that order — so the finished job looks like six wires stepping neatly
down one side.

Plus the two power feeds, done **once** for the whole board:

| Feed | From ESP32 pin | Where that pin is | To |
|---|---|---|---|
| Power | **`3V3`** | Very top of the left column | `+` rail, around **column 20** |
| Ground | **`GND`** | Top of the right column | `−` rail, around **column 22** |

> **The pattern, if you prefer to think in rules:** for each channel, the **lower-numbered
> column** is the top of the divider (red jumper from `+` rail, FSR lead). The
> **higher-numbered column** is the midpoint (10 kΩ down to `−` rail, FSR lead, and the signal
> wire to the GPIO). Exactly as in Phase 3, six times over.

> **If your wire colours do not match the contract** — the resistor packs and jumper packs do
> not always contain white, purple or grey — then use whatever you have, but **write the
> channel name on a strip of tape and wrap it round each wire near the sensor end.** The
> colours exist so that you can identify a wire in six months' time. Any scheme achieves that;
> no scheme does not.

## 4.3 Read all six

1. **File → New Sketch**, paste:

```cpp
// Phase 4 - read all six channels in contract order.
const int PINS[6] = {36, 39, 34, 35, 32, 33};
const char* NAMES[6] = {"hallux", "met1", "met23", "met5", "midfoot", "heel"};

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < 6; i++) analogSetPinAttenuation(PINS[i], ADC_11db);
}

void loop() {
  for (int i = 0; i < 6; i++) {
    Serial.print(NAMES[i]); Serial.print("=");
    Serial.print(analogReadMilliVolts(PINS[i]));
    Serial.print("  ");
  }
  Serial.println();
  delay(200);
}
```

2. **Upload**, open the **Serial Monitor** at **115200**.
3. You get one line, five times a second:
   ```
   hallux=118  met1=97  met23=104  met5=101  midfoot=88  heel=133
   ```
4. **Press each sensor in turn** and confirm the correct name rises. Say it out loud:
   *"pressing hallux, hallux went up."*

**This step is the whole point of Phase 4.** It is not enough that six numbers move — the
*right* number must move. Two swapped channels produce data that looks perfectly healthy and is
silently wrong. Check all six, one at a time.

---

### ✅ Checkpoint 4 — do not continue until this works

**The test:** press each of the six sensors individually. Each time, **the matching named
channel rises and the other five stay roughly still.** All six, in order, no exceptions.

Then: **let go of everything.** All six must settle into the **50–250 mV** band.

| Symptom | Cause | Fix |
|---|---|---|
| **One channel pinned at 3100–3300 mV** | **That GPIO is floating — the wire is not connected.** Always this | Check its signal wire is in the right `C` hole and on the right pin. Trace it against the table in §4.2 |
| Several channels pinned high together | The `−` rail is not connected to `GND`, so no resistor has a return path | Check the black jumper from `GND` to the `−` rail. If your breadboard's rails are split mid-board, bridge the halves |
| All six near 0 mV | The `+` rail is not connected to `3V3` | Check the red jumper. Check you are using the rail with `+` printed on it |
| Pressing `met1` moves `met23` | Two signal wires swapped | Recheck both against §4.2. This is the fault that produces convincing, wrong data |
| Pressing one sensor moves two at once | Two channels sharing a column, or stray resistor legs touching | Check for a one-column gap between channels. Trim or bend resistor legs so they cannot touch |
| One channel never moves and reads mid-range | FSR tab lost its grip | Reseat the M-F sockets on that sensor |
| Everything behaves, but values drift upward over a minute | Normal FSR creep under constant load | Not a fault. The `tare` command handles the baseline later |

---
---

# Phase 5 — Transfer to the insole

**Time: 90–120 minutes for the first foot. The longest and fiddliest phase.**

The breadboard circuit stays exactly as it is. All that changes is *where the sensors
physically live*: instead of lying on the desk, they go onto an insole, under specific parts of
your foot.

Read the whole phase before starting. Once glue is down, changes are expensive.

## 5.1 Where the six sensors go

![Figure 4 — insole sensor placement](diagrams/fig04_insole_placement.png)

| Ch | Name | Where, in plain language | How to find it on yourself |
|---|---|---|---|
| 0 | `hallux` | The pad of the big toe | Press your big toe into the floor. The part that whitens is it |
| 1 | `met1` | Ball of the foot, big-toe side | The bony lump behind the big toe. Roll your weight onto it to feel it |
| 2 | `met23` | Ball of the foot, centre | Directly behind the 2nd and 3rd toes |
| 3 | `met5` | Ball of the foot, little-toe side | The bony lump on the outer edge, behind the little toe |
| 4 | `midfoot` | Outer edge of the arch, halfway along | The strip along the outside of your foot between the ball and the heel |
| 5 | `heel` | Centre of the heel | The middle of the heel pad, not the back edge |

> **"Metatarsal head" just means the knuckle at the base of a toe.** You have five. The
> interesting ones for gait are the 1st (big-toe side), the 2nd/3rd (centre, which take most of
> the load at push-off) and the 5th (outer edge, which takes the first load at foot flat).

### How to mark the positions on your own insole

Do not guess from the diagram. Feet differ enormously.

1. Take the **insole out of the shoe**.
2. Put it on the floor and **stand on it barefoot**, with your weight normally distributed.
3. Have someone mark around your foot with a pencil, or shift your weight and mark the spots
   yourself one at a time.
4. Mark **six dots** using the table above. A ballpoint pen on the fabric side is fine.
5. Step off and check against [Figure 4](diagrams/fig04_insole_placement.png). The *pattern*
   should match — a toe dot, three across the ball, one on the outer arch, one on the heel —
   even though the exact positions are yours.

> **Three rules that matter more than exact placement:**
>
> 1. **Nothing on the medial arch.** The inner arch does not touch the ground in most people.
>    A sensor there reads zero all day and wastes a channel.
> 2. **Sensors must not overlap or touch each other.** Leave at least 5 mm between pads.
> 3. **Put the same positions on both feet.** Left/right comparison is the headline output of
>    this system, and it is only valid if the sensors are in matching places. Mark one insole,
>    then **flip it over onto the other insole** and copy the dots through.

## 5.2 Fit the load-spreading discs

Do this **before** sticking anything to the insole. See §0.8 if you are not sure what you have.

1. Take one **rigid disc** (supplied washer, coin, or a disc cut from a plastic lid), 10–15 mm
   across.
2. Put a dot of **superglue or double-sided tape** on it.
3. Press it onto the **centre of the FSR's round sensing pad**, on the side that will face
   **up**, toward your foot.
4. Hold five seconds. Repeat for all six.

> **Why this is not optional.** Without a spreader, your body weight lands on whatever small
> high point happens to touch first. That point-loads the sensor, saturates it immediately, and
> every step reads the same maximum. With a spreader, the force spreads across the full active
> area and you get a usable range of numbers.
>
> **Rigid, not soft.** Foam, felt and sorbothane all spread load, but they also absorb the
> peaks you are trying to measure.

## 5.3 Stick the sensors down

1. Lay the **insole** flat, fabric side up.
2. For each sensor: put **a small piece of double-sided tape under the tab end only** —
   **not** under the round pad.
3. Press the sensor down so the **round pad sits on its pencil dot** and the tab end points
   **toward the heel**.
4. Repeat for all six. Route every tail toward the back of the insole.

> **Never tape over the top of the sensing pad.** Tape across the pad pre-loads it, so the
> sensor reads a constant offset before your foot is anywhere near it. Fix the **tail**, leave
> the **pad** free.

> **Tails always point to the heel.** All six wire tails gather at the back of the insole and
> leave as one bundle. A tail heading toward the toes has to turn around somewhere, and that
> fold is where the film cracks.

## 5.4 Wires, strain relief and routing

![Figure 5 — wearing it](diagrams/fig05_wearable_assembly.png)

**Strain relief** means: arrange things so that when a wire gets pulled, the pull is taken by
tape stuck to something solid — never by the fragile joint at the end of the wire. Every
failure of a wearable build is a strain-relief failure.

1. **Tape each FSR tail to the insole about 2 cm behind the sensor**, with a small strip across
   the tail. This is the strain relief: a tug on the bundle now pulls against that tape, not
   against the sensor pad.
2. Gather all six tails at the heel. **Tape them together into one flat bundle**, one strip
   every 4–5 cm.
3. Run the bundle **under the insole**, out at the **back**, then **up the inside of the shoe
   collar**. It passes between the insole and the shoe, where it is protected and flat.
4. Leave **3–4 cm of deliberate slack at the ankle** — a gentle S-shape, not a loop that can
   catch. The ankle moves more than anywhere else in the system, and a taut wire there will
   fail within an hour of walking.
5. Continue up the shin to where the board will sit.

> **"Service loop" is the name for that deliberate slack.** It is not untidiness. It is the
> part that lets you dorsiflex without ripping a sensor off its pad.

> **Keep the bundle flat against the leg.** A loop standing proud of your leg catches on
> trouser hems. Flat bundles survive; loops do not.

## 5.5 Mount the board and the power bank

> **The breadboard does not come with you.** It is a bench tool. For walking, the jumper wires
> plug directly onto the ESP32 pins, and the FSR + resistor pairs are held together with
> heat-shrink tubing or tape. If you prefer to keep the breadboard for early trials, a **mini**
> breadboard taped to the shin works — just accept that a jumper will eventually shake loose,
> and treat that as expected rather than as a fault.

1. Put the **ESP32** in a small pouch, a folded sock, or a taped-up card sleeve. Something
   should be between the board's pins and your skin.
2. Strap it **flat on the front of the shin, about a hand's width above the ankle bone**. A
   wide elastic band or self-grip bandage works well. The shin is right because it is flat,
   bony and barely moves.
3. **The USB socket must point DOWN**, toward your foot. Then the cable's weight pulls the
   board down against the strap instead of levering it off.
4. Strap the **USB power bank** higher up, on the **calf**. It is the heaviest item, so keep it
   high and tight against the leg. It must not swing.
5. Connect them with a **short USB-C cable**, with **one loose loop** of slack.
6. **Tape the sensor bundle to the leg** on its way up, one strip every 4–5 cm.

> **A taut USB cable is the single most common reason a board resets mid-walk.** The USB-C
> connector only needs a momentary tug to break contact, the board reboots, and you lose the
> trial. Always leave a loop.

## 5.6 Re-check every channel before you walk

You have just moved every wire. Assume something came loose — it usually has.

1. Keep the board plugged into your **laptop** by USB for this test.
2. Load the **Phase 4 sketch** again.
3. Open the **Serial Monitor** at **115200**.
4. **Press each sensor through the insole with your thumb**, one at a time, and confirm the
   right channel rises.
5. Put the **insole into the shoe**, put the shoe on, and **stand up**.
6. Watch the numbers. `heel`, `met1`, `met23` and `met5` should all be clearly loaded.
   `hallux` is often low when standing still — that is correct, the big toe mostly works at
   push-off.
7. **Rock forward onto your toes.** `hallux`, `met1` and `met23` should rise sharply and `heel`
   should drop toward its resting value.
8. **Rock back onto your heels.** The opposite.

---

### ✅ Checkpoint 5 — do not continue until this works

**The test:** with the insole in the shoe and the shoe on your foot, **rock forward onto your
toes and back onto your heels.** `heel` and the three `met` channels must move in opposite
directions as you rock. Then **walk ten steps** and confirm nothing slides, tugs, swings or
digs in, and that no channel has gone dead.

| Symptom | Cause | Fix |
|---|---|---|
| A channel that worked on the bench now reads 3100+ mV | A jumper shook loose during the move — **floating input** | Reseat both ends of that channel's signal wire. Check the M-F socket is still on the FSR tab |
| A channel reads high even with the foot lifted | Tape is pressing on the sensing pad, or the disc has slipped off-centre | Remove the tape over the pad. Re-centre the disc |
| `midfoot` reads nothing at all, ever | Sensor is on the medial arch, which never touches the ground | Move it to the **outer** edge of the foot |
| All channels saturate as soon as you stand | Load spreaders missing or too small | Fit discs 10–15 mm across (§5.2) |
| Numbers spike every time your heel strikes, then go dead | A wire is being pulled at heel strike | Add slack at the ankle. Add a strain-relief tape strip 2 cm behind the sensor |
| Board resets when you walk | USB cable pulled taut | Shorten the gap, add a loose loop |
| Insole buckles or you can feel the sensors | Tails crossing under the pad, or bundle routed under the ball of the foot | Re-route so the bundle runs down the **outer** edge and exits at the heel |
| Everything reads fine standing, chaotic walking | Bundle flapping and tugging | More tape, 4–5 cm spacing, flat against the leg |

---
---

# Phase 6 — The second foot

**Time: 45–60 minutes. You have done all of this once already.**

## 6.1 What does not change

Almost everything.

- **The same six GPIO pins.** `36`, `39`, `34`, `35`, `32`, `33` — the same six-in-a-row down
  the left column, 3rd to 8th from the top.
- **The same channel order:** `hallux, met1, met23, met5, midfoot, heel`.
- **The same wire colours.**
- **The same breadboard layout.**
- **The same program.** Both boards run the identical firmware binary. You never edit code per
  board.
- **The same sensor positions** — mirrored. Copy the dots through from the first insole by
  flipping it over.

## 6.2 The one thing that does change

Each board must know **which foot it is**. That is a single stored setting called `foot`, which
is either `"left"` or `"right"`. It lives in the ESP32's **NVS** — non-volatile storage, a
small area of flash that survives both reboots and re-flashing — so you set it once per board
and forget it.

You set it by typing a command into the Serial Monitor. The firmware is listening for it.

1. Plug **board #1** into your laptop.
2. Upload the real firmware: open **`insole/v1-six-fsr/firmware/insole_firmware/insole_firmware.ino`**
   in the Arduino IDE and click **Upload**.
3. Open the **Serial Monitor** at **115200 baud**.
4. **Set the line ending dropdown to "Newline"** (or "Both NL & CR").

   > **This one catches everybody.** That dropdown sits next to the baud rate. If it is set to
   > "No Line Ending", the board never sees the end of your command and nothing happens, with
   > no error. If a command seems ignored, check this first.

5. Type each of these and press return:
   ```
   stream off
   set foot left
   status
   ```
6. `status` prints the configuration. **Confirm it says `foot=left`.**
7. **Write "LEFT" on the board** with a marker or a strip of tape. Do it now.
8. Repeat for **board #2**, using `set foot right`, and label it **"RIGHT"**.

> **`stream off` stops the firehose of CSV data** so you can actually read what you are typing.
> `stream on` starts it again.
>
> If you ever lose track of which board is which, plug it in and type `status`. The board
> always knows. Each board also reports a unique MAC address, so the bridge can tell them apart
> even if you mislabel them.

## 6.3 Build the second insole

Repeat Phase 5 exactly, mirrored. Nothing new.

> **Each leg carries its own board and its own power bank.** The two boards never connect to
> each other, and never to one shared battery. They only ever talk to the laptop. That is what
> keeps both feet on one clock.

---

### ✅ Checkpoint 6 — do not continue until this works

**The test:** plug in each board in turn, type `status`, and confirm one reports `foot=left`
and the other reports `foot=right`. Both boards are physically labelled to match. Both insoles
pass the Checkpoint 5 rock-forward/rock-back test.

| Symptom | Cause | Fix |
|---|---|---|
| Typing `status` does nothing | Line ending is "No Line Ending" | Set the dropdown next to the baud rate to **Newline** |
| Typing `status` still does nothing | Serial Monitor baud is wrong | Set it to **115200** |
| Output is an unreadable flood | The CSV stream is running | Type `stream off`, then your command |
| Both boards report `foot=left` | You flashed the second board but never sent `set foot right` | Send it. Re-check with `status` |
| The setting vanishes after the next upload | **Tools → Erase All Flash Before Sketch Upload** is **Enabled** | Set it to **Disabled** and redo `set foot …` |
| Second board will not take an upload | Needs the BOOT button | Hold **`BOOT`** while it says "Connecting" |
| Second insole's channels all read low | Mirrored sensors, but the 3V3 feed was forgotten | Check the red `3V3` → `+` rail jumper on the second board |

---
---

# Phase 7 — Going wireless and first real data

**Time: 30–45 minutes.**

Until now the board has been talking to the Arduino Serial Monitor over a cable. Now it joins
your WiFi and sends data to a small Python server — the **bridge** — running on your laptop.
The bridge puts both feet on one clock, writes recordings, and serves the dashboard in your
browser.

## 7.1 Start the bridge first

The board will look for a server. Give it one to find.

1. Open **Terminal**.
2. Go to the dashboard directory:
   ```bash
   cd insole/v1-six-fsr/dashboard
   ```
3. Install its dependencies once:
   ```bash
   python3 -m pip install -r requirements.txt
   ```
4. Start it:
   ```bash
   python3 -m server
   ```
5. It prints something like:
   ```
   dashboard     : http://127.0.0.1:8765/
   ESP32 should connect to: ws://192.168.1.100:8765/ws
   ```

**Write down one thing from that output:** the **IP address** (`192.168.1.100` in the example
— yours will differ). The port is **8765** on both the board and the bridge, so you do not need
to change it.

> **What an IP address is here:** your laptop's number on your home network. The ESP32 needs it
> to know where to send data. It is not your public internet address, and it often changes when
> you reconnect to WiFi — so check this output each session rather than trusting a value you
> memorised last week.

## 7.2 Tell the board where to go

1. Plug **board #1** into the laptop by USB.
2. Open the **Serial Monitor** at **115200**, line ending **Newline**.
3. Type these, one per line, substituting your own values:
   ```
   stream off
   set ssid YourNetworkName
   set pass YourWiFiPassword
   set host 192.168.1.100
   status
   ```
4. Check `status`. It should show your SSID, your host, `port=8765` and `foot=left`.

> **You do not need to set the port.** The firmware and the bridge both default to **8765**, so
> they find each other with no extra configuration. Only if that port is already taken on your
> laptop would you start the bridge with `python3 -m server --port 9000` and then run
> `set port 9000` on **both** boards to match.

> **The password is stored on the board, not in any file**, and `status` never prints it back —
> only whether one is set. Both `set ssid` and `set pass` take everything to the end of the
> line, so values containing spaces are fine.

> **Your WiFi must be 2.4 GHz.** The ESP32 has no 5 GHz radio. Most home routers broadcast
> both under one name and this just works. If yours has separate names like
> `MyNetwork` and `MyNetwork-5G`, use the one **without** `-5G`. If your router is 5 GHz only,
> the board cannot join it — use a phone hotspot set to 2.4 GHz, and point your laptop at the
> same hotspot.

5. Type `stream on` if you want to keep watching CSV over the cable as well. Serial and WiFi
   run at the same time.

## 7.3 Confirm data is arriving

Three independent ways to check. Use whichever is nearest.

**1. The LED on the board.** It reports status in colour, with no cable and no monitor —
useful once the board is strapped to an ankle and running from a power bank. Watch the small
white-ish square part near the USB-C end (§0.2).

| Colour | Pattern | Meaning |
|---|---|---|
| **Blue** | Continuous fast blink (5 Hz) | Trying to join your WiFi |
| **Orange** | Slow blink (1 Hz) | On WiFi, but **cannot find the bridge**. Check the bridge is running and `set host`/`set port` are right |
| **Green** | **Brief flash every 2 s** | **Connected, data flowing. This is the one you want** |
| **Magenta** | 2 fast blinks, pause | No WiFi name stored — you have not done §7.2 yet |
| **Cyan** | 3 fast blinks, pause | Serial-only mode (`set transport serial`). The radio is off on purpose |
| **Red** | Frantic blink (10 Hz) | Samples were lost — usually a brief WiFi stall. Clears itself after 3 s |
| **White** | Solid on | Still booting. Lasts under a second |

> **The colour and the pattern always agree**, so a glance is enough. Green is good, orange
> means "nearly there", blue means "still trying".

**2. The bridge's terminal window.** It logs each board as it connects, with its foot and MAC
address.

**3. The dashboard.** Open **<http://127.0.0.1:8765/>** in your browser. You should see a foot
heatmap that lights up where you press.

## 7.4 Your first real recording

1. Start the bridge. Power **both** boards from their **power banks**, not the laptop.
2. Confirm **both** feet are visible in the dashboard. Both boards should also be flashing
   **green** every 2 s — but the dashboard is the authority.
3. Press **Start capture** in the dashboard.
4. **Walk ten steps.** Walk normally — the point is normal gait, not careful gait.
5. Press **Stop capture**.
6. The bridge writes `recordings/<session_id>/` containing `left.csv`, `right.csv` and
   `session.json`.

> **What good data looks like.** In each step you should see `heel` rise first, then
> `met5`/`met23`/`met1` as the foot flattens, then `hallux` last at push-off, then all of them
> drop to baseline during swing. That heel → ball → toe progression *is* the gait cycle. If you
> can see it, the system works.

> **Honesty about the numbers.** Until you run calibration, the dashboard shows a normalised
> 0–100% per channel, not newtons. **Timing and left/right comparison are trustworthy long
> before absolute force is.** Treat an uncalibrated percentage as "more or less than the other
> foot", never as a kilogram figure.

---

### ✅ Checkpoint 7 — do not continue until this works

**The test:** both feet appear in the dashboard at <http://127.0.0.1:8765/>, and a ten-step
capture produces a `recordings/` folder containing `left.csv` and `right.csv`, both
non-empty. You should **also** see both boards flashing **green** every 2 seconds — a handy
second opinion, but the files on disk are the pass mark.

| Symptom | Cause | Fix |
|---|---|---|
| Blue fast blink forever, never connects | Wrong SSID/password, or a 5 GHz-only network | Re-enter with `set ssid` / `set pass`. Use the 2.4 GHz network |
| Orange slow blink — WiFi fine, no bridge | Bridge not running, wrong IP, or **port mismatch** | Start the bridge. Re-read its printed IP. Make the board's `set port` match (§7.2) |
| Orange slow blink, everything looks right | Laptop and board are on **different networks** (e.g. laptop on 5 GHz guest, board on 2.4 GHz main) | Put both on the same network. A guest network usually blocks device-to-device traffic entirely |
| Still orange slow blink | macOS firewall blocking Python | System Settings → Network → Firewall → allow incoming connections for Python |
| One foot appears, the other does not | Second board not configured, or not powered | `status` on the missing board. Check its power bank is not asleep |
| Both feet appear as the same foot | Both boards set to the same `foot` value | `set foot right` on the second board |
| Data arrives, then stops after a minute | Power bank auto-shut-off — it decides the small current means nothing is attached | Use a power bank with a low-current/"small device" mode, or one without auto-off |
| Dashboard page will not load | Bridge not running, or wrong port in the URL | Use the exact URL the bridge printed |
| Data flows but one channel is flat at max | **Floating input** — a wire came loose | Reseat that channel's signal wire |

---
---

# Where to go next

You have a working system. The remaining work is measurement, not construction.

1. **Tare both boards.** With the shoes off and nothing on the sensors, type `tare` in the
   Serial Monitor (or send it from the dashboard). This records each channel's unloaded
   baseline and subtracts it from everything after.
2. **Calibrate.** Stand on a bathroom scale and press each sensor at several known weights to
   build a known-kg → millivolt curve. The dashboard fits a power-law per channel. Until this
   is done, channels are honestly marked uncalibrated.
3. **Record real trials** and align them with your existing video pipeline — the CSVs carry a
   host-clock column precisely so they can be synced against the video sessions (`walking/`) recordings.

**Reference material**

- [`01_QUICK_REFERENCE.md`](01_QUICK_REFERENCE.md) — the one-page cheat sheet.
- [`02_TROUBLESHOOTING.md`](02_TROUBLESHOOTING.md) — every known symptom, by phase.
- [`../firmware/README.md`](../firmware/README.md) — full serial command list, LED codes,
  compile errors.
- [`../PROTOCOL.md`](../PROTOCOL.md) — the contract. It wins over everything, including this
  manual.
