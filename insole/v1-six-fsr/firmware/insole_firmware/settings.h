// =============================================================================
//  settings.h  --  Persistent configuration stored in NVS (ESP32 Preferences).
//
//  WHY THIS EXISTS: both insole boards run the IDENTICAL binary. The only thing
//  that makes board #1 "left" and board #2 "right" is a string in NVS. Same for
//  WiFi credentials and the bridge address -- nothing is hardcoded, so you never
//  have to edit and re-flash per board.
//
//  Everything here survives a reboot and survives re-flashing the sketch
//  (NVS lives in its own flash partition). "Erase All Flash Before Sketch
//  Upload" in the Arduino IDE WILL wipe it -- keep that setting DISABLED.
//
//  THREADING RULE: these functions are only ever called from the transport task
//  (core 0) and from setup() before the tasks start. NVS writes can block for
//  tens of milliseconds, which is exactly why they must never happen on the
//  sampler task.
// =============================================================================
#pragma once

#include <Arduino.h>
#include "config.h"

// Which transport(s) are active. Serial always works and needs no network.
enum TransportMode : uint8_t {
  TRANSPORT_SERIAL = 0,  // CSV over USB only -- WiFi radio stays off
  TRANSPORT_WIFI   = 1,  // WebSocket only -- no CSV flood on the monitor
  TRANSPORT_BOTH   = 2   // WebSocket + CSV (default; handy for debugging)
};

struct Settings {
  char     foot[8];       // "left" or "right" -- PROTOCOL section 5.1
  char     ssid[33];      // 32 chars max per 802.11 + NUL
  char     pass[65];      // 64 chars max for WPA2 passphrase + NUL
  char     host[64];      // bridge hostname or IPv4 literal
  uint16_t port;          // bridge TCP port
  char     path[48];      // WebSocket resource path, e.g. "/ws"
  uint8_t  transport;     // TransportMode
  uint16_t rateHz;        // sample rate; contract says 100
  uint16_t tareMv[kChannelCount];  // per-channel unloaded zero, millivolts
};

// The single live copy. Read freely; only mutate via the save* helpers below.
extern Settings g_settings;

// Load everything from NVS, filling in defaults for anything never written.
// Call once from setup() before any task starts.
void settingsLoad();

// Individual savers. Each writes ONLY the key it names, so we are not rewriting
// the WiFi password every time someone runs `tare`. Flash has finite erase
// cycles; this matters.
bool settingsSaveFoot(const char* foot);
bool settingsSaveSsid(const char* ssid);
bool settingsSavePassword(const char* pass);
bool settingsSaveHost(const char* host);
bool settingsSavePort(uint16_t port);
bool settingsSavePath(const char* path);
bool settingsSaveTransport(uint8_t mode);
bool settingsSaveRate(uint16_t hz);
bool settingsSaveTare(const uint16_t* tareMv);

// Wipe the whole namespace and restore defaults in RAM. Used by `factoryreset`.
bool settingsFactoryReset();

// True when an SSID has been stored. When false we never bring up the radio --
// that is what makes the board usable on a bench with no network at all.
bool settingsHasWifi();

// "AA:BB:CC:DD:EE:FF" -- read straight from eFuse, so this is valid even when
// the WiFi radio has never been started.
const char* settingsMacString();

// Human-readable name for a TransportMode value.
const char* settingsTransportName(uint8_t mode);

// Parse "serial" / "wifi" / "both" into a TransportMode. Returns false if the
// text matches none of them.
bool settingsParseTransport(const char* text, uint8_t* out);
