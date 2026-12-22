// =============================================================================
//  sampler.cpp  --  The 100 Hz tick, the ADC reads, and the ring buffer.
//
//  Runs on core 1, by itself, at a priority above the Arduino loopTask. Nothing
//  on the network side can delay it.
// =============================================================================
#include "sampler.h"

#include "settings.h"

// analogReadMilliVolts() arrived in ESP32 Arduino core 2.0.0. We target core
// 3.x, but this guard keeps a 1.0.6 user from getting a wall of errors -- they
// get the clearly-marked, uncalibrated fallback path instead.
#if defined(ESP_ARDUINO_VERSION) && defined(ESP_ARDUINO_VERSION_VAL)
#if ESP_ARDUINO_VERSION >= ESP_ARDUINO_VERSION_VAL(2, 0, 0)
#define HAVE_ANALOG_READ_MILLIVOLTS 1
#endif
#endif

namespace {

// --- ring buffer -------------------------------------------------------------
// Single producer (sampler task, core 1), single consumer (transport task,
// core 0). A portMUX spinlock guards the indices. portENTER_CRITICAL both takes
// the spinlock AND disables interrupts on the calling core, so this is correct
// across both cores. The critical sections below are a 20-byte copy -- a few
// hundred nanoseconds -- so they cannot meaningfully delay anything.
portMUX_TYPE ringMux = portMUX_INITIALIZER_UNLOCKED;
Sample   ring[kRingCapacity];
uint16_t ringHead  = 0;  // next write slot
uint16_t ringTail  = 0;  // next read slot
uint16_t ringCount = 0;

// Diagnostic counters. All three are read and written only inside `ringMux`,
// so they need no `volatile` and no atomics -- the spinlock already gives us
// both mutual exclusion and the memory barrier.
uint32_t statProduced     = 0;
uint32_t statRingDropped  = 0;
uint32_t statTickOverruns = 0;

// Written by the transport task (set_rate), read by the sampler task. A single
// aligned 16-bit value, so a plain volatile read/write is atomic on Xtensa; we
// only need to stop the compiler caching it in a register across the loop.
volatile uint16_t activeRateHz = kDefaultSampleRateHz;
uint32_t seqCounter = 0;  // touched only by the sampler task

// --- tare state --------------------------------------------------------------
// Written by the sampler task, read/cleared by the transport task; the same
// spinlock covers all of it.
portMUX_TYPE tareMux = portMUX_INITIALIZER_UNLOCKED;
bool     tareRequested = false;
bool     tareBusy      = false;
bool     tareReady     = false;
uint32_t tareSum[kChannelCount];
uint32_t tareTicksDone   = 0;
uint32_t tareTicksTarget = 0;
uint16_t tareResult[kChannelCount];

// -----------------------------------------------------------------------------
// Read one channel in millivolts.
// -----------------------------------------------------------------------------
// analogReadMilliVolts() applies the factory eFuse calibration curve. This
// matters a lot: the ESP32's raw ADC is markedly nonlinear, especially below
// ~150 mV and above ~2450 mV, and the error differs from chip to chip. Reading
// in millivolts is also what makes the two boards comparable to each other,
// which is the entire basis of the left/right asymmetry measurement.
inline uint16_t readChannelMv(uint8_t ch) {
#ifdef HAVE_ANALOG_READ_MILLIVOLTS
  uint32_t mv = analogReadMilliVolts(kChannelGpio[ch]);
#else
  // FALLBACK FOR PRE-2.0 CORES ONLY -- uncalibrated, visibly nonlinear.
  // Kept deliberately separate so nobody mistakes it for the real path.
  uint32_t raw = analogRead(kChannelGpio[ch]);
  uint32_t mv  = (raw * (uint32_t)kAdcMaxMv) / 4095UL;
#endif
  // With ADC_11db a healthy reading tops out around 3100-3300 mV. Anything
  // beyond 4000 is nonsense, so clamp rather than wrap the uint16.
  if (mv > 4000) mv = 4000;
  return (uint16_t)mv;
}

// -----------------------------------------------------------------------------
// Push one sample. Called only by the sampler task.
// -----------------------------------------------------------------------------
void ringPush(const Sample& s) {
  portENTER_CRITICAL(&ringMux);
  if (ringCount >= kRingCapacity) {
    // The consumer has fallen more than ~5 seconds behind. Drop the NEWEST
    // sample and count it: keeping the older ones preserves an unbroken run of
    // sequence numbers for whatever the bridge has already begun receiving.
    statRingDropped++;
  } else {
    ring[ringHead] = s;
    ringHead       = (uint16_t)((ringHead + 1) % kRingCapacity);
    ringCount++;
    statProduced++;
  }
  portEXIT_CRITICAL(&ringMux);
}

// -----------------------------------------------------------------------------
// Fold one sample into an in-progress tare average.
// -----------------------------------------------------------------------------
void tareAccumulate(const Sample& s) {
  portENTER_CRITICAL(&tareMux);
  if (tareRequested) {
    // Start a fresh average.
    tareRequested = false;
    tareBusy      = true;
    tareReady     = false;
    tareTicksDone = 0;
    for (uint8_t i = 0; i < kChannelCount; i++) tareSum[i] = 0;
    uint16_t rate = activeRateHz ? activeRateHz : kDefaultSampleRateHz;
    tareTicksTarget = ((uint32_t)kTareDurationMs * rate) / 1000UL;
    if (tareTicksTarget == 0) tareTicksTarget = 1;
  }
  if (tareBusy) {
    for (uint8_t i = 0; i < kChannelCount; i++) tareSum[i] += s.mv[i];
    tareTicksDone++;
    if (tareTicksDone >= tareTicksTarget) {
      for (uint8_t i = 0; i < kChannelCount; i++) {
        tareResult[i] = (uint16_t)(tareSum[i] / tareTicksDone);
      }
      tareBusy  = false;
      tareReady = true;
    }
  }
  portEXIT_CRITICAL(&tareMux);
}

// -----------------------------------------------------------------------------
// Sleep until `deadlineUs`, then return.
// -----------------------------------------------------------------------------
// Two stages: a vTaskDelay for the bulk of the wait (so the core is free for
// other work and the idle task runs), then a short busy-spin for the last
// ~1.5 ms to land on the deadline tightly. FreeRTOS tick granularity is 1 ms,
// which on its own would give us up to 1 ms of jitter per sample -- too much
// when we are trying to time heel-strike to foot-flat transitions.
//
// The micros() counter wraps every ~71.6 minutes. All the arithmetic here is
// unsigned-then-cast-to-signed, which stays correct across that wrap as long as
// the interval is under ~35 minutes. Ours is 10 ms.
inline void waitUntilDeadline(uint32_t deadlineUs) {
  int32_t remainingUs = (int32_t)(deadlineUs - micros());
  int32_t sleepMs     = (remainingUs - 1500) / 1000;
  if (sleepMs > 0) {
    vTaskDelay(pdMS_TO_TICKS(sleepMs));
  } else {
    // Pathologically short period (only reachable at absurd rates). Yield
    // rather than block so we do not overshoot the deadline outright.
    taskYIELD();
  }
  while ((int32_t)(deadlineUs - micros()) > 0) {
    // Busy-wait, <= ~2.5 ms. We already gave the core away above.
  }
}

// -----------------------------------------------------------------------------
// The sampler task itself.
// -----------------------------------------------------------------------------
void samplerTask(void* /*arg*/) {
  uint16_t rate     = activeRateHz;
  uint32_t periodUs = 1000000UL / rate;
  uint32_t deadline = micros();

  for (;;) {
    // Pick up a `set_rate` without ever stopping.
    if (activeRateHz != rate) {
      rate     = activeRateHz;
      periodUs = 1000000UL / rate;
      deadline = micros();
    }
    deadline += periodUs;

    // --- read all six channels back-to-back -------------------------------
    // PROTOCOL section 4: "All 6 channels read as close together as possible
    // within one tick." Nothing goes between these reads -- no logging, no
    // yielding, no buffer work. The whole burst takes roughly 0.5 ms.
    Sample s;
    s.t_ms = millis();
    for (uint8_t i = 0; i < kChannelCount; i++) {
      s.mv[i] = readChannelMv(i);
    }
    s.seq = seqCounter++;

    ringPush(s);
    tareAccumulate(s);

    // Did we blow the deadline by more than a whole period? Then resync
    // instead of firing a catch-up burst, which would corrupt the timebase.
    if ((int32_t)(micros() - deadline) > (int32_t)periodUs) {
      portENTER_CRITICAL(&ringMux);
      statTickOverruns++;
      portEXIT_CRITICAL(&ringMux);
      deadline = micros() + periodUs;
    }

    waitUntilDeadline(deadline);
  }
}

}  // namespace

void samplerBegin() {
  // 12-bit conversions, 0..4095 (PROTOCOL section 3).
  analogReadResolution(kAdcBits);

  for (uint8_t i = 0; i < kChannelCount; i++) {
    // ADC_11db gives the full ~0..3.3 V input range, which is what our 3V3-fed
    // divider needs. On core 3.x this enum is an alias for the 12 dB setting
    // the IDF5 driver actually programs -- same hardware behaviour, and the
    // name is kept for source compatibility.
    //
    // Every pin here is ADC1. Do not add an ADC2 pin: WiFi owns ADC2.
    analogSetPinAttenuation(kChannelGpio[i], ADC_11db);
  }

  activeRateHz = g_settings.rateHz;
  if (activeRateHz < kMinSampleRateHz || activeRateHz > kMaxSampleRateHz) {
    activeRateHz = kDefaultSampleRateHz;
  }

  xTaskCreatePinnedToCore(samplerTask,          // entry point
                          "sampler",            // name (shows in task dumps)
                          kSamplerStackBytes,   // stack, in BYTES on ESP32
                          nullptr,              // no parameter
                          kSamplerPriority,     // above loopTask
                          nullptr,              // we never need the handle
                          kSamplerCore);        // core 1, away from WiFi
}

void samplerSetRate(uint16_t hz) {
  if (hz < kMinSampleRateHz) hz = kMinSampleRateHz;
  if (hz > kMaxSampleRateHz) hz = kMaxSampleRateHz;
  activeRateHz = hz;
}

uint16_t samplerGetRate() { return activeRateHz; }

bool samplerPop(Sample* out) {
  bool ok = false;
  portENTER_CRITICAL(&ringMux);
  if (ringCount > 0) {
    *out     = ring[ringTail];
    ringTail = (uint16_t)((ringTail + 1) % kRingCapacity);
    ringCount--;
    ok = true;
  }
  portEXIT_CRITICAL(&ringMux);
  return ok;
}

uint16_t samplerPending() {
  portENTER_CRITICAL(&ringMux);
  uint16_t n = ringCount;
  portEXIT_CRITICAL(&ringMux);
  return n;
}

SamplerStats samplerGetStats() {
  SamplerStats st;
  portENTER_CRITICAL(&ringMux);
  st.produced     = statProduced;
  st.ringDropped  = statRingDropped;
  st.tickOverruns = statTickOverruns;
  portEXIT_CRITICAL(&ringMux);
  return st;
}

void samplerRequestTare() {
  portENTER_CRITICAL(&tareMux);
  tareRequested = true;
  portEXIT_CRITICAL(&tareMux);
}

bool samplerTareInProgress() {
  portENTER_CRITICAL(&tareMux);
  bool busy = tareBusy || tareRequested;
  portEXIT_CRITICAL(&tareMux);
  return busy;
}

bool samplerTareReady() {
  portENTER_CRITICAL(&tareMux);
  bool ready = tareReady;
  portEXIT_CRITICAL(&tareMux);
  return ready;
}

bool samplerTakeTareResult(uint16_t* out) {
  bool ok = false;
  portENTER_CRITICAL(&tareMux);
  if (tareReady) {
    for (uint8_t i = 0; i < kChannelCount; i++) out[i] = tareResult[i];
    tareReady = false;
    ok        = true;
  }
  portEXIT_CRITICAL(&tareMux);
  return ok;
}
