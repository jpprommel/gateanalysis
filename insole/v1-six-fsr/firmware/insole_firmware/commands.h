// =============================================================================
//  commands.h  --  The two command surfaces.
//
//  1. JSON over the WebSocket, from the bridge (PROTOCOL.md section 5.3):
//         {"type":"set_foot","foot":"right"}
//         {"type":"tare"}
//         {"type":"set_rate","hz":100}
//
//  2. Plain text over USB serial, typed by a human. Same capabilities plus
//     provisioning, so the board can be fully configured with nothing but the
//     Arduino Serial Monitor -- no dashboard, no WiFi, no re-flashing.
//
//  Both surfaces are serviced from the transport task, which is the only task
//  that writes NVS or mutates g_settings. That single-writer rule is what lets
//  the settings struct go unlocked.
// =============================================================================
#pragma once

#include <Arduino.h>
#include <stddef.h>

// Parse and act on one JSON command from the bridge. `payload` need not be
// NUL-terminated; `len` is authoritative.
void commandsHandleJson(const char* payload, size_t len);

// Read any pending serial input and execute completed lines. Non-blocking.
void commandsPollSerial();

// Print the serial command reference (the `help` command).
void commandsPrintHelp();

// Print the current configuration and live counters (the `status` command).
void commandsPrintStatus();
