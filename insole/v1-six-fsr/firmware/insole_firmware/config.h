// =============================================================================
//  config.h  --  Compile-time constants for the plantar-pressure insole.
//
//  Everything in here is fixed by PROTOCOL.md (the shared interface contract).
//  Values a USER may change at runtime (WiFi, foot, bridge address, tare) live
//  in settings.h / NVS instead -- they are NOT here, on purpose, so that both
//  boards can run the exact same binary.
// =============================================================================
#pragma once

#include <Arduino.h>

// -----------------------------------------------------------------------------
// Firmware identity
// -----------------------------------------------------------------------------
// Reported in the `hello` frame and the serial `#` header line.
#define FW_VERSION "1.0.0"

// -----------------------------------------------------------------------------
// Channel map -- PROTOCOL.md section 2. FIXED. DO NOT DEVIATE.
// -----------------------------------------------------------------------------
//  Ch | Label    | Anatomy                  | GPIO  | Printed on board | Wire
//  ---+----------+--------------------------+-------+------------------+-------
//   0 | hallux   | Big toe pad              | 36    | 36               | White
//   1 | met1     | 1st metatarsal head      | 39    | 39               | Yellow
//   2 | met23    | 2nd-3rd metatarsal heads | 34    | 34               | Green
//   3 | met5     | 5th metatarsal head      | 35    | 35               | Blue
//   4 | midfoot  | Midfoot / lateral arch   | 32    | 32               | Purple
//   5 | heel     | Heel centre (calcaneus)  | 33    | 33               | Grey
//
//  NOTE ON SILKSCREEN LABELS: this board prints RAW GPIO NUMBERS on every pad.
//  There is no Arduino-style A0..A5 or D34 labelling, and -- unlike some other
//  DevKitC revisions -- GPIO36 and GPIO39 are NOT printed "VP"/"VN" here. They
//  are printed plainly as "36" and "39". Any tutorial or diagram showing "A0"
//  or "VP"/"VN" is for a DIFFERENT board -- ignore its pin names.
//
//  All six sensor pins are SIX CONSECUTIVE PINS, 3rd through 8th down the left
//  column, holding the board with the antenna UP and the USB-C socket DOWN.
//
//  *** HARD CONSTRAINT: ADC2 IS UNUSABLE WHILE WIFI IS ACTIVE. ***
//  The ESP32 shares ADC2 hardware with the WiFi radio; analogRead() on an ADC2
//  pin returns garbage (or blocks) once WiFi is up. ALL SIX channels below are
//  therefore on ADC1. ADC1 on this module exposes exactly these six usable
//  pins, so there are NO spare analog channels. Do not add a 7th sensor here
//  without moving to an external ADC (e.g. ADS1115 over I2C).
//
//  ADC1 pins on ESP32-WROOM-32E:  GPIO32,33,34,35,36,37*,38*,39
//  (*37 and 38 are not bonded out on this module.)
//  ADC2 pins -- FORBIDDEN HERE:   GPIO0,2,4,12,13,14,15,25,26,27
//
//  GPIO34/35/36/39 are INPUT-ONLY and have NO internal pull-up or pull-down.
//  That is fine for us -- the external 10 kOhm resistor is what defines the
//  divider -- but it also means a DISCONNECTED input floats, which is the
//  classic cause of a channel that reads pinned high and never changes.
// -----------------------------------------------------------------------------

static const uint8_t kChannelCount = 6;

// Channel order is ALWAYS [hallux, met1, met23, met5, midfoot, heel].
// Defined in config.cpp so there is exactly one copy in flash.
extern const uint8_t     kChannelGpio[kChannelCount];
extern const char* const kChannelNames[kChannelCount];

// -----------------------------------------------------------------------------
// Analog front end -- PROTOCOL.md section 3
// -----------------------------------------------------------------------------
//   3V3 ---- FSR ----+---- 10 kOhm ---- GND
//                    |
//                    +---- GPIO (analog in)
//
// More force -> FSR resistance drops -> midpoint voltage RISES -> reading rises.
// This polarity is fixed by the contract; firmware must NOT invert it.
static const uint8_t  kAdcBits       = 12;    // 0..4095
static const uint16_t kAdcMaxMv      = 3300;  // ADC_11db => roughly 0..3.3 V

// -----------------------------------------------------------------------------
// Sampling -- PROTOCOL.md section 4
// -----------------------------------------------------------------------------
static const uint16_t kDefaultSampleRateHz = 100;   // contract-mandated rate
static const uint16_t kMinSampleRateHz     = 1;
static const uint16_t kMaxSampleRateHz     = 200;   // 6 ADC reads fit in ~0.7 ms

// Ring buffer between the sampler task (core 1) and the transport task (core 0).
// 512 samples at 100 Hz = ~5 seconds of slack, which comfortably covers a WiFi
// reconnect, an NVS write, or a stalled serial host.
static const uint16_t kRingCapacity = 512;

// Tare averages this many milliseconds of unloaded samples (PROTOCOL section 6).
static const uint16_t kTareDurationMs = 1000;

// -----------------------------------------------------------------------------
// Transport -- PROTOCOL.md sections 4 and 5
// -----------------------------------------------------------------------------
static const uint16_t kBatchIntervalMs   = 50;    // one `data` frame per ~50 ms
static const uint8_t  kMaxSamplesPerFrame = 32;   // bounds JSON size; normally 5
static const uint16_t kTxJsonBufferSize   = 4096; // >= 32 samples of `data` JSON

static const uint32_t kSerialBaud         = 115200;  // contract section 5.5
static const uint16_t kSerialTxBufferSize = 2048;

// Serial `#` header is re-emitted this often so a Serial Monitor attached late
// still learns the foot / rate / channel order. Lines starting `#` are comments
// per PROTOCOL section 5.5, so this is safe for parsers.
static const uint32_t kSerialHeaderIntervalMs = 10000;

// WebSocket reconnect behaviour (this thing is strapped to a leg -- it has to
// recover on its own, without a reboot).
static const uint16_t kWsReconnectIntervalMs = 2000;
static const uint16_t kWsPingIntervalMs      = 15000;
static const uint16_t kWsPongTimeoutMs       = 3000;
static const uint8_t  kWsMissedPongLimit     = 2;

// WiFi association retry backoff: 1s, 2s, 4s, 8s, 16s, then capped at 30s.
static const uint32_t kWifiBackoffStartMs = 1000;
static const uint32_t kWifiBackoffMaxMs   = 30000;
static const uint32_t kWifiAttemptTimeoutMs = 12000;

// -----------------------------------------------------------------------------
// Status LED -- see status_led.h for the blink + colour table
// -----------------------------------------------------------------------------
// This board does NOT have a plain blue LED on GPIO2. It carries a single
// ADDRESSABLE RGB LED (WS2812 style). The silkscreen beside it reads
//
//     RGB  -[000]->  16
//
// i.e. the LED's data input is tied to GPIO16 through a 0 ohm link. This was
// read directly from a photograph of the board, not from a datasheet, because
// the board is a third-party clone of the Espressif DevKitC-32E -- genuine
// Espressif boards do have the plain blue GPIO2 LED, which is why so much
// online advice says otherwise.
//
// GPIO16 is not one of the six sensor pins, so there is no conflict. An
// addressable LED needs neopixelWrite(), never digitalWrite().
//
// If your LED stays dark, set kStatusLedAddressable=false and kStatusLedPin=2;
// nothing else in the firmware depends on this.
static const uint8_t kStatusLedPin         = 16;
static const bool    kStatusLedAddressable = true;
static const uint8_t kStatusLedBrightness  = 40;    // 0-255. These LEDs are harsh.
static const bool    kStatusLedActiveHigh  = true;  // plain-LED fallback only

// -----------------------------------------------------------------------------
// FreeRTOS task layout
// -----------------------------------------------------------------------------
// Core 0 (PRO_CPU) already hosts the WiFi/LWIP stack, so all network and flash
// work goes there. Core 1 (APP_CPU) is reserved for the sampler so that network
// activity can never starve or jitter the 100 Hz tick.
static const BaseType_t kSamplerCore     = 1;
static const BaseType_t kTransportCore   = 0;
static const UBaseType_t kSamplerPriority   = 5;  // above Arduino loopTask (1)
static const UBaseType_t kTransportPriority = 3;
static const uint32_t kSamplerStackBytes   = 4096;
static const uint32_t kTransportStackBytes = 12288;  // JSON + TLS-free WS + NVS
