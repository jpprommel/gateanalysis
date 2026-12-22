# Build and use guide for the ready-made insoles (v2)


Written for someone who has never built electronics. Every term is explained the first time it appears, and again in the word list in section 2.

> **THIS REPLACES THE OLD PLAN**
>
> You bought a pair of insoles with 16 pressure pads already built in. That removes the hardest parts of the first design: no loose sensors to place, no crimping, no heel splice, no six resistors per foot.
>
> Phase 5 and Phase 5B of the old manual are retired. What carries over: your two ESP32 boards (pins now soldered on), your breadboards, the Arduino program on your laptop, and everything you learned about rows, rails and jumper wires.

| **Section**                    | **What it gives you**                                  |
|--------------------------------|--------------------------------------------------------|
| **1 What you are building**    | The whole system in two pictures                       |
| **2 Words you will meet**      | Plain-English meaning of every term in this guide      |
| **3 Shopping list**            | What you already own, what to buy, and what to wait on |
| **4 Option A: plug-in build**  | The easy build on your breadboard. Start here          |
| **5 Using the dashboard**      | See, record and analyse a walk                         |
| **6 Option B: soldered build** | The durable version, for later                         |
| **7 When something is wrong**  | Symptom, cause, fix                                    |
| **8 What I could not check**   | Three things that depend on seeing your actual insoles |

# 1 What you are building

Each foot is a chain of five parts. Pressure on the insole becomes a number on your laptop screen 50 times a second.

![figure](img/image9.png)

*Figure 1. One foot. The other foot is a copy with its own ESP32 and its own USB cable.*

## Why there is a new part called a multiplexer

Your ESP32 has six pins that can measure a sensor. Each insole has 16 sensors. A multiplexer solves that: it is a switch with 16 positions. The ESP32 turns the switch to pad 0, measures, turns it to pad 1, measures, and so on. It does the full round of 16 in about a hundredth of a second, so on screen it looks like all 16 are being read at once.

![figure](img/image8.png)

*Figure 2. The circuit for one foot. You already built the bottom half of this in Phase 3: a sensor, a resistor, and a pin measuring the point between them.*

# 2 Words you will meet

Skim this now. Come back when a word stops you.

| **Word**                          | **What it means here**                                                                                                                                                 |
|-----------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **ESP32**                         | The small black computer board with the USB socket. It measures voltages and sends numbers to your laptop.                                                             |
| **Pin**                           | One metal leg on a board. Each has a name printed next to it (34, GND, 3V3 …).                                                                                         |
| **Header / header pins**          | A row of pins in a plastic strip. Soldered to a board so the board can plug into a breadboard or take a jumper wire.                                                   |
| **Breadboard**                    | The white plastic block full of holes. Pushing a wire into a hole connects it to the other holes in the same short row. Nothing is permanent.                          |
| **Row**                           | Five holes in a line across one half of the breadboard. All five are joined together inside. Two things in the same row are connected.                                 |
| **Rail (+ and −)**                | The long lines of holes down the edge of the breadboard, marked with a red and a blue stripe. Every hole in a rail is joined. We use + for 3.3 volts and − for ground. |
| **Jumper wire**                   | A short wire with a pin or a socket on each end. Male = a pin that goes into a hole. Female = a socket that slides onto a pin.                                         |
| **3V3**                           | The ESP32 pin that supplies 3.3 volts. The power source for the sensors.                                                                                               |
| **GND (ground)**                  | The return path for electricity. Every part’s GND must be joined together.                                                                                             |
| **Resistor**                      | A small part with coloured bands that limits how much electricity flows. Measured in ohms (Ω); kΩ means thousands of ohms.                                             |
| **Multiplexer (mux)**             | The 16-position switch. The board is often labelled CD74HC4067 or 74HC4067.                                                                                            |
| **C0 … C15**                      | The multiplexer’s 16 input pins. One sensor wire goes to each.                                                                                                         |
| **SIG**                           | The multiplexer’s single output pin. Whichever sensor is selected appears here.                                                                                        |
| **S0, S1, S2, S3**                | Four control pins. The ESP32 uses them to say which of the 16 positions to switch to.                                                                                  |
| **EN**                            | “Enable”. The multiplexer’s on/off pin. Connected to GND = on.                                                                                                         |
| **VCC**                           | A board’s power-in pin. Goes to 3V3.                                                                                                                                   |
| **Ribbon / tail (FPC)**           | The thin flat plastic strip sticking out of the insole, with metal stripes at the end. FPC stands for flexible printed circuit.                                        |
| **Ribbon adapter (FPC breakout)** | A small board with a slot for the ribbon on one side and ordinary pins on the other.                                                                                   |
| **Pitch**                         | The distance from one stripe or pin to the next. The ribbon is 1.0 mm. Breadboards are 2.54 mm.                                                                        |
| **Common wire**                   | The one stripe on the ribbon that is shared by all the pads. Listings call it the “public line”. It goes to 3V3.                                                       |
| **Spare pin**                     | A stripe that is connected to nothing. The listing calls it a “vacant line”. Leave it alone.                                                                           |
| **Channel**                       | One sensor’s reading. 16 channels per foot, named C0 to C15 after the multiplexer pin they arrive on.                                                                  |
| **Firmware / sketch**             | The program that runs on the ESP32. Arduino calls a program a sketch.                                                                                                  |
| **Upload / flash**                | Copying the program from your laptop onto the ESP32 through the USB cable.                                                                                             |
| **Serial / serial port**          | The stream of text the ESP32 sends up the USB cable. Only one program on the laptop can listen at a time.                                                              |
| **Millivolt (mV)**                | A thousandth of a volt. Readings run from about 0 (no pressure) to about 3100 (very hard press).                                                                       |
| **Zero (tare)**                   | Telling the dashboard “this is what no pressure looks like” so it subtracts that from every reading.                                                                   |
| **Stance / swing**                | Stance = the time a foot is on the ground during a step. Swing = the time it is in the air.                                                                            |
| **Centre of pressure**            | The single point where all the pressure on a foot balances. It travels from heel to toes as you roll through a step.                                                   |

# 3 Shopping list

## What you already have

| **Item**                                                       | **Used for**                                                              |
|----------------------------------------------------------------|---------------------------------------------------------------------------|
| **2 × ESP32 boards, pins soldered on**                         | One per foot                                                              |
| **2 × half-size breadboards with clip-on rails**               | One per foot                                                              |
| **Jumper wires with black ends (from your Phase 3 set-up)**    | Some of the connections. You need more: see below                         |
| **10 kΩ resistors**                                            | Stand-in until the 47 kΩ ones arrive                                      |
| **Soldering iron, solder, helping hands, flush cutters**       | Only for fitting header pins to the new small boards, if they arrive bare |
| **Multimeter, Kapton tape**                                    | Checking and tidying                                                      |
| **Perf board, female header strips, 26 AWG wire, heat shrink** | Option B only                                                             |
| **Dupont connector kit and crimper**                           | Not needed any more. Keep them                                            |
| **12 × FSR402 sensors**                                        | Not needed any more. Keep them as spares for other projects               |

## What to buy

Prices are rough guides from Amazon listings and change often.

| **\#** | **Item**                                                        | **How many**                   | **About** | **What to look for**                                                                                                                                                     |
|--------|-----------------------------------------------------------------|--------------------------------|-----------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **1**  | CD74HC4067 16-channel multiplexer breakout board                | 2 (buy a pack of 2 to 5)       | \$7–10    | Search “CD74HC4067 breakout”. Small blue or purple board with pins labelled C0–C15, SIG, S0–S3, EN, VCC, GND. Spares are useful.                                         |
| **2**  | FFC/FPC adapter board, 10 pin, 1.0 mm pitch, to 2.54 mm         | 4 (one 4-pack)                 | \$7–9     | Must say 10 pin AND 1.0 mm. Example: MTCELL 4 Pcs FFC FPC PCB Converter Board 10 Pin 1.0mm Pitch to DIP 2.54mm (Amazon B0CLVRLJRH). Read the note below before ordering. |
| **3**  | 47 kΩ resistors (or a resistor assortment kit)                  | 2 needed; a kit gives hundreds | \$6–10    | A kit with many values is the better buy: it lets you tune sensitivity later. ¼ watt, through-hole.                                                                      |
| **4**  | Jumper wire set: male-to-male, male-to-female, female-to-female | 1 set of 120                   | \$6–8     | 20 cm long. You need about 42 male-to-male and 14 male-to-female for both feet.                                                                                          |
| **5**  | USB data cables, 3 m (10 ft), to fit your ESP32’s socket        | 2                              | \$10–14   | Must be data cables, not charge-only. Your ESP32 has a USB-C socket; pick the other end to match your laptop.                                                            |
| **6**  | Velcro straps or two phone armbands, small zip bags             | 2 sets                         | \$8       | To carry each breadboard on your shin for a walk.                                                                                                                        |
| **7**  | 2.54 mm male header pin strips (40-pin, break-apart)            | 1 pack                         | \$5       | Only if the multiplexer or adapter boards arrive without pins. Many multiplexer packs include them.                                                                      |

> **ORDER ITEM 2 LAST, OR SEND ME A PHOTO FIRST**
>
> The listing says the ribbon has 20 leads “using 1 mm spacing, 10Pin”. I read that as two plugs of 10 stripes each, which is what item 2 fits. I could not see the listing’s pictures, so I cannot be certain.
>
> When the insoles arrive, count the metal stripes on the end of the ribbon. Two groups of 10: order item 2 as written. One unbroken group of 20: order a 20 pin, 1.0 mm adapter (2 of them) instead. Everything else on the list is safe to order today.

> **WILL I HAVE TO SOLDER?**
>
> No wire in Option A is soldered or crimped. The one soldering job that might remain is fitting rows of header pins to the multiplexer boards and adapter boards, because most are sold with the pins loose in the bag. That is the same job you already did on the ESP32, on a smaller scale: about 44 joints per foot.
>
> To avoid even that, look for listings that say “pre-soldered headers” or show the pins already attached in the photos.

# 4 Option A: the plug-in build

Build one foot completely, test it, then build the second as a copy. Allow about two hours for the first foot and under an hour for the second.

> **BEFORE THE PARTS ARRIVE**
>
> Open Insole_Dashboard.html in Chrome and press “Try the demo”. It plays a pretend walk so you can see every screen before you own the hardware.
>
> Upload the program to both ESP32s now (Stage 4 below). It needs nothing connected.

## Stage 1 Get the small boards ready

**1.** Unpack one multiplexer board and two ribbon adapter boards.

**2.** Look at the multiplexer. If rows of metal pins already stick out of it, skip to step 5.

**3.** If the pins are loose in the bag: this is the job you did on the ESP32. Push the long ends of the pin strips into your breadboard, 16 pins in one strip and 8 in another, spaced so the board’s holes drop over the short ends. Lay the board on top, labels facing up.

**4.** Solder every pin: iron touches pin and pad together, count two, feed solder, count one, lift. 24 joints. Do the same for each adapter board (10 joints each).

**5.** Hold each board up to the light and check no two neighbouring joints are bridged by solder.

## Stage 2 Multiplexer, power and resistor

![figure](img/image1.png)

*Figure 3. What each multiplexer pin is for. Your board’s pins may be in a different order. The printed names are what matter.*

**6.** Unplug everything from one breadboard so it is empty. Keep the ESP32 unplugged from USB for all wiring.

**7.** Hold the breadboard so the row numbers read 1 at the top. Clip the + and − rails on the right-hand side if they are loose.

**8.** Push the multiplexer into the breadboard so it straddles the centre groove: the 16 C pins on the left half, the 8 control pins on the right half, first pin in row 1. Press evenly until it sits flat.

**9.** VCC wire. Find the row with the pin labelled VCC. Push one end of a short jumper into a free hole in that row, on the right half. Push the other end into any hole of the + rail.

**10.** GND wire. Same again from the GND pin’s row to any hole of the − rail.

**11.** EN wire. Same again from the EN pin’s row to the − rail. Do not skip this one: without it the multiplexer stays switched off.

**12.** Resistor. Take a 47 kΩ resistor (bands: yellow, violet, orange, then gold). If they have not arrived, use a 10 kΩ (brown, black, orange, gold) for now. Bend the legs down. One leg goes into a free hole in the SIG pin’s row. The other leg goes into the − rail.

![figure](img/image3.png)

*Figure 4. Stages 2 and 3 on the breadboard. Wire colours are suggestions; any colour works.*

## Stage 3 Seven wires to the ESP32

Use male-to-female jumpers. The female (socket) end slides onto an ESP32 pin. The male (pin) end goes into the breadboard. All seven pins are in the same row of the ESP32: the one that starts 3V3, EN, 36, 39, 34.

| **Wire** | **Socket end onto ESP32 pin**   | **Pin end into breadboard** | **Suggested colour** |
|----------|---------------------------------|-----------------------------|----------------------|
| **1**    | 3V3                             | \+ rail, any hole           | Red                  |
| **2**    | GND (the one between 12 and 13) | − rail, any hole            | Black                |
| **3**    | 34                              | Free hole in the SIG row    | Yellow               |
| **4**    | 25                              | Free hole in the S0 row     | Green                |
| **5**    | 26                              | Free hole in the S1 row     | Blue                 |
| **6**    | 27                              | Free hole in the S2 row     | Purple               |
| **7**    | 14                              | Free hole in the S3 row     | Orange               |

**13.** Lay the ESP32 on the table next to the breadboard with its pins pointing up, so you can read the labels.

**14.** Fit the seven wires in the order of the table. After each one, say the pair out loud (“34 to SIG”) and tick it off.

**15.** Check the SIG row now holds three things: the multiplexer’s SIG pin, one resistor leg, and the yellow wire from 34.

**16.** Check nothing else shares a row with anything it should not. Each of S0, S1, S2, S3 has exactly one wire.

## Stage 4 Load the program onto the ESP32

**17.** On your laptop, put the folder InsoleReader (it contains InsoleReader.ino) somewhere easy, such as Documents. The file must stay inside a folder with the same name.

**18.** Open the Arduino program. File → Open → choose InsoleReader.ino.

**19.** Plug the ESP32 into the laptop with a USB cable.

**20.** Tools → Board → ESP32 Arduino → ESP32 Dev Module. Tools → Port → pick the one that appeared when you plugged in.

**21.** Click the right-pointing arrow (Upload). Wait for “Done uploading”. If it sits on “Connecting……”, hold the button marked BOOT on the ESP32 until the percentage numbers start, then let go.

**22.** Tools → Serial Monitor. Set the box at the bottom right to 115200. You should see lines starting with I, followed by 17 numbers, scrolling fast. That is the ESP32 reporting 16 sensors.

**23.** Close the Serial Monitor. This matters: while it is open, the dashboard cannot connect.

**24.** Repeat steps 19 to 23 for the second ESP32 so both are ready.

## Stage 5 Test it before the insole is involved

This proves the multiplexer, the seven wires and the resistor are right, so that later problems can only be on the insole side.

**25.** Double-click Insole_Dashboard.html. If it does not open in Chrome or Edge, right-click it → Open with → Google Chrome.

**26.** Click Connect LEFT. In the small window pick the device whose name mentions CP210x, CH340, USB Serial or UART. Click Connect.

**27.** The LEFT panel should say about 50 frames/s and show 16 short bars, all near the bottom.

**28.** Take one spare male-to-male jumper. Push one end into the + rail. This is your test probe.

**29.** Touch the probe’s free end into a free hole in the C1 row. Bar C1, and only C1, should jump to full. Take it out; the bar should drop.

**30.** Repeat on C2, C4 and C8. Each should light only its own bar.

| **If this one fails**                      | **Check this wire**                                                                   |
|--------------------------------------------|---------------------------------------------------------------------------------------|
| **C1 does not light its own bar**          | ESP32 25 → S0                                                                         |
| **C2 does not light its own bar**          | ESP32 26 → S1                                                                         |
| **C4 does not light its own bar**          | ESP32 27 → S2                                                                         |
| **C8 does not light its own bar**          | ESP32 14 → S3                                                                         |
| **No bar ever moves**                      | EN → − rail, VCC → + rail, 34 → SIG row                                               |
| **Every bar sits at full or dances about** | The resistor: one leg in the SIG row, the other in the − rail. And ESP32 GND → − rail |

## Stage 6 Plug in the insole’s ribbon

![figure](img/image2.png)

*Figure 5. The latch only moves a millimetre. Never force the ribbon.*

**31.** Unplug the USB cable.

**32.** Push the two adapter boards into the empty rows below the multiplexer, each straddling the centre groove, with one empty row between them. If they will not fit side by side with the ribbon attached, leave them off the breadboard and use male-to-female jumpers from their pins instead.

**33.** Open the latch on the first adapter, slide in the first plug of the ribbon, close the latch (Figure 5). Do the same with the second plug and the second adapter.

**34.** Decide which adapter is “plug A” and which is “plug B”. Write A and B on them with a marker or a bit of tape.

## Stage 7 Find the common wire

Sixteen of the ribbon’s stripes are sensors, two are the shared common wire, and two are spares. The listing does not say which is which, so you find out with a five-minute test. If the insole or its packaging has a diagram that marks the common (sometimes “COM” or “public”), use that and skip to Stage 8.

![figure](img/image6.png)

*Figure 6. The three things you can see, and what each means.*

**35.** Start with plug A. Using 10 jumpers, connect adapter pin 1 to the C0 row, pin 2 to the C1 row, and so on up to pin 10 to the C9 row. Use the numbers printed on the adapter.

**36.** Plug in USB, open the dashboard, Connect LEFT. Lay the insole flat on the table.

**37.** Push the probe wire (one end in the + rail) into a free hole in the C0 row. You are now testing pin 1.

**38.** Click Reset counter in the Common-wire finder box. Press five or six different pads on the insole, one at a time, firmly, with your thumb.

**39.** Read the counter. 3 or more: pin 1 is the COMMON. 2 or fewer: it is not. Write the result in the worksheet below.

**40.** Move the probe to the C1 row to test pin 2. Reset counter, press pads, write the result. Carry on through pin 10. You can stop as soon as you find the common, but finishing tells you which pin is the spare.

**41.** A pin that is not the common is a SENSOR if one other bar moved when you pressed one particular pad, and a SPARE if nothing moved at all.

**42.** Unplug USB. Pull out the 10 jumpers and the probe. Repeat steps 35 to 41 for plug B.

**Worksheet. Write COMMON, SENSOR or SPARE in each box.**

| **Adapter pin**        | **1** | **2** | **3** | **4** | **5** | **6** | **7** | **8** | **9** | **10** |
|------------------------|-------|-------|-------|-------|-------|-------|-------|-------|-------|--------|
| **Left foot, plug A**  |       |       |       |       |       |       |       |       |       |        |
| **Left foot, plug B**  |       |       |       |       |       |       |       |       |       |        |
| **Right foot, plug A** |       |       |       |       |       |       |       |       |       |        |
| **Right foot, plug B** |       |       |       |       |       |       |       |       |       |        |

The right insole is very likely the mirror image of the left. Test it anyway; it takes five minutes.

## Stage 8 Wire the 16 sensors

![figure](img/image4.png)

*Figure 7. The finished sensor wiring, drawn with an example pin order.*

**43.** USB unplugged. For each pin your worksheet calls COMMON: one jumper from that pin’s row to the + rail.

**44.** For each pin your worksheet calls SENSOR: one jumper from that pin’s row to a C row on the multiplexer. Start at C0 and work down to C15, plug A’s sensors first, then plug B’s. You should use all 16 C rows exactly once.

**45.** Pins marked SPARE get no wire.

**46.** Count: 16 wires arriving at the left side of the multiplexer, one per row. One or two red wires to the + rail.

**47.** Plug in USB, Connect LEFT, click Zero both feet. Press each pad in turn. Each should raise exactly one bar, and every bar should be raised by some pad.

## Stage 9 Teach the dashboard where each pad is

**48.** Go to tab 2, Map sensors. Click Map LEFT foot.

**49.** Press and hold one pad. The green box names the channel that woke up.

**50.** Still holding, click the matching spot on the foot picture. A numbered dot appears and the channel turns green.

**51.** Do all 16. If you misplace one, press the pad again and click the right spot.

**52.** Click Save mapping to a file and keep that file. The browser also remembers it, but the file is your backup.

## Stage 10 Build the second foot

**53.** Repeat Stages 1 to 9 on the second breadboard with the second ESP32 and the right insole. Use Connect RIGHT and Map RIGHT foot.

**54.** Label each breadboard and each USB cable L or R with tape.

## Stage 11 Wear it

![figure](img/image7.png)

*Figure 8. One way to carry it. If your insole’s ribbon is short, the adapters sit at the ankle and longer jumpers run up to the pouch.*

**55.** Put each insole in its shoe on top of the shoe’s own insole, flat, toes forward. Feed the ribbon out behind the heel or at the side, wherever it lies without a sharp fold.

**56.** Put the breadboard and ESP32 in a zip bag or armband and strap it to the outside of your shin. Leave slack in the ribbon so that bending your ankle cannot pull it.

**57.** Run each USB cable up your leg, through a belt loop, and to the laptop on a table beside your walking path.

**58.** Sit down with both feet off the floor and click Zero both feet. Shoes press on the pads even with no weight on them; this removes that.

**59.** Stand up. Both feet should light up on tab 3. Shift your weight side to side and watch the balance number follow.

# 5 Using the dashboard

Insole_Dashboard.html is a single file. Nothing is installed and nothing is sent anywhere; it runs inside Chrome on your laptop.

## Recording a walk

**60.** Tab 1: connect both feet. Sitting with feet off the floor, click Zero both feet.

**61.** Tab 3, Live & record. Type a name for the trial, such as walk-shoes-1.

**62.** Stand still. Click Start recording. Stay still for five seconds.

**63.** Walk at your normal pace for at least ten steps in a straight line, as far as the cables allow. Turn, walk back. Stop and stand still for three seconds.

**64.** Click Stop recording, then Save recording. A .csv file lands in your Downloads folder. It opens in Excel or Google Sheets: one row per fiftieth of a second, one column per sensor.

**65.** Click Analyze this recording. Record at least three walks per condition so one odd step does not mislead you.

## What the analysis numbers mean

| **On screen**                     | **Meaning**                                                     | **How to read it**                                              |
|-----------------------------------|-----------------------------------------------------------------|-----------------------------------------------------------------|
| **Steps found**                   | How many separate foot-on-ground periods were detected          | Should match what you walked. Far fewer: zero the insoles again |
| **Steps per minute**              | Cadence                                                         | Relaxed adult walking is usually around 100 to 120              |
| **Left/right timing difference**  | How unequal the two feet’s ground time is, as a percentage      | A few percent is ordinary. A steady larger gap is worth noting  |
| **Load split, left / right**      | Share of all pressure through each insole                       | Rough. The two insoles are not perfectly matched sensors        |
| **Time on both feet**             | Share of walking time when both feet were down                  | Rises when you walk slowly or cautiously                        |
| **Stance, swing, stride**         | Seconds on the ground, in the air, and for one full cycle       | Compare left with right, and one walk with another              |
| **Landed heel-first**             | Share of steps where the heel pads loaded before any others     | Normal walking is nearly always heel-first                      |
| **Forefoot load on big-toe side** | How the ball of the foot shares load, inner against outer       | Around half is balanced                                         |
| **Where the load went**           | Share of all pressure on heel, midfoot, forefoot, toes          | Compare the two feet’s bars                                     |
| **Peak pressure map**             | The highest reading each pad saw                                | Hot spots                                                       |
| **Roll-through line**             | Average path of the centre of pressure from landing to push-off | Usually heel, curving slightly outward, ending near the big toe |
| **Average step curve**            | Total load from landing to lift-off, averaged over all steps    | Two curves on top of each other = symmetrical                   |

> **WHAT THESE NUMBERS ARE NOT**
>
> Readings are in millivolts, not kilograms or newtons. Thin-film pads are good at “more or less than before” and “left against right”; they are poor at absolute force, and they drift as they warm up.
>
> Timing results (steps, stance, swing, symmetry) are the most trustworthy. Use the pressure pictures alongside your video analysis, not instead of a clinician.

# 6 Option B: the soldered build

Build this only after Option A works on both feet and you have recorded a few walks. It is the same circuit made permanent, so that wires cannot pull out when you walk further or faster.

> **THE EASIER WAY TO DO OPTION B**
>
> Buy a “solderable breadboard” (also sold as a perma-proto board, half-size). It is a perf board with the same rows and rails as your breadboard. You move each part and wire from the plastic breadboard to the same hole on the solderable one and solder it there. There is no new layout to learn and no link wires to plan. About $8 for a pack.
>
> The plain perf board you already own also works. It needs a wire soldered for every connection, as Figure 9 shows.

![figure](img/image5.png)

*Figure 9. Option B on a plain perf board. The connections are identical to Option A.*

**66.** Photograph your working Option A breadboard from above. That photo is your wiring reference.

**67.** Cut female header strips to make sockets: two of 19 for the ESP32, one of 16 and one of 8 for the multiplexer, and strips to fit your adapters’ pins.

**68.** Push each socket strip onto the pins of its part. Stand all the parts on the perf board in the Figure 9 arrangement and check everything fits with at least one empty hole between parts.

**69.** With the parts still plugged in to hold the sockets straight, turn the board over and solder one end pin of each socket. Check each sits flat, then solder the rest.

**70.** Lift all the parts out of their sockets. Solder with the parts removed so heat cannot reach them.

**71.** On the underside, solder the seven ESP32-to-multiplexer links from the table in Stage 3, using your 26 AWG wire. After each one, check it with the multimeter on the beep setting, from the top of one socket to the top of the other.

**72.** Solder the EN-to-GND link and the VCC and GND links. Solder the 47 kΩ resistor from SIG to GND.

**73.** Solder the 16 sensor links from the multiplexer’s C sockets to the adapter sockets, and the common link or links to 3V3, following your Stage 7 worksheet.

**74.** Check with the multimeter that 3V3 and GND do not beep to each other. If they do, there is a solder bridge: find it before plugging anything in.

**75.** Plug the parts back in. Repeat the Stage 5 probe test and the Stage 8 pad test. Your saved mapping file still applies if each sensor went to the same C pin as before; if not, map again.

# 7 When something is wrong

| **What you see**                                         | **Most likely cause**                                                                  | **Fix**                                                                      |
|----------------------------------------------------------|----------------------------------------------------------------------------------------|------------------------------------------------------------------------------|
| **Dashboard shows no Connect window, or a red notice**   | Not in Chrome or Edge                                                                  | Right-click the file → Open with → Google Chrome                             |
| **Connect window lists nothing**                         | Charge-only USB cable, or the ESP32 has no power light                                 | Swap the cable for a data cable                                              |
| **“Could not open that device”**                         | The Arduino Serial Monitor is still open                                               | Close it, then Connect again                                                 |
| **Connected, but 0 frames/s**                            | The program is not on this ESP32                                                       | Do Stage 4 for this board                                                    |
| **Upload stuck on “Connecting……”**                       | The ESP32 did not enter upload mode                                                    | Hold BOOT until numbers appear                                               |
| **No bar moves, whatever you press**                     | Ribbon in upside down or not latched; common not on the + rail; EN or VCC wire missing | Redo the Stage 5 probe test. If that passes, the fault is on the ribbon side |
| **All bars at full, or jumping randomly**                | Resistor not connecting SIG to the − rail, or ESP32 GND wire missing                   | Reseat the resistor legs; check the black wire                               |
| **Pressing a pad moves the wrong bar in the probe test** | Two S wires swapped                                                                    | Use the Stage 5 table                                                        |
| **One pad moves two bars**                               | Two jumper pins in the same row, or bare ends touching                                 | Give each wire its own row                                                   |
| **A pad moves no bar**                                   | Its stripe is wired as a spare, or its jumper is loose                                 | Recheck that pin with the probe test                                         |
| **A channel never goes green when mapping**              | That C pin is wired to a spare stripe                                                  | Move the wire to the stripe that is missing                                  |
| **Bars move but only a little**                          | 10 kΩ stand-in resistor, or light pressure                                             | Fit the 47 kΩ. Slide the colour scale down                                   |
| **Bars hit full as soon as you stand**                   | Sensitivity too high for your weight                                                   | Swap the 47 kΩ for 22 kΩ or 10 kΩ                                            |
| **Readings freeze or drop out while walking**            | A jumper worked loose                                                                  | Press every wire home. If it keeps happening, it is time for Option B        |
| **Steps found is far too low or too high**               | Not zeroed with shoes on, or cables tugging                                            | Zero while seated with feet up; record again                                 |

# 8 What I could not check

I wrote this from the listing’s text and from another builder’s notes on the same style of insole. Three things depend on seeing the real part. A photo of the ribbon end, close up, with the adapters beside it, would let me settle all three.

| **Unknown**                                                                 | **Why it matters**                                                                     | **What the guide does about it**                          |
|-----------------------------------------------------------------------------|----------------------------------------------------------------------------------------|-----------------------------------------------------------|
| **Which stripes are common, sensor and spare**                              | Decides where 18 wires go                                                              | Stage 7 finds out by test                                 |
| **Whether the ribbon is two 10-stripe plugs or one 20-stripe plug**         | Decides which adapter to buy                                                           | Section 3 says count the stripes before ordering adapters |
| **Which face of the ribbon has the bare metal, and how long the ribbon is** | Decides which way up it goes in, and whether the adapters sit at the ankle or the shin | Figure 5 and Stage 11 cover both cases                    |

I also could not run the ESP32 program on real hardware from here. It is short and uses only standard Arduino commands, and the dashboard was tested end to end with simulated walking data. Stage 4, step 22 is the moment you will know the program runs.
