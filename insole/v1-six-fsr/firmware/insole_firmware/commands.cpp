// =============================================================================
//  commands.cpp  --  WebSocket JSON commands + the serial text console.
// =============================================================================
#include "commands.h"

#include <ArduinoJson.h>
#include <stdlib.h>
#include <string.h>

#include "config.h"
#include "sampler.h"
#include "settings.h"
#include "status_led.h"
#include "transport.h"

namespace {

// Serial line assembly. 160 chars is comfortably more than
// "set pass <64-char WPA2 passphrase>".
char     lineBuf[160];
uint8_t  lineLen = 0;

// Strip trailing whitespace. NOTE: this means a WiFi password with trailing
// spaces cannot be entered from the console -- serial monitors add stray
// whitespace far more often than passwords end in a space, so this is the
// right trade. Leading/embedded spaces are preserved.
void rtrim(char* s) {
  size_t n = strlen(s);
  while (n > 0 && (s[n - 1] == ' ' || s[n - 1] == '\t' || s[n - 1] == '\r' ||
                   s[n - 1] == '\n')) {
    s[--n] = '\0';
  }
}

// Skip leading whitespace.
char* ltrim(char* s) {
  while (*s == ' ' || *s == '\t') s++;
  return s;
}

// Split off the first whitespace-delimited token. Returns the token and leaves
// `*rest` pointing at everything after it (already left-trimmed).
char* nextToken(char* s, char** rest) {
  s = ltrim(s);
  char* p = s;
  while (*p && *p != ' ' && *p != '\t') p++;
  if (*p) {
    *p   = '\0';
    *rest = ltrim(p + 1);
  } else {
    *rest = p;  // empty string
  }
  return s;
}

// --- shared command implementations (reached from both surfaces) ------------

void applySetFoot(const char* foot) {
  if (foot == nullptr ||
      (strcmp(foot, "left") != 0 && strcmp(foot, "right") != 0)) {
    transportLog("ERROR: foot must be exactly 'left' or 'right'");
    return;
  }
  // Skip the flash write when nothing actually changes. The bridge is free to
  // re-send set_foot on every reconnect, and flash has finite erase cycles.
  if (strcmp(foot, g_settings.foot) == 0) {
    transportLog("foot already = %s (no write)", g_settings.foot);
    transportRequestHello();
    return;
  }
  if (settingsSaveFoot(foot)) {
    transportLog("foot = %s (saved to NVS)", g_settings.foot);
    transportPrintSerialHeader();
    transportRequestHello();
  } else {
    transportLog("ERROR: could not save foot to NVS");
  }
}

void applySetRate(long hz) {
  if (hz < kMinSampleRateHz || hz > kMaxSampleRateHz) {
    transportLog("ERROR: rate must be %u..%u Hz", (unsigned)kMinSampleRateHz,
                 (unsigned)kMaxSampleRateHz);
    return;
  }
  samplerSetRate((uint16_t)hz);
  if ((uint16_t)hz == g_settings.rateHz) {
    transportLog("rate already = %u Hz (no write)", (unsigned)hz);
    transportRequestHello();
    return;
  }
  settingsSaveRate((uint16_t)hz);
  transportLog("rate = %u Hz (saved to NVS)", (unsigned)hz);
  if (hz != kDefaultSampleRateHz) {
    transportLog("NOTE: PROTOCOL.md fixes the rate at %u Hz; the bridge may "
                 "expect that.", (unsigned)kDefaultSampleRateHz);
  }
  transportPrintSerialHeader();
  transportRequestHello();
}

void applyTare() {
  transportLog("tare: averaging %u ms of UNLOADED readings -- keep all weight "
               "off the insole now", (unsigned)kTareDurationMs);
  samplerRequestTare();
  // transport.cpp picks up the result, writes NVS, and re-sends `hello`.
}

// --- serial console ---------------------------------------------------------

void handleSerialLine(char* line) {
  rtrim(line);
  char* rest = nullptr;
  char* cmd  = nextToken(line, &rest);
  if (*cmd == '\0') return;  // blank line

  if (strcmp(cmd, "help") == 0 || strcmp(cmd, "?") == 0) {
    commandsPrintHelp();

  } else if (strcmp(cmd, "status") == 0) {
    commandsPrintStatus();

  } else if (strcmp(cmd, "header") == 0) {
    // Re-emit the PROTOCOL section 5.5 `#` header block on demand, so a host
    // tool that attached mid-stream can learn foot/rate/channels immediately
    // instead of waiting for the periodic repeat.
    transportPrintSerialHeader();

  } else if (strcmp(cmd, "tare") == 0) {
    applyTare();

  } else if (strcmp(cmd, "stream") == 0) {
    if (strcmp(rest, "on") == 0) {
      transportSetSerialStream(true);
      transportLog("serial stream ON");
    } else if (strcmp(rest, "off") == 0) {
      transportLog("serial stream OFF ('stream on' to resume)");
      transportSetSerialStream(false);
    } else {
      transportLog("usage: stream on|off");
    }

  } else if (strcmp(cmd, "reboot") == 0) {
    transportLog("rebooting...");
    Serial.flush();
    delay(100);  // only blocking delay in the firmware; we are about to reset
    ESP.restart();

  } else if (strcmp(cmd, "factoryreset") == 0) {
    transportLog("erasing all stored settings...");
    settingsFactoryReset();
    transportLog("done. rebooting.");
    Serial.flush();
    delay(100);
    ESP.restart();

  } else if (strcmp(cmd, "set") == 0) {
    char* valueRest = nullptr;
    char* key       = nextToken(rest, &valueRest);

    if (strcmp(key, "foot") == 0) {
      applySetFoot(valueRest);

    } else if (strcmp(key, "ssid") == 0) {
      if (settingsSaveSsid(valueRest)) {
        transportLog("ssid = \"%s\" (saved)", g_settings.ssid);
        transportApplyConfigChange();
      } else {
        transportLog("ERROR: could not save ssid");
      }

    } else if (strcmp(key, "pass") == 0) {
      if (settingsSavePassword(valueRest)) {
        transportLog("password saved (%u chars)",
                     (unsigned)strlen(g_settings.pass));
        transportApplyConfigChange();
      } else {
        transportLog("ERROR: could not save password");
      }

    } else if (strcmp(key, "host") == 0) {
      if (settingsSaveHost(valueRest)) {
        transportLog("bridge host = %s (saved)", g_settings.host);
        transportApplyConfigChange();
      } else {
        transportLog("usage: set host <ip-or-hostname>");
      }

    } else if (strcmp(key, "port") == 0) {
      long p = atol(valueRest);
      if (p > 0 && p <= 65535 && settingsSavePort((uint16_t)p)) {
        transportLog("bridge port = %u (saved)", (unsigned)g_settings.port);
        transportApplyConfigChange();
      } else {
        transportLog("usage: set port <1..65535>");
      }

    } else if (strcmp(key, "path") == 0) {
      if (settingsSavePath(valueRest)) {
        transportLog("bridge path = %s (saved)", g_settings.path);
        transportApplyConfigChange();
      } else {
        transportLog("usage: set path </something>  (must start with '/')");
      }

    } else if (strcmp(key, "transport") == 0) {
      uint8_t mode;
      if (settingsParseTransport(valueRest, &mode) &&
          settingsSaveTransport(mode)) {
        transportLog("transport = %s (saved)",
                     settingsTransportName(g_settings.transport));
        transportApplyConfigChange();
      } else {
        transportLog("usage: set transport serial|wifi|both");
      }

    } else if (strcmp(key, "rate") == 0) {
      applySetRate(atol(valueRest));

    } else {
      transportLog("unknown setting '%s' -- type 'help'", key);
    }

  } else {
    transportLog("unknown command '%s' -- type 'help'", cmd);
  }
}

}  // namespace

// =============================================================================
// Public API
// =============================================================================

void commandsHandleJson(const char* payload, size_t len) {
  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, payload, len);
  if (err) {
    transportLog("bad JSON from bridge: %s", err.c_str());
    return;
  }

  const char* type = doc["type"] | "";

  // PROTOCOL section 5.3: {"type":"set_foot","foot":"right"}
  if (strcmp(type, "set_foot") == 0) {
    applySetFoot(doc["foot"] | "");

  // PROTOCOL section 5.3: {"type":"tare"}
  } else if (strcmp(type, "tare") == 0) {
    applyTare();

  // PROTOCOL section 5.3: {"type":"set_rate","hz":100}
  } else if (strcmp(type, "set_rate") == 0) {
    applySetRate(doc["hz"] | 0L);

  } else {
    transportLog("ignoring unknown command type '%s'", type);
  }
}

void commandsPollSerial() {
  while (Serial.available() > 0) {
    int c = Serial.read();
    if (c < 0) break;

    if (c == '\n' || c == '\r') {
      if (lineLen > 0) {
        lineBuf[lineLen] = '\0';
        lineLen          = 0;
        handleSerialLine(lineBuf);
      }
    } else if (lineLen < sizeof(lineBuf) - 1) {
      lineBuf[lineLen++] = (char)c;
    } else {
      // Overlong line: discard it rather than execute a truncated command.
      lineLen = 0;
      transportLog("ERROR: command too long, ignored");
    }
  }
}

void commandsPrintHelp() {
  // Every line is a `#` comment so pasting this into a log never breaks a
  // CSV parser.
  Serial.println("#");
  Serial.println("# ---- insole firmware " FW_VERSION " : serial commands ----");
  Serial.println("#  help                      this list");
  Serial.println("#  status                    show config, live counters, LED state");
  Serial.println("#  header                    re-print the '# foot=... ' header block");
  Serial.println("#  stream on|off             start/stop the CSV firehose");
  Serial.println("#  tare                      average 1 s unloaded -> NVS zero offset");
  Serial.println("#");
  Serial.println("#  set foot left|right       WHICH FOOT THIS BOARD IS");
  Serial.println("#  set ssid <name>           WiFi network name");
  Serial.println("#  set pass <password>       WiFi password (blank = open network)");
  Serial.println("#  set host <ip>             laptop bridge address, e.g. 192.168.1.100");
  Serial.println("#  set port <n>              bridge port (default 8765)");
  Serial.println("#  set path </ws>            bridge WebSocket path (default /ws)");
  Serial.println("#  set transport serial|wifi|both");
  Serial.println("#  set rate <hz>             sample rate; PROTOCOL fixes this at 100");
  Serial.println("#");
  Serial.println("#  reboot                    restart the board");
  Serial.println("#  factoryreset              erase ALL stored settings");
  Serial.println("#");
  Serial.println("# Everything 'set' is written to NVS immediately and survives reboot.");
  Serial.println("# First-run minimum for bench testing: nothing at all -- CSV is already");
  Serial.println("# streaming. For WiFi: set ssid / set pass / set host / set foot.");
  Serial.println("#");
}

void commandsPrintStatus() {
  SamplerStats  ss = samplerGetStats();
  TransportStats ts = transportGetStats();

  Serial.println("#");
  Serial.printf("# fw=%s  foot=%s  mac=%s\n", FW_VERSION, g_settings.foot,
                settingsMacString());
  Serial.printf("# rate=%u Hz  adc_bits=%u  channels=%s,%s,%s,%s,%s,%s\n",
                (unsigned)samplerGetRate(), kAdcBits, kChannelNames[0],
                kChannelNames[1], kChannelNames[2], kChannelNames[3],
                kChannelNames[4], kChannelNames[5]);
  Serial.printf("# gpio=%u,%u,%u,%u,%u,%u  (all ADC1 -- ADC2 is unusable with WiFi on)\n",
                kChannelGpio[0], kChannelGpio[1], kChannelGpio[2],
                kChannelGpio[3], kChannelGpio[4], kChannelGpio[5]);
  Serial.printf("# transport=%s  serial_stream=%s  led=%s\n",
                settingsTransportName(g_settings.transport),
                transportSerialStreamEnabled() ? "on" : "off", ledStateName());
  Serial.printf("# ssid=\"%s\"  pass=%s  bridge=%s:%u%s\n", g_settings.ssid,
                g_settings.pass[0] ? "<set>" : "<empty>", g_settings.host,
                (unsigned)g_settings.port, g_settings.path);
  Serial.printf("# wifi=%s  ip=%s  ws=%s  ws_connects=%lu\n",
                transportWifiConnected() ? "connected" : "down",
                transportLocalIp().c_str(),
                transportWsConnected() ? "connected" : "down",
                (unsigned long)ts.wsReconnects);
  Serial.printf("# tare_mv=%u,%u,%u,%u,%u,%u  (REPORTED ONLY -- transmitted mV are raw)\n",
                g_settings.tareMv[0], g_settings.tareMv[1], g_settings.tareMv[2],
                g_settings.tareMv[3], g_settings.tareMv[4], g_settings.tareMv[5]);
  Serial.printf("# samples=%lu  ring_dropped=%lu  tick_overruns=%lu  pending=%u\n",
                (unsigned long)ss.produced, (unsigned long)ss.ringDropped,
                (unsigned long)ss.tickOverruns, (unsigned)samplerPending());
  Serial.printf("# ws_frames=%lu  ws_not_sent=%lu  serial_dropped=%lu\n",
                (unsigned long)ts.framesSent, (unsigned long)ts.wsNotSent,
                (unsigned long)ts.serialDropped);
  Serial.printf("# uptime=%lu s  free_heap=%lu bytes\n",
                (unsigned long)(millis() / 1000UL),
                (unsigned long)ESP.getFreeHeap());
  if (samplerTareInProgress()) Serial.println("# tare in progress...");
  Serial.println("#");
}
