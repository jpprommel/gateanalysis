// =============================================================================
//  sampler.h  --  100 Hz six-channel ADC sampler, plus the ring buffer that
//                 hands samples to the transport task.
//
//  DESIGN (PROTOCOL.md section 4):
//    * One FreeRTOS task, pinned to core 1, does nothing but read the ADC.
//    * The WiFi/LWIP stack and all our network code live on core 0.
//    * A ring buffer sits between them. Network stalls therefore cost us buffer
//      space, never sample timing -- which is the whole point, because jittery
//      samples would corrupt the gait timing this device exists to measure.
//
//  WHY NOT A HARDWARE TIMER: the ESP32 Arduino timer API changed incompatibly
//  between core 2.x and core 3.x (timerBegin/timerAttachInterrupt/timerAlarm
//  all have different signatures). A dedicated task with a micros()-based
//  deadline scheduler is just as precise for 100 Hz, is identical on both
//  cores, and can call analogReadMilliVolts() directly -- which an ISR must
//  not do, because that function takes a lock and touches the calibration
//  driver. So: no hardware timer. See README "Core version".
// =============================================================================
#pragma once

#include <Arduino.h>
#include "config.h"

// One tick's worth of data. 20 bytes.
struct Sample {
  uint32_t seq;                  // monotonic, resets only on reboot
  uint32_t t_ms;                 // millis() at the moment of the tick
  uint16_t mv[kChannelCount];    // millivolts, channel order from PROTOCOL s.2
};

// Counters the transport task reports over serial and in `status`.
struct SamplerStats {
  uint32_t produced;      // samples pushed into the ring
  uint32_t ringDropped;   // samples LOST because the ring was full (bad!)
  uint32_t tickOverruns;  // ticks where we missed the deadline badly
};

// Configure ADC1 for all six channels and start the sampler task on core 1.
// Call once from setup(), after settingsLoad().
void samplerBegin();

// Change the tick rate at runtime (PROTOCOL section 5.3 `set_rate`).
// Clamped to [kMinSampleRateHz, kMaxSampleRateHz]. Takes effect on the next
// tick; the sampler never stops.
void samplerSetRate(uint16_t hz);

// Current effective rate.
uint16_t samplerGetRate();

// Pop the oldest sample. Returns false when the ring is empty.
// ONE consumer only -- the transport task.
bool samplerPop(Sample* out);

// How many samples are waiting.
uint16_t samplerPending();

// Snapshot of the counters.
SamplerStats samplerGetStats();

// --- Tare (PROTOCOL.md section 6, stage 1) ----------------------------------
//
// Ask the sampler to average kTareDurationMs of UNLOADED readings per channel.
// Non-blocking: sampling and streaming carry on normally throughout. Poll
// samplerTareReady() and then samplerTakeTareResult() from the transport task,
// which is the only task allowed to write NVS.
void samplerRequestTare();

// True while a tare average is being accumulated.
bool samplerTareInProgress();

// True once a result is waiting to be collected.
bool samplerTareReady();

// Copy out the finished tare and clear the ready flag. Returns false if no
// result was pending. `out` must have room for kChannelCount values.
bool samplerTakeTareResult(uint16_t* out);
