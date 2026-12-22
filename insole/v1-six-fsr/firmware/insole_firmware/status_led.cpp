// =============================================================================
//  status_led.cpp  --  Non-blocking blink patterns for the onboard LED.
//
//  Each pattern is just a list of durations in milliseconds, starting with an
//  ON phase and alternating ON/OFF. The updater walks the list on a millis()
//  timebase and wraps around at the end. No delay() anywhere -- this runs on
//  the transport task alongside the WebSocket pump.
// =============================================================================
#include "status_led.h"

#include "config.h"

namespace {

struct Pattern {
  const uint16_t* steps;  // alternating ON, OFF, ON, OFF ... durations in ms
  uint8_t         count;
  bool            solid;  // true => ignore steps, hold the LED on
};

// Durations in milliseconds. First entry is always an ON phase.
const uint16_t kStepsNoConfig[]       = {120, 160, 120, 1500};        // 2 blinks + pause
const uint16_t kStepsWifiConnecting[] = {100, 100};                   // 5 Hz
const uint16_t kStepsWifiNoServer[]   = {500, 500};                   // 1 Hz
const uint16_t kStepsStreaming[]      = {50, 1950};                   // heartbeat
const uint16_t kStepsSerialOnly[]     = {120, 160, 120, 160, 120, 1500};  // 3 blinks + pause
const uint16_t kStepsError[]          = {50, 50};                     // 10 Hz

const Pattern kPatterns[] = {
    /* LED_BOOTING         */ {nullptr, 0, true},
    /* LED_NO_CONFIG       */ {kStepsNoConfig, 4, false},
    /* LED_WIFI_CONNECTING */ {kStepsWifiConnecting, 2, false},
    /* LED_WIFI_NO_SERVER  */ {kStepsWifiNoServer, 2, false},
    /* LED_STREAMING       */ {kStepsStreaming, 2, false},
    /* LED_SERIAL_ONLY     */ {kStepsSerialOnly, 6, false},
    /* LED_ERROR           */ {kStepsError, 2, false},
};

// Per-state colours for the addressable RGB LED. Colour is far easier to read
// at a glance than counting blinks, so the blink pattern and the colour both
// carry the same meaning and you only need to recognise one of them.
struct Rgb {
  uint8_t r, g, b;
};

const Rgb kColours[] = {
    /* LED_BOOTING         */ {255, 255, 255},  // white  - solid
    /* LED_NO_CONFIG       */ {255, 0, 160},    // magenta - 2 blinks + pause
    /* LED_WIFI_CONNECTING */ {0, 80, 255},     // blue   - fast 5 Hz
    /* LED_WIFI_NO_SERVER  */ {255, 60, 0},     // orange - 1 Hz
    /* LED_STREAMING       */ {0, 255, 60},     // green  - brief heartbeat
    /* LED_SERIAL_ONLY     */ {0, 220, 220},    // cyan   - 3 blinks + pause
    /* LED_ERROR           */ {255, 0, 0},      // red    - 10 Hz
};

const char* const kStateNames[] = {
    "booting", "no-config", "wifi-connecting", "wifi-no-server",
    "streaming", "serial-only", "error",
};

LedState requestedState = LED_BOOTING;  // what the app wants shown
LedState activeState    = LED_BOOTING;  // what is actually being blinked
uint8_t  stepIndex      = 0;
uint32_t stepStartedMs  = 0;
uint32_t errorUntilMs   = 0;            // 0 => no error override active

void writeLed(bool on) {
  // ledUpdate() re-asserts the solid state on every pass. digitalWrite() does
  // not care, but an addressable LED costs a blocking ~30 us RMT burst per
  // call, so only touch the hardware when something actually changed.
  static bool     haveLast  = false;
  static bool     lastOn    = false;
  static LedState lastState = LED_BOOTING;
  if (haveLast && on == lastOn && activeState == lastState) return;
  haveLast  = true;
  lastOn    = on;
  lastState = activeState;

#if __has_include(<esp32-hal-rgb-led.h>)
  if (kStatusLedAddressable) {
    const Rgb& c = kColours[activeState];
    const uint16_t s = on ? kStatusLedBrightness : 0;
    const uint8_t r = (uint8_t)((c.r * s) / 255);
    const uint8_t g = (uint8_t)((c.g * s) / 255);
    const uint8_t b = (uint8_t)((c.b * s) / 255);
    // Core 3.x renamed neopixelWrite() to rgbLedWrite() and deprecated the old
    // name; core 2.x only has the old one. Pick whichever this core provides.
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
    rgbLedWrite(kStatusLedPin, r, g, b);
#else
    neopixelWrite(kStatusLedPin, r, g, b);
#endif
    return;
  }
#endif
  digitalWrite(kStatusLedPin, (on == kStatusLedActiveHigh) ? HIGH : LOW);
}

// Restart the pattern for `state` from its first ON phase.
void beginPattern(LedState state) {
  activeState   = state;
  stepIndex     = 0;
  stepStartedMs = millis();
  writeLed(true);  // every pattern (solid or blinking) starts in its ON phase
}

}  // namespace

void ledBegin() {
  if (!kStatusLedAddressable) {
    pinMode(kStatusLedPin, OUTPUT);
  }
  requestedState = LED_BOOTING;
  errorUntilMs   = 0;
  beginPattern(LED_BOOTING);
}

void ledSetState(LedState state) { requestedState = state; }

void ledFlagError(uint32_t ms) {
  uint32_t until = millis() + ms;
  // Extend, never shorten, an error window that is already running.
  if (errorUntilMs == 0 || (int32_t)(until - errorUntilMs) > 0) {
    errorUntilMs = until;
  }
}

void ledUpdate() {
  uint32_t now = millis();

  // The error override wins while its window is open.
  LedState want = requestedState;
  if (errorUntilMs != 0) {
    if ((int32_t)(now - errorUntilMs) >= 0) {
      errorUntilMs = 0;  // window expired
    } else {
      want = LED_ERROR;
    }
  }

  if (want != activeState) {
    beginPattern(want);
    return;
  }

  const Pattern& p = kPatterns[activeState];
  if (p.solid) {
    writeLed(true);
    return;
  }

  // Has the current ON/OFF phase elapsed? Unsigned subtraction here is
  // deliberate: it stays correct across the millis() rollover at ~49.7 days.
  if ((now - stepStartedMs) < p.steps[stepIndex]) return;

  stepStartedMs = now;
  stepIndex     = (uint8_t)((stepIndex + 1) % p.count);
  writeLed((stepIndex % 2) == 0);  // even index = ON phase, odd = OFF phase
}

const char* ledStateName() { return kStateNames[activeState]; }
