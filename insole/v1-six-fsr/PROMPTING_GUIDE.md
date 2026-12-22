# Prompting Guide — Extending the Insole System

You asked for instructions on how to prompt an AI agent to write and extend the code for this
project. This is that guide. It is written for *this* codebase specifically, not generic advice.

---

## 1. The single most important rule

**Always point the agent at `PROTOCOL.md` first.**

```
Read insole/v1-six-fsr/PROTOCOL.md in full before writing any code.
It is the binding contract for pin assignments, channel order, and the wire format.
If something in it is wrong, tell me — do not silently deviate from it.
```

Everything in this system — the firmware, the bridge server, the web UI, the recorded CSV
columns — agrees on one contract. The failure mode that will waste the most of your time is an
agent "helpfully" renaming a field, reordering channels, or moving a sensor to a different GPIO.
When that happens the system does not crash; it produces *subtly wrong data*, which is far worse
in a measurement project. The sentence "do not silently deviate" is doing real work. Keep it.

The second half of that rule matters too: if the contract genuinely *is* wrong, you want to hear
about it rather than have the agent quietly paper over it. Invite the pushback explicitly.

---

## 2. The context primer

Paste a version of this at the start of any new session. Agents have no memory of previous
conversations, and a cold agent will make bad assumptions about hardware it cannot see.

```
Project: this repository (gateanalysis)

I have a working markerless gait-analysis pipeline (Pose2Sim + OpenSim + a custom
`gaitkit` Python package) documented in docs/04-walking-pipeline.md. I am extending it with a DIY
plantar-pressure insole.

Hardware, as physically built:
- 2x ESP32-DevKitC-32E (ESP32-WROOM-32E), one per foot, USB-powered from a power bank.
  No onboard battery, no LiPo charging.
- 6x 6kg thin-film FSRs per foot, each in a 10k ohm voltage divider.
- Sensors on ADC1 pins only: GPIO 36, 39, 34, 35, 32, 33, in the channel order
  hallux, met1, met23, met5, midfoot, heel.
- ADC2 is unavailable because WiFi is active. There are no spare analog channels.

The binding contract is insole/v1-six-fsr/PROTOCOL.md. Read it first.
Code lives in insole/v1-six-fsr/ split into docs/, firmware/, dashboard/.
```

Trim it as needed, but never drop the ADC2 constraint or the channel order. Those two facts
are the ones an agent is most likely to get wrong from general knowledge, because the generic
internet answer for "ESP32 analog pins" includes ADC2 pins that will silently return garbage
the moment WiFi comes up.

---

## 3. Make the agent verify, not just write

The default behaviour of most agents is to write plausible code and declare success. For a
measurement system, plausible is not good enough. Add an explicit verification demand:

```
Do not just write code and declare victory. Before you report back:
- actually run it
- show me the output you observed
- if you could not run it, say so plainly and say what is therefore unverified
```

For firmware specifically:

```
arduino-cli is installed. Actually compile the sketch for esp32:esp32:esp32 and fix
every error and warning until it builds clean. Paste the build output.
```

For the dashboard:

```
Run the server in simulator mode, connect a headless WebSocket client to it, and assert
that frames arrive with the field names from the contract at close to 100 Hz. Then
exercise Start/Stop capture and inspect the resulting CSV columns.
```

That last pattern — **"use the simulator to prove the software works before blaming the
hardware"** — is the highest-leverage habit in this whole project. Most of your debugging
sessions will be a question of whether the problem is a loose wire or a software bug, and the
simulator is what separates those two.

---

## 4. Worked example prompts

### Adding a derived metric

Bad:
```
add contact time
```

Good:
```
Read PROTOCOL.md. In dashboard/server/, add a derived metric: stance contact time per
foot, computed live from the heel and met channels.

Definition: stance begins when total force across all six channels crosses above 5% of
that foot's observed bodyweight baseline and stays above for >50 ms; it ends when it
falls below for >50 ms. The hysteresis and the 50 ms debounce are there to stop sensor
noise producing phantom steps — keep them.

Expose it as a new field in the bridge->browser `data` message and show a rolling mean
of the last 10 steps in the connection/health panel. Do not change the existing field
names. Add it to the recorded session.json summary too.

Verify in simulator mode and tell me the contact times you measured.
```

Note what the good version supplies: the file to change, the precise definition including edge
cases, *why* the edge-case handling exists, what not to break, and how to prove it works.
The reason to state the "why" is that an agent that understands the intent will handle the
cases you forgot to enumerate; one that only has the rule will not.

### Changing something in the contract

```
I want to add a 7th sensor for the lateral heel.

Before writing any code: the contract says ADC1 only exposes six usable pins on this
board and ADC2 is dead while WiFi is on. Tell me what the real options are (external
ADC over I2C, analog multiplexer, dropping a channel, switching board) with the
tradeoffs of each. Do not start implementing until we have picked one.
```

This is the pattern for anything that touches the contract: **make the agent do the analysis
before the implementation.** Hardware constraints are where agents are most confidently wrong,
and an agent that has started writing code is strongly biased toward making that code the answer.

### Integrating with the existing video pipeline

```
Read docs/04-walking-pipeline.md
to understand the existing gaitkit pipeline and how multi-camera sync is done via audio
cross-correlation.

Then write a module that time-aligns a recorded insole session (recordings/<id>/) with
a video capture, so insole heel-strike events can be compared against the Zeni events
gaitkit already derives from pose.

The insole CSVs carry a host-clock unix-ms column specifically for this. Propose the
alignment approach first and wait for my sign-off before implementing.
```

---

## 5. Things to tell the agent *not* to do

Include these as standing constraints; each corresponds to a real failure this project has
already hit or is likely to hit:

- **"Do not change the channel order or the GPIO map."** Silent data corruption.
- **"Do not present uncalibrated readings as newtons."** The FSRs are nonlinear and drift;
  until a channel is calibrated, only relative values are meaningful. An agent will happily
  slap a unit label on a raw number.
- **"Do not use `delay()` in the sampling path."** It wrecks the 100 Hz tick.
- **"Do not add ADC2 pins."** They return garbage with WiFi active.
- **"If you generate a matplotlib diagram, open the PNG and look at it before telling me it
  is done."** Generated diagrams in this project have repeatedly come out with overlapping,
  unreadable labels. An agent that does not look at its own output will not notice.

---

## 6. Prompting for hardware debugging

When something physical is wrong, give the agent observations, not conclusions. You do not
yet know what the cause is, and stating a guess as fact sends the agent down your wrong path
instead of its own right one.

Bad: `my heel sensor is broken`

Good:
```
Channel 5 (heel, GPIO33) reads 3290 mV constantly and does not change when I press it.
The other five channels behave normally and respond to pressure. Serial mode, not WiFi.
I have not re-seated any wires yet.

What are the possible causes, ordered by how likely they are and how cheap they are to
test? Give me a specific test for each one.
```

The "ordered by likely and cheap to test" phrasing matters — it gets you a diagnostic plan
instead of a list of possibilities. For the symptom above, incidentally, a pinned-high reading
is the classic signature of a missing or disconnected 10 kΩ pulldown, because with nothing
tying the divider midpoint to ground the input floats up toward 3V3.

---

## 7. Running agents in parallel

This system was built by three agents working simultaneously — one on the manual, one on the
firmware, one on the dashboard. That worked because the contract was written *first*, as a
separate step, and every agent was given it.

If you do this again:
1. Write or update the contract yourself before launching anything.
2. Give each agent exactly one directory it is allowed to write to.
3. Put the full contract in each prompt, not just a path to it — a file read can race.
4. Audit the outputs against each other afterward. Do not assume agreement; check the actual
   field names in the actual files on both sides of each interface.

Step 4 is not optional. Parallel agents fail at the seams, and the seams are precisely the
places where no single agent felt ownership.
