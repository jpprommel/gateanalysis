# Playbook: pressure insole

Current design: [`insole/v2-ready-made`](../insole/v2-ready-made). Overview of both versions and the data format: [`insole/README.md`](../insole/README.md).

## Know what is unknown

As of the last update, nobody has run v2 on real hardware. Three facts depend on the physical insole: which ribbon stripes are common, sensor or spare; whether the ribbon ends in two 10-stripe plugs or one of 20; which face has bare metal. **Ask for a close photo of the ribbon end before advising on adapters or wiring.** Never present a guessed pinout as fact.

## Helping someone build

- Assume no electronics knowledge. One step at a time, each with what they should see afterwards. Point to the figure in the guide.
- Ask what they have in hand. Do not assume. Their boards may have bare holes with no pins, which changes the first step.
- Always test one layer at a time: upload the sketch, then the probe-wire test with no insole, then the ribbon, then mapping, then wearing it. Do not skip ahead when a layer fails.
- Safety: USB unplugged while wiring. No soldering iron near a sensor film. Check 3V3 and GND do not beep together before powering a soldered board.

## Debugging

Ask for observations, not conclusions: which channel, what number, does it change when pressed, what is unplugged. Then give possible causes ordered by likelihood and by how cheap they are to test.

| Symptom | First suspect |
|---|---|
| No serial port on a Mac | Charge-only cable, then the CH340 driver |
| Dashboard will not connect | Arduino Serial Monitor is still open |
| All channels high or dancing | Resistor from SIG to ground, or the ground wire |
| Nothing moves | EN to ground, VCC, or the common wire |
| Wrong bar moves in the probe test | Two S wires swapped |
| Saturates when standing | Resistor too large: 47 kΩ → 22 kΩ → 10 kΩ |

If the dashboard's demo works and the hardware does not, the fault is in the hardware or the sketch. Use the demo to split the problem.

## Reading recordings

- Values are millivolts, **not newtons, kilograms or kPa**. Never attach a force unit. v1 has a calibration procedure; v2 does not.
- Trust timing first: steps, stance, swing, left–right timing. Then changes on the same pad in the same shoe. Trust left–right load split least, because the two insoles are not matched sensors.
- Pads warm up and drift. Zero with shoes on and feet off the floor before each recording.
- Record at least three walks per condition, the same as video.

## Syncing with video

Both systems need one shared sharp event. Have the person stamp three times at the start and end, in view of both cameras. The stamps are spikes in the insole data, visible in the video and audible in its sound track. Fit offset **and** drift from the two groups. This is a method to follow, not finished code.
