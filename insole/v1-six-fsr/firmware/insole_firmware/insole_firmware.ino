// =============================================================================
//  insole_firmware.ino
//
//  DIY plantar-pressure sensing insole -- ESP32 firmware.
//  Implements insole/v1-six-fsr/PROTOCOL.md v1.0.
//
//  Board:  ESP32-DevKitC-32E (ESP32-WROOM-32E module), Arduino framework.
//  Core:   ESP32 Arduino core 3.x (tested against 3.3.12). See README.
//  Power:  USB power bank. No battery management, no battery voltage sense.
//
//  ---------------------------------------------------------------------------
//  WHAT THIS DOES
//  ---------------------------------------------------------------------------
//  * Samples six FSR voltage dividers at 100 Hz on ADC1.
//  * Streams them to a laptop bridge as batched JSON over a WebSocket.
//  * Streams the same data as CSV over USB serial at 115200 baud, always.
//  * Survives WiFi dropouts and bridge restarts without a reboot.
//  * Stores foot identity, WiFi credentials, bridge address and tare in NVS,
//    so BOTH BOARDS RUN THE IDENTICAL BINARY and differ only in stored config.
//
//  ---------------------------------------------------------------------------
//  TASK LAYOUT  (this is the important design decision)
//  ---------------------------------------------------------------------------
//     core 1 (APP_CPU), prio 5 : "sampler"   -- ADC only, 100 Hz, never blocked
//           |  ring buffer (512 samples = ~5 s of slack)
//           v
//     core 0 (PRO_CPU), prio 3 : "transport" -- WiFi, WebSocket, serial, NVS
//     core 1,           prio 1 : loopTask    -- deliberately idle
//
//  Network work can stall for hundreds of milliseconds (DHCP, TCP retransmits,
//  flash writes). Putting the sampler on its own core with a buffer in between
//  means those stalls cost buffer space, never sample timing. Gait event timing
//  is the entire point of this device, so jitter is not an acceptable trade.
//
//  ---------------------------------------------------------------------------
//  HARD HARDWARE CONSTRAINTS (do not "optimise" these away)
//  ---------------------------------------------------------------------------
//  * ADC2 CANNOT BE USED WHILE WIFI IS ACTIVE. All six channels are on ADC1,
//    which on this module has exactly six usable pins. There are no spares.
//  * GPIO34/35/36/39 are INPUT-ONLY and have NO internal pull-up or pull-down.
//    A disconnected sensor input therefore floats -- usually reading near full
//    scale. That is the most common wiring fault on this circuit.
//  * Silkscreen: this board prints RAW GPIO NUMBERS. There is no A0-A5, no D34
//    and no VP/VN labelling -- GPIO36 and GPIO39 are printed plainly as "36"
//    and "39". All six sensor pins are consecutive: 3rd-8th down the left column.
//
//  ---------------------------------------------------------------------------
//  FIRST RUN, SHORTEST PATH
//  ---------------------------------------------------------------------------
//    1. Flash. Open Serial Monitor at 115200, line ending "Newline".
//    2. You should already see `D,...` CSV lines. That is the whole bench test.
//    3. `stream off`  then  `help`  to configure. For WiFi:
//         set ssid   MyNetwork
//         set pass   MyPassword
//         set host   192.168.1.100
//         set foot   left            (use `right` on the second board)
//         stream on
//  ---------------------------------------------------------------------------
// =============================================================================

#include "commands.h"
#include "config.h"
#include "sampler.h"
#include "settings.h"
#include "status_led.h"
#include "transport.h"

void setup() {
  // A roomier TX buffer than the 256-byte default. Must be called BEFORE
  // begin(). At 100 Hz each CSV line is ~40 bytes = ~4 kB/s, which is about
  // 35% of the 115200 baud link -- comfortable, but the extra slack keeps a
  // briefly-busy host from costing us lines.
  Serial.setTxBufferSize(kSerialTxBufferSize);
  Serial.begin(kSerialBaud);

  // Solid LED while we come up.
  ledBegin();

  // Load foot / WiFi / bridge / tare from NVS. Must happen before anything
  // reads g_settings.
  settingsLoad();

  // Configure ADC1 and start the 100 Hz sampler on core 1.
  samplerBegin();

  // Start WiFi, the WebSocket client, the CSV output and the serial console
  // on core 0.
  transportBegin();
}

void loop() {
  // Intentionally empty.
  //
  // The Arduino loopTask runs on core 1, the same core as the sampler. Doing
  // real work here would compete with it for no reason -- everything that
  // matters already lives in the two tasks above. Sleeping 1 s at a time keeps
  // this task off the CPU entirely.
  vTaskDelay(pdMS_TO_TICKS(1000));
}
