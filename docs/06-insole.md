# Insole

Everything about the insole is in [`insole/README.md`](../insole/README.md): the two designs, wiring, data formats and the build guide.

**Why pressure as well as video?** Video shows how joints move but not where the load goes. An insole shows which part of the foot takes weight and when, and times each step more finely than 30 fps video.

**Why v1 was replaced.** Six loose sensors meant placing each by hand, 12 crimps and six resistors per foot, and wires that pull out when walking. Ready-made insoles with 16 printed pads remove all of that. The price is a ribbon connector whose layout the listing does not document, and one extra part, a multiplexer, because the ESP32 has only six usable analog pins with WiFi on.

**Why USB instead of WiFi in v2.** Fewer things to configure for a first build. A 3 m cable is enough for a treadmill. v1's WiFi firmware and bridge are the starting point if that changes.

**What you can conclude.** Timing first, then change on the same pad over time. Never absolute force: values are millivolts, and pads drift as they warm.
