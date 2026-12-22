# Pressure insole

![The v2 dashboard playing its built-in demo](../docs/img/v2_dashboard.png)

*Simulated data from the dashboard's demo mode.*

| | [v2: ready-made](v2-ready-made) · **current** | [v1: six sensors](v1-six-fsr) · superseded |
|---|---|---|
| Sensors per foot | 16 pads, printed in one insole | 6 loose FSR402, placed by hand |
| Electronics per foot | ESP32, CD74HC4067 multiplexer, two ribbon adapters, one 47 kΩ resistor | ESP32, six 10 kΩ resistors |
| Link to laptop | USB cable | WiFi or USB |
| Software | One HTML file in Chrome or Edge, nothing to install | Python server and web dashboard |
| Rate | 50 per second | 100 per second |
| Force calibration | None. Millivolts only | Yes, per sensor |
| Tests | Demo mode only | 8 suites |
| Run on real hardware | **Not yet** | Three channels on a breadboard, with test sketches |

## Start building v2

1. Open [`Insole_Dashboard.html`](v2-ready-made/Insole_Dashboard.html) in Chrome and press **Try the demo**
2. Follow [`BUILD_AND_USE.md`](v2-ready-made/guide/BUILD_AND_USE.md): 75 numbered steps, no electronics knowledge assumed
3. Turn the wiring around in 3D with [`wiring_explorer_3d.html`](v2-ready-made/wiring_explorer_3d.html) (needs internet for one library)

**Before ordering ribbon adapters, count the metal stripes on the insole's ribbon.** The guide says which to buy for each case.

## v2 wiring, per foot

| ESP32 pin | Goes to |
|---|---|
| 3V3 | + rail → multiplexer VCC, and the insole's common stripe or stripes |
| GND | − rail → multiplexer GND, multiplexer EN, one leg of the 47 kΩ resistor |
| 34 | Multiplexer SIG, with the other leg of the resistor |
| 25, 26, 27, 14 | Multiplexer S0, S1, S2, S3 |
| – | Multiplexer C0–C15 ← the 16 sensor stripes, in any order. The dashboard learns the order |

## v2 data formats

**Serial**, 115200 baud, 50 lines a second: `I,<milliseconds>,<v0>,…,<v15>`. Values are millivolts, about 0 with no pressure to about 3100. Lines starting with `#` are comments.

**Recording (.csv):** comment lines with name, date, zero values and pad map, then `time_s,L0…L15,R0…R15`, in millivolts. Recordings are personal data: keep them out of git.
