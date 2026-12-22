// =============================================================================
//  status_led.h  --  Onboard LED state signalling.
//
//  The board will usually be strapped to a leg with no serial monitor attached,
//  so the LED is the only feedback channel. Keep these codes in sync with the
//  table in firmware/README.md and in the build manual.
//
//  LED: the single ADDRESSABLE RGB LED (WS2812 style) on GPIO16. The board's
//  own silkscreen reads "RGB -[000]-> 16", i.e. the data input is tied to
//  GPIO16 through a 0 ohm link. This board has NO plain blue LED on GPIO2 --
//  it is a third-party clone of the DevKitC-32E, and only genuine Espressif
//  boards have that. Driving it needs neopixelWrite(), not digitalWrite().
//
//  If yours stays dark, set kStatusLedAddressable=false and kStatusLedPin=2
//  in config.h -- nothing else in the firmware depends on this.
//
//  ---------------------------------------------------------------------------
//  BLINK + COLOUR CODE TABLE
//  ---------------------------------------------------------------------------
//  Colour and pattern always agree, so you only need to recognise one of them.
//
//  State              Colour  Pattern                     Meaning
//  -----------------  ------  --------------------------  ---------------------
//  BOOTING            white   solid ON                    powering up, < 1 s
//  NO_CONFIG          magenta 2 fast blinks, 1.5 s pause  no WiFi SSID stored;
//                                                         serial still works
//  WIFI_CONNECTING    blue    continuous fast blink 5 Hz  joining the AP
//  WIFI_NO_SERVER     orange  slow blink (1 Hz)           on WiFi, bridge not
//                                                         reachable / not running
//  STREAMING          green   brief flash every 2 s       connected, data flowing
//  SERIAL_ONLY        cyan    3 fast blinks, 1.5 s pause  transport=serial; radio
//                                                         deliberately off
//  ERROR              red     frantic blink (10 Hz)       sample buffer overran;
//                                                         clears after 3 s
//  ---------------------------------------------------------------------------
// =============================================================================
#pragma once

#include <Arduino.h>

enum LedState : uint8_t {
  LED_BOOTING = 0,
  LED_NO_CONFIG,
  LED_WIFI_CONNECTING,
  LED_WIFI_NO_SERVER,
  LED_STREAMING,
  LED_SERIAL_ONLY,
  LED_ERROR
};

// Configure the LED pin and show LED_BOOTING. Call early in setup().
void ledBegin();

// Set the pattern. Re-setting the state that is already active is a no-op, so
// this is safe to call every loop iteration.
void ledSetState(LedState state);

// Show LED_ERROR for `ms` milliseconds, then fall back to whatever state
// ledSetState() last requested. Used to flag ring-buffer overruns.
void ledFlagError(uint32_t ms);

// Advance the blink pattern. Must be called frequently (every few ms) from the
// transport task. Non-blocking -- it never calls delay().
void ledUpdate();

// Name of the current state, for the serial `status` command.
const char* ledStateName();
