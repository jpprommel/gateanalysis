// =============================================================================
//  settings.cpp  --  NVS-backed configuration.
//
//  Uses the ESP32 Arduino `Preferences` library, which ships WITH the core --
//  there is nothing to install for this file.
//
//  NVS key names are limited to 15 characters; every key below respects that.
// =============================================================================
#include "settings.h"

#include <Preferences.h>
#include <string.h>

// esp_read_mac() lives in esp_mac.h on IDF 4.4+ (core 2.0.x) and IDF 5.x
// (core 3.x). The __has_include guard keeps this compiling on either.
#if __has_include("esp_mac.h")
#include "esp_mac.h"
#else
#include "esp_system.h"
#endif

Settings g_settings;

namespace {

Preferences prefs;

// All our keys live under this one namespace so factoryreset can nuke it
// without touching the WiFi stack's own NVS data.
constexpr const char* kNamespace = "insole";

// --- key names (<= 15 chars each) ---
constexpr const char* kKeyFoot      = "foot";
constexpr const char* kKeySsid      = "ssid";
constexpr const char* kKeyPass      = "pass";
constexpr const char* kKeyHost      = "host";
constexpr const char* kKeyPort      = "port";
constexpr const char* kKeyPath      = "path";
constexpr const char* kKeyTransport = "transport";
constexpr const char* kKeyRate      = "rate";
constexpr const char* kKeyTare      = "tare";

// --- defaults applied on a virgin board ---
//
// NOTE ON DEFAULTS: foot defaults to "left". You MUST run `set foot right` on
// the second board. The README spells this out.
//
// NOTE ON host/port/path: PROTOCOL.md v1.0 specifies the WebSocket *payloads*
// but does NOT specify the bridge's TCP port or resource path. 8765 is the
// Python `websockets` library's conventional demo port and "/ws" is the usual
// path. Both are runtime-configurable precisely because the contract is silent
// -- see README "Contract gaps".
constexpr const char* kDefaultFoot = "left";
constexpr const char* kDefaultHost = "192.168.1.100";
constexpr uint16_t    kDefaultPort = 8765;
constexpr const char* kDefaultPath = "/ws";

char macBuf[18] = {0};

// Copy a C string into a fixed buffer, always NUL-terminating.
void copyInto(char* dst, size_t dstSize, const char* src) {
  if (dstSize == 0) return;
  if (src == nullptr) { dst[0] = '\0'; return; }
  strncpy(dst, src, dstSize - 1);
  dst[dstSize - 1] = '\0';
}

// Open the namespace read/write. Returns false if NVS is unavailable, in which
// case we keep running on RAM defaults rather than refusing to boot -- a board
// that streams with lost settings beats a board that does nothing.
bool openRw() { return prefs.begin(kNamespace, false); }

}  // namespace

void settingsLoad() {
  // Start from defaults, then overlay whatever NVS actually holds.
  copyInto(g_settings.foot, sizeof(g_settings.foot), kDefaultFoot);
  g_settings.ssid[0] = '\0';
  g_settings.pass[0] = '\0';
  copyInto(g_settings.host, sizeof(g_settings.host), kDefaultHost);
  g_settings.port      = kDefaultPort;
  copyInto(g_settings.path, sizeof(g_settings.path), kDefaultPath);
  g_settings.transport = TRANSPORT_BOTH;
  g_settings.rateHz    = kDefaultSampleRateHz;
  for (uint8_t i = 0; i < kChannelCount; i++) g_settings.tareMv[i] = 0;

  if (!prefs.begin(kNamespace, true)) {
    // Namespace does not exist yet (virgin board). Defaults stand.
    return;
  }

  copyInto(g_settings.foot, sizeof(g_settings.foot),
           prefs.getString(kKeyFoot, kDefaultFoot).c_str());
  copyInto(g_settings.ssid, sizeof(g_settings.ssid),
           prefs.getString(kKeySsid, "").c_str());
  copyInto(g_settings.pass, sizeof(g_settings.pass),
           prefs.getString(kKeyPass, "").c_str());
  copyInto(g_settings.host, sizeof(g_settings.host),
           prefs.getString(kKeyHost, kDefaultHost).c_str());
  g_settings.port = prefs.getUShort(kKeyPort, kDefaultPort);
  copyInto(g_settings.path, sizeof(g_settings.path),
           prefs.getString(kKeyPath, kDefaultPath).c_str());
  g_settings.transport = prefs.getUChar(kKeyTransport, TRANSPORT_BOTH);
  g_settings.rateHz    = prefs.getUShort(kKeyRate, kDefaultSampleRateHz);

  // Tare is stored as one raw blob of kChannelCount uint16 values. Only accept
  // it if the stored length matches exactly -- that way an old blob from a
  // different channel count can never be half-read into the array.
  uint16_t tareTmp[kChannelCount];
  size_t got = prefs.getBytes(kKeyTare, tareTmp, sizeof(tareTmp));
  if (got == sizeof(tareTmp)) {
    memcpy(g_settings.tareMv, tareTmp, sizeof(tareTmp));
  }

  prefs.end();

  // Defend against a corrupt or out-of-range stored rate.
  if (g_settings.rateHz < kMinSampleRateHz || g_settings.rateHz > kMaxSampleRateHz) {
    g_settings.rateHz = kDefaultSampleRateHz;
  }
  if (g_settings.transport > TRANSPORT_BOTH) {
    g_settings.transport = TRANSPORT_BOTH;
  }
  if (strcmp(g_settings.foot, "left") != 0 && strcmp(g_settings.foot, "right") != 0) {
    copyInto(g_settings.foot, sizeof(g_settings.foot), kDefaultFoot);
  }
  if (g_settings.port == 0) g_settings.port = kDefaultPort;
  if (g_settings.path[0] != '/') copyInto(g_settings.path, sizeof(g_settings.path), kDefaultPath);
}

bool settingsSaveFoot(const char* foot) {
  if (foot == nullptr) return false;
  if (strcmp(foot, "left") != 0 && strcmp(foot, "right") != 0) return false;
  copyInto(g_settings.foot, sizeof(g_settings.foot), foot);
  if (!openRw()) return false;
  bool ok = prefs.putString(kKeyFoot, g_settings.foot) > 0;
  prefs.end();
  return ok;
}

bool settingsSaveSsid(const char* ssid) {
  copyInto(g_settings.ssid, sizeof(g_settings.ssid), ssid);
  if (!openRw()) return false;
  // putString() returns 0 for an empty string, which is a legitimate "clear".
  prefs.putString(kKeySsid, g_settings.ssid);
  prefs.end();
  return true;
}

bool settingsSavePassword(const char* pass) {
  copyInto(g_settings.pass, sizeof(g_settings.pass), pass);
  if (!openRw()) return false;
  prefs.putString(kKeyPass, g_settings.pass);
  prefs.end();
  return true;
}

bool settingsSaveHost(const char* host) {
  if (host == nullptr || host[0] == '\0') return false;
  copyInto(g_settings.host, sizeof(g_settings.host), host);
  if (!openRw()) return false;
  bool ok = prefs.putString(kKeyHost, g_settings.host) > 0;
  prefs.end();
  return ok;
}

bool settingsSavePort(uint16_t port) {
  if (port == 0) return false;
  g_settings.port = port;
  if (!openRw()) return false;
  bool ok = prefs.putUShort(kKeyPort, port) > 0;
  prefs.end();
  return ok;
}

bool settingsSavePath(const char* path) {
  if (path == nullptr || path[0] != '/') return false;
  copyInto(g_settings.path, sizeof(g_settings.path), path);
  if (!openRw()) return false;
  bool ok = prefs.putString(kKeyPath, g_settings.path) > 0;
  prefs.end();
  return ok;
}

bool settingsSaveTransport(uint8_t mode) {
  if (mode > TRANSPORT_BOTH) return false;
  g_settings.transport = mode;
  if (!openRw()) return false;
  bool ok = prefs.putUChar(kKeyTransport, mode) > 0;
  prefs.end();
  return ok;
}

bool settingsSaveRate(uint16_t hz) {
  if (hz < kMinSampleRateHz || hz > kMaxSampleRateHz) return false;
  g_settings.rateHz = hz;
  if (!openRw()) return false;
  bool ok = prefs.putUShort(kKeyRate, hz) > 0;
  prefs.end();
  return ok;
}

bool settingsSaveTare(const uint16_t* tareMv) {
  if (tareMv == nullptr) return false;
  memcpy(g_settings.tareMv, tareMv, sizeof(g_settings.tareMv));
  if (!openRw()) return false;
  bool ok = prefs.putBytes(kKeyTare, g_settings.tareMv,
                           sizeof(g_settings.tareMv)) == sizeof(g_settings.tareMv);
  prefs.end();
  return ok;
}

bool settingsFactoryReset() {
  bool ok = false;
  if (openRw()) {
    ok = prefs.clear();
    prefs.end();
  }
  settingsLoad();  // repopulate RAM with defaults
  return ok;
}

bool settingsHasWifi() { return g_settings.ssid[0] != '\0'; }

const char* settingsMacString() {
  if (macBuf[0] == '\0') {
    uint8_t mac[6] = {0};
    // ESP_MAC_WIFI_STA reads the base MAC from eFuse. This works whether or not
    // the radio has ever been started, so the serial-only path still reports a
    // real MAC in its `#` header.
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    snprintf(macBuf, sizeof(macBuf), "%02X:%02X:%02X:%02X:%02X:%02X",
             mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
  }
  return macBuf;
}

const char* settingsTransportName(uint8_t mode) {
  switch (mode) {
    case TRANSPORT_SERIAL: return "serial";
    case TRANSPORT_WIFI:   return "wifi";
    case TRANSPORT_BOTH:   return "both";
    default:               return "?";
  }
}

bool settingsParseTransport(const char* text, uint8_t* out) {
  if (text == nullptr || out == nullptr) return false;
  if (strcmp(text, "serial") == 0) { *out = TRANSPORT_SERIAL; return true; }
  if (strcmp(text, "wifi")   == 0) { *out = TRANSPORT_WIFI;   return true; }
  if (strcmp(text, "both")   == 0) { *out = TRANSPORT_BOTH;   return true; }
  return false;
}
