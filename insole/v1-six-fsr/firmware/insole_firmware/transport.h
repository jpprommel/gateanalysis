// =============================================================================
//  transport.h  --  Where samples go: WebSocket (primary) and/or USB serial.
//
//  PROTOCOL.md section 1: "Both ESP32s are WebSocket clients. The laptop runs
//  ONE server." That single server is what puts both feet on one clock, which
//  is what makes left/right asymmetry measurements meaningful.
//
//  Everything in this file runs on the transport task, pinned to core 0 next to
//  the WiFi stack. The sampler is on core 1 and is never blocked by any of it.
//
//  This task is ALSO the only task permitted to write NVS or mutate g_settings,
//  which is why the serial console is polled from here too. One writer, no
//  locks needed on the settings struct.
// =============================================================================
#pragma once

#include <Arduino.h>
#include "config.h"

struct TransportStats {
  uint32_t framesSent;      // `data` frames pushed to the bridge
  uint32_t wsReconnects;    // successful WebSocket connects since boot
  uint32_t wsNotSent;       // samples discarded because the bridge was down
  uint32_t serialDropped;   // CSV lines skipped because the USB host stalled
};

// Bring up serial streaming state and start the transport task on core 0.
// Call from setup(), after settingsLoad() and samplerBegin().
void transportBegin();

// Re-evaluate WiFi and the WebSocket target after a settings change
// (new SSID, new bridge host/port/path, new transport mode). Safe to call from
// the transport task; that is the only place commands are handled.
void transportApplyConfigChange();

// Queue a `hello` frame. Sent automatically on every WebSocket connect, and
// again after set_foot / set_rate / tare so the bridge always has current
// metadata. Harmless when disconnected -- it is simply skipped.
void transportRequestHello();

// Turn the CSV firehose on the USB port on or off (serial `stream` command).
// Independent of the transport mode: this just silences the output so you can
// read status text in the Serial Monitor.
void transportSetSerialStream(bool on);
bool transportSerialStreamEnabled();

// Print the PROTOCOL section 5.5 `#` header block to serial immediately.
void transportPrintSerialHeader();

// True when the WebSocket is up and frames are actually flowing.
bool transportWsConnected();

// True when the station interface has an IP.
bool transportWifiConnected();

// Dotted-quad IP, or "0.0.0.0" when not associated.
String transportLocalIp();

TransportStats transportGetStats();

// Print a line to serial prefixed with "# ". ALWAYS use this for human-readable
// output: PROTOCOL section 5.5 defines `#` lines as comments, so logging this
// way can never corrupt a host that is parsing the CSV stream.
void transportLog(const char* fmt, ...);
