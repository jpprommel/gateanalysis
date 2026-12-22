**PHASE 5B**

**The permanent build: solder, crimp, assemble**

Companion to 00_BUILD_MANUAL.md. Read it after Checkpoint 4 and before the manual's Phase 5.

Time: about 4 hours for the first foot, 2 hours for the second. Do not do it tired.

> **WHY THIS DOCUMENT EXISTS**
>
> The build manual gets you to a working set of six channels without a soldering iron, on purpose: nothing in Phases 0 to 4 needs one, and not owning one should not stop you starting.
>
> But a breadboard is a bench tool, and your jumper wires have been pushed into the ESP32's bare holes — which grips well enough to prove a circuit and nowhere near well enough to walk on. This document is the permanent version of the same circuit: the same six dividers, the same six pins, built so it survives being stood on.

## Where this fits in the manual

Phase 5B slots inside the manual's Phase 5. Everything about sensor placement still applies exactly as written; what changes is how the wires are joined.

| **Manual section**                 | **Use it?**    | **What changes**                                              |
|------------------------------------|----------------|---------------------------------------------------------------|
| **§5.1 Where the six sensors go**  | Yes, unchanged | Same six positions, same marking method                       |
| **§5.2 Load-spreading discs**      | Yes, unchanged | Still rigid, still 10–15 mm                                   |
| **§5.3 Stick the sensors down**    | Yes, unchanged | Tails still point at the heel                                 |
| **§5.4 Routing and strain relief** | Mostly         | Same tape rules; the bundle is 7 wires, not 12                |
| **§5.5 Mount the board**           | Replaced       | A carrier board replaces the breadboard — §5B.3 to §5B.5 here |
| **§5.6 Re-check every channel**    | Yes, unchanged | Still the test that matters                                   |

# 5B.0 Three ways to join two pieces of metal

This whole phase is three techniques used in three places. If you can name which one a given connection needs, you already understand the phase.

| **Kind of join** | **Where you use it**                                             | **Heat?**          | **Can it be undone?**       |
|------------------|------------------------------------------------------------------|--------------------|-----------------------------|
| **Solder**       | The ESP32's own pins (once). The carrier board. The heel splice. | Yes — about 350 °C | Only by melting it again    |
| **Crimp**        | Every connection at a sensor. Twelve per foot.                   | No. None at all.   | No — cut it off and redo it |
| **Push on**      | The ESP32 into its headers. The housings onto the FSR tabs.      | No                 | Yes — pulls straight off    |

> **THE ONE RULE THAT MATTERS**
>
> Never put a soldering iron anywhere near an FSR. The sensor is a plastic film sandwich and its tabs conduct heat straight into it; the layers deform and the sensor is ruined in about two seconds. That is why crimping exists in this build at all, and it is on the manual's short list of things that genuinely cause damage (§0.4).

# 5B.1 Check what you have, then practise

Your ESP32 has a row of empty holes down each long edge rather than metal posts. That is the version sold with its headers loose, and it means one extra job at the start: the pins get soldered into the board before anything else.

![figure](phase5b-img/image6.png)

## Parts for this phase

| **Part**                          | **How many, per foot** | **Note**                                                   |
|-----------------------------------|------------------------|------------------------------------------------------------|
| **Perf board, 2.54 mm holes**     | 1                      | 5 × 7 cm, about 2 × 2¾ inches                              |
| **Female header strip, 19-pin**   | 2                      | Soldered to the perf board. The ESP32 plugs into these     |
| **Male header strip, 19-pin**     | 2                      | Soldered into your ESP32's holes. Check the bag it came in |
| **10 kΩ resistor**                | 6                      | One per channel                                            |
| **Bare wire for the ground rail** | about 10 cm            | A straightened resistor leg offcut is ideal                |
| **Silicone wire, 26 AWG**         | about 4.5 m            | Six colours plus red — see the cutting list                |
| **Female crimp terminals**        | 12                     | Two per sensor                                             |
| **2-pin housings**                | 6                      | One per sensor                                             |
| **Heat shrink**                   | 1 piece, 25 mm         | For the heel splice                                        |
| **Zip tie**                       | 1                      | Strain relief, wrapped around the board                    |

## Tools

| **Tool**           | **Setting or spec**      | **Notes**                                                     |
|--------------------|--------------------------|---------------------------------------------------------------|
| **Soldering iron** | 350 °C                   | Tin the tip before the first joint and whenever it looks dull |
| **Solder**         | 63/37 rosin core, 0.8 mm | Melts at 183 °C. Lead-free works but is less forgiving        |
| **Flush cutters**  | —                        | For trimming legs. Point the cut away from your face          |
| **Wire strippers** | 26 AWG notch             | 26 AWG is fine here — a little stiffer than 28, same crimps   |
| **Crimping tool**  | Ratcheting               | Use the position marked for 26 AWG if it has one              |
| **Multimeter**     | Continuity + resistance  | The most useful tool in this phase by a wide margin           |
| **Heat gun**       | Low                      | A hair dryer on hot works, just slower                        |
| **Kapton tape**    | —                        | Over the sensor joins. Ordinary tape also works               |

## Cutting list, one foot

| **Wire**                       | **How many** | **Typical length**       | **Measure from**                  |
|--------------------------------|--------------|--------------------------|-----------------------------------|
| **Signal — hallux (white)**    | 1            | 55 cm                    | Big toe → up the leg to the board |
| **Signal — met1, met23, met5** | 3            | 52 cm each               | Ball of the foot → the board      |
| **Signal — midfoot (purple)**  | 1            | 45 cm                    | Outer arch → the board            |
| **Signal — heel (grey)**       | 1            | 40 cm                    | Heel → the board                  |
| **Red, splice to the board**   | 1            | 38 cm                    | Heel → the board                  |
| **Red, sensor to splice**      | 6            | 26, 22, 22, 22, 14, 6 cm | Each sensor → the heel            |

**1.** Look along the two long edges of your ESP32. You have a row of empty holes, not metal posts — so male pin strips get soldered into those holes before anything else can happen (Figure P1).

**2.** Find the antistatic bag the ESP32 came in and look for two black strips with 19 gold pins each. Boards sold with unsoldered holes almost always include them.

**3.** If they are not in the bag, stop and buy 2.54 mm male breakaway header before you start. You need 38 pins per board, so 76 for both feet — two 40-pin strips covers it.

**4.** Set the iron to 350 °C and let it come fully up to temperature. Wipe the tip on a damp sponge or brass wool, then melt a little solder onto it so it goes shiny. A dull grey tip will not transfer heat and causes most bad joints.

**5.** Practise three joints on a spare corner of the perf board: push a scrap of wire into a hole and solder it. Compare each against Figure P9. Do not start the real board until one of yours looks like panel 1.

**6.** Practise three crimps on wire offcuts, following Figure P13. Pull each as hard as you can with your fingers. Do not go on until all three survive.

**7.** Cut the wires for one foot using the cutting list above. Measure your own routes with a piece of string first — those lengths are typical, not a specification.

> **PRACTISE ON SCRAP FIRST — IT IS NOT A WASTE OF TIME**
>
> Your first solder joint and your first crimp will both be poor, and that is normal. The only question is whether they are poor on a scrap of wire or on the ESP32. Six good joints beat thirty-eight rushed ones.

# 5B.2 Follow one channel all the way through

Nothing gets built in this section. It exists so that when you are holding the iron you already know what every joint is for. Read it once, then come back to it whenever you are not sure what connects to what.

## The circuit has not changed

Every channel is the same voltage divider you already have working: 3V3 into the FSR, the midpoint to the GPIO, 10 kΩ from the midpoint down to ground. Same six pins, same channel order, same firmware.

![figure](phase5b-img/image3.png)

> **A USEFUL CONSEQUENCE**
>
> If a channel worked at Checkpoint 4 and does not work now, the fault is a joint you made — never the design, never the pin choice, never the code. That narrows every piece of debugging in this phase to one question: which connection did I make badly?

## Every join in one channel

![figure](phase5b-img/image7.png)

Read down that figure and the whole phase is in it. Written out as a list:

| **\#** | **The join**                     | **Kind** | **What it holds together**                   |
|--------|----------------------------------|----------|----------------------------------------------|
| **1**  | Wire into terminal               | Crimp    | The stripped copper and the terminal's wings |
| **2**  | Housing onto the tabs            | Push on  | The terminals and the FSR's two flat tabs    |
| **3**  | The heel splice                  | Solder   | Six short red wires and one long red wire    |
| **4**  | Red wire to the 3V3 tail         | Solder   | The long red wire and the 3V3 header pin     |
| **5**  | Signal wire AND resistor leg     | Solder   | Two pieces of metal onto one GPIO header pin |
| **6**  | Resistor's other leg to the rail | Solder   | The resistor and the bare ground wire        |
| **7**  | Ground rail to the GND tail      | Solder   | The bare ground wire and the GND header pin  |
| **8**  | Header pins to the board         | Solder   | 38 female header pins and 38 perf board pads |
| **9**  | Male pins into the ESP32         | Solder   | 38 male pins and the ESP32's 38 holes        |
| **10** | ESP32 into the header            | Push on  | 38 pins gripped by 38 sprung sockets         |

> **THE ONE THING TO TAKE FROM THIS**
>
> Joins 9 and 10 are the pair people mix up. The male pins are SOLDERED into the ESP32 and then PUSHED into the header. So the ESP32 does get soldered — once, to its own pins — and after that it lifts in and out freely for the rest of the project.
>
> Everything else about the ESP32 is a push fit. There is no solder between the ESP32 and the perf board, and none between the ESP32 and any wire.

## Where the sensor's second wire goes

This is the connection that is easiest to get wrong, and the question is a fair one: the sensor has two wires, one clearly goes to 3V3, so does the other go to ground? No. It goes to that channel's GPIO tail. Ground is reached through the resistor, on the board, not from the sensor.

![figure](phase5b-img/image12.png)

## What the six channels share

Two things are common to all six and everything else is private to one channel. In particular the ground rail is a single wire that touches all six resistors AND the GND pin — not one rail per channel, and not a separate wire each time.

![figure](phase5b-img/image11.png)

# 5B.3 Headers onto the perf board

The carrier board is a piece of 5 × 7 cm perf board, about 2 × 2¾ inches, with 2.54 mm hole spacing. It does the job the breadboard was doing: it holds the ESP32, holds the six resistors, and gives the foot wires something solid to attach to.

> **THE FEMALE HEADERS GO ON FIRST, AND THAT IS DELIBERATE**
>
> Once these two strips are soldered square to the perf board, they become the jig that holds the ESP32's own pins straight in §5B.4. Doing it in this order is what guarantees the two boards mate afterwards.

![figure](phase5b-img/image15.png)

**8.** Lay the bare ESP32 flat on the perf board near one end, antenna end at the top, USB-C end pointing at the bottom edge. Leave about six free rows of holes below the USB-C end — that is where the strain relief goes.

**9.** Slide it until its two rows of holes sit directly over holes in the perf board. Every hole should line up with a hole; if they do not, you are half a hole out, so shift it sideways.

**10.** Count how many perf board columns separate the two rows. It will be 9 or 10. Write the number on the board with a marker — that is your board measured, with no guessing.

**11.** While the ESP32 is still lying there, read its silkscreen and mark the board EDGE: one marker line on the thin side edge beside the top pin (3V3) and a second beside position 14 (GND). Edge marks are visible from both sides, so they survive turning the board over.

**12.** Put a blob of marker on that same edge so you can always tell which of the two strips is header A — the one with 3V3 and all six sensor pins.

**13.** Lift the ESP32 off and set it aside.

**14.** Push a 19-pin female header into the perf board in the column where one row of ESP32 holes sat, and the second female header into the other column.

**15.** Check the spacing again by eye against the number you wrote down, and check the six free rows are still clear below.

**16.** Turn the board over. The 38 header pins now poke through as short square tails.

**17.** Solder one pin at each end of each strip — four joints in total. Three seconds each: iron touching the pad and the pin together, solder fed in beside the iron, never onto it.

**18.** Turn the board back over and check both strips sit flat and square. If one is tilted, reheat its end pin and press the strip down while the solder is liquid. This is far easier now than after all 38 are done.

**19.** Solder the remaining 34 pins, one strip at a time, checking against Figure P9 every few joints.

**20.** Let it cool, then look at all 38 under a bright light. Redo anything that looks like panel 2 or panel 3 of Figure P9.

**21.** Look along each strip edge-on, down its length, for solder spanning two neighbouring pins. A bridge is obvious from this angle and invisible from above.

> **WHY SOLDER FOUR PINS, CHECK, AND ONLY THEN DO THE REST**
>
> A header strip soldered at a slight angle is almost impossible to correct once nineteen pins are holding it there, and a skewed strip means the ESP32 will not seat. With four tack joints you can still reheat one and nudge the strip square in a couple of seconds.

![figure](phase5b-img/image16.png)

# 5B.4 Give the ESP32 its pins

This is the only time an iron touches the ESP32. Do not attempt it freehand — let the perf board you just built hold the pins square while you work.

![figure](phase5b-img/image13.png)

**22.** Take the two male header strips. Look at them side-on: the pins stick out further on one side of the black plastic than the other. The LONG side goes down into the sockets; the SHORT side goes up through the ESP32.

**23.** Push one male strip down into each female header on the perf board, long pins first, until the plastic sits against the socket. The two strips are now standing perfectly parallel, held by the thing they will have to fit later.

**24.** Lower the bare ESP32 over the short pins so they come up through its 38 holes. It should drop on with no force at all. Antenna end at the top, matching your edge mark.

**25.** Check the ESP32 is sitting level and that a pin is showing through every hole. A hole with no pin in it means you are one position out — lift it off and try again.

**26.** Solder the four corner pins only. Then look from the side: the ESP32 should be parallel to the perf board, not tilted.

**27.** Solder the remaining 34 pads, two to three seconds each. Keep the iron on the pad and the pin together, feed the solder in beside it.

**28.** Let everything cool for a minute. Then lift the ESP32 straight up — its pins come away with it, because they are soldered to the ESP32 and only pushed into the sockets.

**29.** Push it back in once to confirm it seats cleanly, then pull it off again and put it somewhere safe. It does not go back on until the board is tested.

> **THE ESP32 IS NOW A PLUG-IN MODULE FOR GOOD**
>
> From here on it lifts out whenever you want: to reflash it, to swap the left and right boards, or to reuse it on something else when this project is finished. Never solder it to the headers and never glue it down.

![figure](phase5b-img/image2.png)

# 5B.5 The underside, one channel at a time

Six resistors, one ground rail and seven wires. The order below builds the rail first, then does channel 0 completely and tests it, and only then repeats five times — the same logic the manual used for Phase 3 and Phase 4.

![figure](phase5b-img/image5.png)

## What meets at a single tail

![figure](phase5b-img/image14.png)

## And what the ground rail actually is

![figure](phase5b-img/image8.png)

**30.** Turn the board over, left to right like turning a page, so the antenna end stays at the top. Header A is now on your RIGHT.

**31.** Find your edge marks. The 3V3 tail is the first. Skip one tail — that is EN, which this build never uses — and the next six in order are 36, 39, 34, 35, 32 and 33, channels 0 to 5. The second edge mark is GND.

**32.** Cut about 10 cm of bare wire for the ground rail. A straightened resistor leg offcut is perfect; otherwise strip the insulation off a scrap of solid wire.

**33.** Lay it on the underside about six holes in from header A, running parallel to the strip, and bend one end across so it reaches the GND tail.

**34.** Solder that end to the GND tail. That is one joint of the seven this single wire will end up with (Figure P11). Leave the rest of the rail loose for now.

**35.** Now build channel 0 only. Take a 10 kΩ resistor and bend both legs down at right angles close to the body so it will lie flat.

**36.** Hook one leg around the 36 tail and solder it there (Figure P10).

**37.** Trim the other leg so it just reaches the ground rail, hook it over the rail, and solder it. Channel 0's resistor is now connected between pin 36 and ground.

**38.** Strip 4 mm off the board end of the white wire and tin it — touch the iron to the bare strands and feed in a little solder until they turn silver and hold together as one.

**39.** Solder the white wire onto the SAME 36 tail, beside the resistor leg. Reheat the existing joint until it goes liquid, feed the wire in, add a little fresh solder, take the iron away.

**40.** Test channel 0 before you build another. Meter on resistance: 36 tail to GND tail should read about 10 kΩ. Meter on continuity: the far end of the white wire to the 36 tail should beep, and the 36 tail to the 3V3 tail should be silent.

**41.** If that passed, repeat the last six steps for channels 1 to 5 — yellow to 39, green to 34, blue to 35, purple to 32, grey to 33 — testing each one as you finish it. The rail collects every resistor as you go.

**42.** If a tail gets too crowded for both the resistor leg and the wire, solder the wire onto that resistor's own leg a few millimetres away instead. It is the same electrical point and it is easier to do well.

**43.** Strip, tin and solder the long red wire onto the 3V3 tail. Nothing else shares that tail, so this one is easy.

**44.** Trim every protruding leg flush with the flush cutters, holding the offcut so it cannot fly.

**45.** Gather the seven wires into a flat bundle against the free rows below the headers, and pass a zip tie right around the board and over the bundle. Perf board holes are about 1 mm, so the tie goes around the board, not through it.

**46.** Pull the tie tight enough that the bundle cannot be moved by hand, then cut its tail off flush.

> **TESTING EACH CHANNEL AS YOU GO IS THE WHOLE POINT**
>
> Six resistors and seven wires is about twenty joints. If you solder all of them and then test, a failure could be any one of twenty. If you test after each channel, it can only ever be the two joints you just made.

# 5B.6 Test the whole board before a sensor touches it

You have tested each channel as you built it. This sweep catches anything that got disturbed afterwards — which, with a board you have been turning over repeatedly, is more likely than it sounds.

| **Touch one probe on** | **And the other on**             | **You should get** | **If you do not**                                                               |
|------------------------|----------------------------------|--------------------|---------------------------------------------------------------------------------|
| **The 3V3 tail**       | The GND tail                     | Nothing. Silence.  | You have a short. Find it now — this is the one fault that can damage the board |
| **Each GPIO tail**     | The GND tail (resistance range)  | About 10 kΩ        | That channel's resistor is not connected at both ends                           |
| **Each GPIO tail**     | The far end of its own wire      | A beep             | That wire's joint has not taken. Reflow it                                      |
| **Each GPIO tail**     | The next GPIO tail along         | Nothing            | A solder bridge between two header pins. Look along the strip edge-on           |
| **The 3V3 tail**       | The far end of the long red wire | A beep             | Reflow the 3V3 joint                                                            |
| **The GND tail**       | Each resistor's far leg          | A beep             | The rail has missed that resistor. This is the commonest rail fault             |

**47.** Set the multimeter to continuity — the symbol like sound waves. Touch the probes together once to confirm it beeps.

**48.** Work through the table above. Every row, every channel. You have already tested each channel as you built it, so this is the sweep that catches anything you disturbed afterwards.

**49.** Only when every row passes, plug the ESP32 back into its headers and connect the USB cable to your laptop.

**50.** Upload the Phase 4 sketch (manual §4.3) and open the Serial Monitor at 115200.

**51.** With no sensors connected yet, all six channels should read near 0 mV. That is the proof your resistors and rail are right: each 10 kΩ is holding its input down at ground.

> **THE READING FLIPS ROUND FROM PHASE 3 — AND THAT IS THE POINT**
>
> In Phase 3 a channel reading 3100 mV meant a disconnected wire, because a bare ESP32 input floats high. Now that the 10 kΩ resistors are permanently fitted, an unconnected channel is held down at ground instead, so a healthy board with no sensors reads near zero. A channel sitting at 3100 mV here is telling you its resistor is not connected at both ends.

# 5B.7 Crimp the sensor connectors

A crimp is a cold join: the terminal's metal wings are folded around the wire and squeezed hard enough that the two metals cold-weld. Done properly it is as good as solder, and it puts no heat anywhere near the sensor.

![figure](phase5b-img/image1.png)

![figure](phase5b-img/image9.png)

**52.** Lay the twelve sensor-end wires out in six pairs — one short red and one signal wire per sensor — and label each pair with a strip of tape.

**53.** Strip 3 mm off the sensor end of all twelve.

**54.** Crimp a female terminal onto each one, following Figure P13.

**55.** Pull every single crimp as hard as you can. Any that moves, cut off and redo. Twelve crimps, twelve tug tests.

**56.** For each pair, push the two terminals into one 2-pin housing until they click. Put the red in the same cavity every time — if red is on the left for one sensor, make it the left for all six.

**57.** Push each housing onto its FSR's two tabs. It should need a firm push and then stay put on its own.

**58.** If a housing slides off easily, pull it back off and squeeze its metal terminals very slightly with pliers, then try again.

**59.** Wrap a short piece of Kapton tape around each housing where it meets the tabs, so the join cannot work loose.

> **WHAT A FAILED CRIMP LOOKS LIKE LATER**
>
> It does not look like anything. The channel works on the bench, works when you press it with a thumb, and then drops out in the third minute of walking. That is why the tug test happens on all twelve, now, rather than on the ones you are unsure about.

# 5B.8 The heel splice

All six sensors need 3V3. Running six separate red wires up your leg would mean twelve wires in the bundle instead of seven, so the six reds are joined once, at the heel, where there is room and nothing presses on them.

![figure](phase5b-img/image10.png)

**60.** Thread a 25 mm piece of heat shrink onto the long red wire and push it well back, out of the way. Do this first. Everyone forgets once, and the only cure is cutting the finished joint apart.

**61.** Strip 8 mm off the heel end of each of the six short red wires, and off the heel end of the long red wire.

**62.** Twist the six short reds together into one bundle, then twist the long red into them.

**63.** Solder the twist: heat the bundle itself and feed solder into it until it wicks right through and the whole thing goes silver. Solder sitting on the outside in a blob has joined nothing.

**64.** Let it cool without blowing on it, then pull each of the seven wires individually. Nothing should move.

**65.** Slide the heat shrink over the joint and shrink it, keeping the heat moving so you do not scorch it.

**66.** Tape the finished splice flat. It lives in the heel area of the insole, where there is room and nothing presses on it.

> **ONLY THE RED WIRES EVER JOIN**
>
> The six coloured signal wires run from their sensor to the board without touching anything else. Joining two of them merges two channels, and the result still looks like healthy data in the Serial Monitor — the same silent fault the manual warns about at Checkpoint 4, where pressing met1 moves met23.

# 5B.9 Onto the insole

From here the manual takes over again. The sensors go in exactly the places and by exactly the method it describes; only the wiring behind them has changed.

**67.** Go back to the manual and do §5.1, §5.2 and §5.3 exactly as written: mark the six positions on your own insole, glue the load-spreading discs on, and tape the sensors down by their tails.

**68.** Route the bundle as in manual §5.4. The tape rules are unchanged — a strip 2 cm behind each sensor, then every 4–5 cm along the bundle.

**69.** Leave 3–4 cm of slack at the ankle, in a gentle S. This matters more now than on the breadboard, because a crimped housing pulled sideways will lift off a tab.

**70.** Strap the carrier board to the front of your shin as in manual §5.5, with the USB socket pointing down toward your foot. Run the strap over the ESP32 as well as the board.

**71.** Put something between the pin tails and your skin — a folded card or a thin pouch. The trimmed legs are blunt, but they are not comfortable.

**72.** Run manual §5.6 in full: press each sensor through the insole and confirm the right channel rises, then stand up and rock forward and back.

# Checkpoint 5B — do not build the second foot until this passes

**The test:** with the Phase 4 sketch running, press each of the six sensors through the insole and confirm the matching named channel rises. Then flex your ankle through its full range twenty times and press all six again. Nothing may have changed. Then run the manual's Checkpoint 5 rock-forward/rock-back test.

> **THE ANKLE FLEX IS THE REAL TEST**
>
> Pressing sensors on a desk proves the joints conduct. Twenty ankle flexes proves they conduct while being moved, which is the only thing that matters in a wearable. A channel that fails this was always going to fail — it has simply failed somewhere convenient.

| **Symptom**                                             | **Cause**                                                                                      | **Fix**                                                                                        |
|---------------------------------------------------------|------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------|
| **All six channels near 0 mV and nothing moves**        | 3V3 is not reaching the sensors — the splice or the long red wire                              | Beep from the 3V3 tail to the red pin of each housing. The splice is the usual culprit         |
| **One channel pinned at 3100–3300 mV**                  | That GPIO is floating — its resistor leg or the rail joint has come off                        | Beep that tail to GND. If it is not about 10 kΩ, the resistor is not connected at both ends    |
| **One channel near 0 mV and never moves**               | Its signal wire is open, its housing has lifted off the tab, or the second wire went to ground | Beep tail to housing. Then check Figure P6 — the second wire goes to the GPIO tail, not ground |
| **Pressing one sensor moves two channels**              | Two signal wires joined at the splice, or a solder bridge between two header pins              | Look along the header strip edge-on. Only red wires belong in the splice                       |
| **Board reboots over and over, or prints nonsense**     | Something is connected to 9, 10 or 11, or solder has bridged onto one                          | Those three sit just below 13 on header A. Nothing in this build goes there (manual §0.2)      |
| **The ESP32 will not push into the headers**            | A male pin soldered at an angle, or the two strips are not parallel                            | Straighten it with pliers. This is what the jig in Figure P2 exists to prevent                 |
| **A channel works, then dies when you flex your ankle** | A cold joint, or a crimp that looked fine but is not gripping                                  | Redo that one joint. A joint that fails when you move it would have failed on your first walk  |
| **Channels work but values drift upward over a minute** | Normal FSR creep under constant load                                                           | Not a fault. The tare command handles the baseline                                             |

# The whole phase on one page

![figure](phase5b-img/image4.png)

> **THEN DO IT AGAIN, MIRRORED**
>
> The second foot is the same build with the sensor positions mirrored, and it goes about twice as fast. Nothing in the wiring changes: same six pins, same channel order, same colours, same carrier board, same jig trick for the pins.
>
> The one thing that differs is the stored foot setting, which is manual §6.2 — and it is worth writing LEFT and RIGHT on the two carrier boards with a marker while you still know which is which.
