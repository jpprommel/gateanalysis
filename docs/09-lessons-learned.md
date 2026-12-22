# Lessons learned

Each entry cost time once. Add to the list when something surprises you.

## Filming

- **Too few checkerboard tilts** left the focal lengths undetermined and forced a grid search and a second calibration.
- **Two boards are not one board.** In two calf-raise set-ups each camera saw a different board, so the cameras could not be related.
- **A mark seen by one camera cannot be placed in 3D.** Plan camera positions from the marks, not from the room.
- **A mirror is manageable** if the reflection is clearly smaller than the person.
- **Mixed frame rates and zoom** can be converted, but each adds doubt.

## Analysis

- **Confirm which side the camera sees from the image.** This was once assumed wrong and had to be corrected by the person filmed.
- **Say what you left out.** The first calf-raise report silently skipped the 3D model the person expected, and claimed the skin marks were not needed. They turned out to be the key to the big-toe result.
- **The whole-body pose model fails on close-ups.** It swapped feet and has three points per foot.
- **One body model is not enough.** Two of three headline differences changed size or vanished in the second.
- **A missing cross-check looks like a passed one** unless the code says otherwise. It now does.
- **Belt speed × step time** is a free, independent scale check.
- **Pool all walks for camera geometry** when the cameras did not move.
- **Compare toes at equal heel height.**
- **Raw audio correlation has several near-equal peaks.** Correlate envelopes first, then refine.

## Running it

- **Hosted sandboxes may block the model downloads.** Fetch the weights in a browser and copy them in.
- **Long jobs die with the shell that started them.** Write partial results, skip finished work, re-run in chunks.
- **Save the scripts you run by hand.** The original audio sync was typed interactively and had to be rewritten for this repository.
- **Verify every cut clip before deleting originals**, and keep the full-length synced versions: re-rendering needs them.
- **Absolute paths in scripts** make them single-use. Settings now live in the session folder.

## Building the insole

- **Ask what the boards look like.** Bare holes and soldered pins need different first steps.
- **Charge-only USB cables and a missing CH340 driver** look like a dead board.
- **Do not solder thin-film sensors.** Heat destroys them in seconds. Crimp, or use a ribbon connector.
- **Sensors saturate** under body weight with too large a resistor. Choose it with someone standing, not with a thumb.
- **Buying the insole beat building it.** Six loose sensors needed 12 crimps and 6 resistors per foot. The ready-made one needs a multiplexer and one resistor.
- **ESP32 ADC2 pins stop working with WiFi on.** Six usable analog pins, no spares. A multiplexer removes the limit.
- **Diagrams need to be looked at.** Several came out with overlapping labels or wires that seemed to go to the wrong place.
- **Say "untested on hardware" until it is not.**
