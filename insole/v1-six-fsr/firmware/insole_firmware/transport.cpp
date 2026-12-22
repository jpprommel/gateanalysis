// =============================================================================
//  transport.cpp  --  WiFi + WebSocket client + USB serial CSV.
//
//  LIBRARIES USED HERE (install both via Library Manager -- see README):
//    * WebSockets   by Markus Sattler  (links2004/arduinoWebSockets)  v2.7.2
//    * ArduinoJson  by Benoit Blanchon                                v7.4.3
//  WiFi.h and Preferences.h ship with the ESP32 core; nothing to install.
// =============================================================================
#include "transport.h"

#include <ArduinoJson.h>
#include <WebSocketsClient.h>
#include <WiFi.h>
#include <stdarg.h>

#include "commands.h"
#include "sampler.h"
#include "settings.h"
#include "status_led.h"

// ArduinoJson 6 and 7 have incompatible document APIs (JsonDocument vs
// StaticJsonDocument/createNestedArray). Fail loudly and legibly rather than
// burying a beginner in template errors.
#if ARDUINOJSON_VERSION_MAJOR < 7
#error "This sketch needs ArduinoJson 7.x. In Library Manager, update ArduinoJson to 7.4.3."
#endif

namespace {

WebSocketsClient webSocket;

// Big buffers live at file scope, not on the task stack.
char   txBuf[kTxJsonBufferSize];
Sample batch[kMaxSamplesPerFrame];
uint8_t batchCount = 0;

bool serialStreamOn = true;
bool helloPending   = false;
bool configDirty    = false;

uint32_t lastFlushMs  = 0;
uint32_t lastHeaderMs = 0;

TransportStats stats = {0, 0, 0, 0};

// --- WiFi association state machine ------------------------------------------
enum WifiPhase : uint8_t {
  WP_OFF = 0,     // radio down (serial-only mode, or no SSID stored)
  WP_ATTEMPT,     // WiFi.begin() issued, waiting for association
  WP_BACKOFF,     // association failed, waiting before the next attempt
  WP_CONNECTED    // associated, has an IP
};

WifiPhase wifiPhase    = WP_OFF;
bool      wifiStarted  = false;
bool      wsStarted    = false;
uint32_t  phaseStartMs = 0;
uint32_t  backoffMs    = kWifiBackoffStartMs;

// -----------------------------------------------------------------------------
// Serial helpers
// -----------------------------------------------------------------------------

// Emit one PROTOCOL section 5.5 data line:
//     D,<seq>,<t_ms>,<mv0>,<mv1>,<mv2>,<mv3>,<mv4>,<mv5>\n
// Channel order is [hallux, met1, met23, met5, midfoot, heel] -- the same order
// as the `mv` array in the WebSocket `data` frame, and the same order as
// kChannelGpio[]. There is exactly one channel order in this whole firmware.
void emitCsvLine(const Sample& s) {
  char line[96];
  int n = snprintf(line, sizeof(line), "D,%lu,%lu,%u,%u,%u,%u,%u,%u\n",
                   (unsigned long)s.seq, (unsigned long)s.t_ms,
                   s.mv[0], s.mv[1], s.mv[2], s.mv[3], s.mv[4], s.mv[5]);
  if (n <= 0) return;

  // Never block on a stalled USB host. If the TX FIFO cannot take the whole
  // line, skip it and count it -- blocking here would back up the ring buffer
  // and start costing us real samples.
  if (Serial.availableForWrite() < n) {
    stats.serialDropped++;
    return;
  }
  Serial.write((const uint8_t*)line, (size_t)n);
}

// -----------------------------------------------------------------------------
// JSON frame builders
// -----------------------------------------------------------------------------

// PROTOCOL section 5.1. Field names and order match the contract exactly.
//
//   {"type":"hello","foot":"left","fw_version":"1.0.0","sample_rate_hz":100,
//    "adc_bits":12,"channels":[...],"gpio":[...],"mac":"..."}
//
// `tare_mv` is an ADDITIVE field not in contract v1.0. See the note in
// README "Contract gaps": we transmit TRUE MEASURED millivolts and merely
// REPORT the stored zero here, because PROTOCOL section 6 puts calibration
// (including tare_mv) on the laptop. Pre-subtracting on the board would make
// the bridge subtract it a second time.
void sendHelloFrame() {
  JsonDocument doc;
  doc["type"]           = "hello";
  doc["foot"]           = g_settings.foot;
  doc["fw_version"]     = FW_VERSION;
  doc["sample_rate_hz"] = samplerGetRate();
  doc["adc_bits"]       = kAdcBits;

  JsonArray channels = doc["channels"].to<JsonArray>();
  for (uint8_t i = 0; i < kChannelCount; i++) channels.add(kChannelNames[i]);

  JsonArray gpio = doc["gpio"].to<JsonArray>();
  for (uint8_t i = 0; i < kChannelCount; i++) gpio.add(kChannelGpio[i]);

  doc["mac"] = settingsMacString();

  JsonArray tare = doc["tare_mv"].to<JsonArray>();
  for (uint8_t i = 0; i < kChannelCount; i++) tare.add(g_settings.tareMv[i]);

  size_t n = serializeJson(doc, txBuf, sizeof(txBuf));
  if (n > 0) webSocket.sendTXT(txBuf, n);
}

// PROTOCOL section 5.2.
//
//   {"type":"data","foot":"left","samples":[
//      {"seq":1024,"t_ms":10240,"mv":[812,1433,1201,640,310,2104]}, ...]}
//
// `mv` is integer millivolts in the fixed channel order. Raw ADC counts are
// never transmitted -- millivolts are board-independent and already carry the
// factory eFuse calibration.
void flushBatch() {
  if (batchCount == 0) return;
  if (!webSocket.isConnected()) {
    stats.wsNotSent += batchCount;
    batchCount = 0;
    return;
  }

  JsonDocument doc;
  doc["type"] = "data";
  doc["foot"] = g_settings.foot;
  JsonArray samples = doc["samples"].to<JsonArray>();
  for (uint8_t i = 0; i < batchCount; i++) {
    JsonObject o = samples.add<JsonObject>();
    o["seq"]     = batch[i].seq;
    o["t_ms"]    = batch[i].t_ms;
    JsonArray mv = o["mv"].to<JsonArray>();
    for (uint8_t c = 0; c < kChannelCount; c++) mv.add(batch[i].mv[c]);
  }

  size_t n = serializeJson(doc, txBuf, sizeof(txBuf));
  if (n > 0 && n < sizeof(txBuf)) {
    if (webSocket.sendTXT(txBuf, n)) {
      stats.framesSent++;
    } else {
      stats.wsNotSent += batchCount;
    }
  } else {
    // Would only happen if kMaxSamplesPerFrame were raised without growing
    // kTxJsonBufferSize. Drop rather than send a truncated frame.
    stats.wsNotSent += batchCount;
  }
  batchCount  = 0;
  lastFlushMs = millis();
}

// -----------------------------------------------------------------------------
// WebSocket events (fire from inside webSocket.loop(), on the transport task)
// -----------------------------------------------------------------------------
void onWebSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
  switch (type) {
    case WStype_CONNECTED:
      stats.wsReconnects++;
      transportLog("ws connected to %s:%u%s", g_settings.host,
                   (unsigned)g_settings.port, g_settings.path);
      batchCount = 0;  // discard anything staged while we were down
      sendHelloFrame();
      break;

    case WStype_DISCONNECTED:
      transportLog("ws disconnected (will retry every %u ms)",
                   (unsigned)kWsReconnectIntervalMs);
      break;

    case WStype_TEXT:
      // Commands from the bridge: set_foot / tare / set_rate.
      // Safe to handle inline -- we are on the transport task, the only task
      // allowed to touch settings and NVS.
      commandsHandleJson((const char*)payload, length);
      break;

    case WStype_ERROR:
      transportLog("ws error");
      break;

    default:
      // BIN / PING / PONG / fragment types: nothing for us to do.
      break;
  }
}

// -----------------------------------------------------------------------------
// WiFi + WebSocket lifecycle
// -----------------------------------------------------------------------------
void startWifi() {
  // We store credentials ourselves in our own NVS namespace, so stop the WiFi
  // stack from writing its own copy on every connect. Saves flash wear.
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  // Modem sleep adds tens of milliseconds of latency at random. We send a frame
  // every 50 ms and we are on a USB power bank, so trade power for timing.
  WiFi.setSleep(false);
  wifiStarted = true;
}

void stopWifi() {
  if (wsStarted) {
    webSocket.disconnect();
    wsStarted = false;
  }
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
  wifiStarted = false;
  wifiPhase   = WP_OFF;
}

void startWebSocket() {
  webSocket.onEvent(onWebSocketEvent);
  // The library retries the TCP connection on its own forever; this is the
  // "server restarted" recovery path and needs no help from us.
  webSocket.setReconnectInterval(kWsReconnectIntervalMs);
  // Ping/pong so a silently dead AP or laptop is detected instead of leaving us
  // with a half-open socket that never delivers anything.
  webSocket.enableHeartbeat(kWsPingIntervalMs, kWsPongTimeoutMs,
                            kWsMissedPongLimit);
  webSocket.begin(g_settings.host, g_settings.port, g_settings.path);
  wsStarted = true;
  transportLog("ws target %s:%u%s", g_settings.host, (unsigned)g_settings.port,
               g_settings.path);
}

void stopWebSocket() {
  if (!wsStarted) return;
  webSocket.disconnect();
  wsStarted  = false;
  batchCount = 0;
}

void serviceWifi() {
  const bool wantWifi =
      (g_settings.transport == TRANSPORT_WIFI ||
       g_settings.transport == TRANSPORT_BOTH) &&
      settingsHasWifi();

  if (!wantWifi) {
    if (wifiStarted) {
      transportLog("wifi off (transport=%s, ssid=%s)",
                   settingsTransportName(g_settings.transport),
                   settingsHasWifi() ? "set" : "unset");
      stopWifi();
    }
    return;
  }

  if (!wifiStarted) {
    startWifi();
    wifiPhase = WP_BACKOFF;   // fall through to an immediate first attempt
    backoffMs = 0;
    phaseStartMs = millis();
  }

  const uint32_t now       = millis();
  const bool     connected = (WiFi.status() == WL_CONNECTED);

  switch (wifiPhase) {
    case WP_BACKOFF:
      if ((now - phaseStartMs) >= backoffMs) {
        transportLog("wifi connecting to \"%s\"", g_settings.ssid);
        WiFi.begin(g_settings.ssid, g_settings.pass);
        wifiPhase    = WP_ATTEMPT;
        phaseStartMs = now;
      }
      break;

    case WP_ATTEMPT:
      if (connected) {
        transportLog("wifi connected, ip=%s rssi=%d",
                     WiFi.localIP().toString().c_str(), (int)WiFi.RSSI());
        wifiPhase = WP_CONNECTED;
        backoffMs = kWifiBackoffStartMs;
        if (!wsStarted) startWebSocket();
      } else if ((now - phaseStartMs) >= kWifiAttemptTimeoutMs) {
        // Exponential backoff: 1s, 2s, 4s, 8s, 16s, then held at 30s. Capping
        // matters -- the user may walk out of range for ten minutes and must
        // still get a reconnect within half a minute of walking back.
        WiFi.disconnect();
        backoffMs = (backoffMs == 0) ? kWifiBackoffStartMs : backoffMs * 2;
        if (backoffMs > kWifiBackoffMaxMs) backoffMs = kWifiBackoffMaxMs;
        transportLog("wifi failed, retry in %lu ms", (unsigned long)backoffMs);
        wifiPhase    = WP_BACKOFF;
        phaseStartMs = now;
      }
      break;

    case WP_CONNECTED:
      if (!connected) {
        transportLog("wifi lost");
        stopWebSocket();
        backoffMs    = kWifiBackoffStartMs;
        wifiPhase    = WP_BACKOFF;
        phaseStartMs = now;
      }
      break;

    case WP_OFF:
    default:
      wifiPhase    = WP_BACKOFF;
      backoffMs    = 0;
      phaseStartMs = now;
      break;
  }
}

// -----------------------------------------------------------------------------
// Move samples out of the ring: CSV immediately, WebSocket in ~50 ms batches.
// -----------------------------------------------------------------------------
void drainRing() {
  const bool wantSerial =
      serialStreamOn && (g_settings.transport == TRANSPORT_SERIAL ||
                         g_settings.transport == TRANSPORT_BOTH);
  const bool wsUp = wsStarted && webSocket.isConnected();

  // Bounded so we return to pump webSocket.loop() promptly even after a stall.
  const uint16_t kMaxDrainPerPass = kMaxSamplesPerFrame * 4;

  Sample s;
  uint16_t drained = 0;
  while (drained < kMaxDrainPerPass && samplerPop(&s)) {
    drained++;

    if (wantSerial) emitCsvLine(s);

    if (wsUp) {
      batch[batchCount++] = s;
      if (batchCount >= kMaxSamplesPerFrame) flushBatch();
    } else {
      // Sampling never stops during a dropout (that is the requirement), but
      // there is no store-and-forward in the contract. The bridge detects the
      // hole from the gap in `seq`, which is exactly what `seq` is for.
      stats.wsNotSent++;
    }
  }

  const uint32_t now = millis();
  if (wsUp && batchCount > 0 && (now - lastFlushMs) >= kBatchIntervalMs) {
    flushBatch();
  }
  if (!wsUp) {
    batchCount  = 0;
    lastFlushMs = now;
  }
}

// -----------------------------------------------------------------------------
// Finish a tare: the sampler did the averaging, we do the flash write.
// -----------------------------------------------------------------------------
void serviceTare() {
  if (!samplerTareReady()) return;

  uint16_t result[kChannelCount];
  if (!samplerTakeTareResult(result)) return;

  if (settingsSaveTare(result)) {
    transportLog("tare saved: %u,%u,%u,%u,%u,%u mV", result[0], result[1],
                 result[2], result[3], result[4], result[5]);
  } else {
    transportLog("tare computed but NVS write FAILED");
  }
  // Let the bridge see the new zero straight away.
  transportRequestHello();
}

// -----------------------------------------------------------------------------
// Choose the blink pattern from the current state.
// -----------------------------------------------------------------------------
void serviceLed() {
  static uint32_t lastDropCount = 0;
  SamplerStats ss = samplerGetStats();
  if (ss.ringDropped != lastDropCount) {
    lastDropCount = ss.ringDropped;
    ledFlagError(3000);
  }

  if (g_settings.transport == TRANSPORT_SERIAL) {
    ledSetState(LED_SERIAL_ONLY);
  } else if (!settingsHasWifi()) {
    ledSetState(LED_NO_CONFIG);
  } else if (wsStarted && webSocket.isConnected()) {
    ledSetState(LED_STREAMING);
  } else if (wifiPhase == WP_CONNECTED) {
    ledSetState(LED_WIFI_NO_SERVER);
  } else {
    ledSetState(LED_WIFI_CONNECTING);
  }

  ledUpdate();
}

// -----------------------------------------------------------------------------
// The transport task.
// -----------------------------------------------------------------------------
void transportTask(void* /*arg*/) {
  transportPrintSerialHeader();
  lastHeaderMs = millis();

  for (;;) {
    if (configDirty) {
      configDirty = false;
      // Settings changed: rebuild the radio/socket state from scratch so a new
      // SSID or bridge address takes effect without a reboot.
      stopWebSocket();
      if (wifiStarted) {
        WiFi.disconnect();
        wifiPhase    = WP_BACKOFF;
        backoffMs    = 0;
        phaseStartMs = millis();
      }
      if ((g_settings.transport == TRANSPORT_SERIAL) || !settingsHasWifi()) {
        if (wifiStarted) stopWifi();
      }
      transportPrintSerialHeader();
    }

    serviceWifi();
    if (wsStarted) webSocket.loop();

    commandsPollSerial();
    drainRing();
    serviceTare();

    if (helloPending && wsStarted && webSocket.isConnected()) {
      helloPending = false;
      sendHelloFrame();
    }

    const uint32_t now = millis();
    if ((now - lastHeaderMs) >= kSerialHeaderIntervalMs) {
      lastHeaderMs = now;
      if (serialStreamOn) {
        // Only the contract header line, so the periodic reminder stays quiet.
        Serial.printf("# foot=%s fw=%s rate=%u ch=%s,%s,%s,%s,%s,%s\n",
                      g_settings.foot, FW_VERSION, (unsigned)samplerGetRate(),
                      kChannelNames[0], kChannelNames[1], kChannelNames[2],
                      kChannelNames[3], kChannelNames[4], kChannelNames[5]);
      }
    }

    serviceLed();

    // 1 ms cadence: fast enough that a 100 Hz sample never waits, cheap enough
    // that the WiFi stack on this core gets plenty of time.
    vTaskDelay(pdMS_TO_TICKS(1));
  }
}

}  // namespace

// =============================================================================
// Public API
// =============================================================================

void transportBegin() {
  serialStreamOn = true;
  lastFlushMs    = millis();
  xTaskCreatePinnedToCore(transportTask, "transport", kTransportStackBytes,
                          nullptr, kTransportPriority, nullptr, kTransportCore);
}

void transportApplyConfigChange() { configDirty = true; }

void transportRequestHello() { helloPending = true; }

void transportSetSerialStream(bool on) { serialStreamOn = on; }

bool transportSerialStreamEnabled() { return serialStreamOn; }

void transportPrintSerialHeader() {
  // PROTOCOL section 5.5, verbatim:
  //   # foot=left fw=1.0.0 rate=100 ch=hallux,met1,met23,met5,midfoot,heel
  Serial.printf("# foot=%s fw=%s rate=%u ch=%s,%s,%s,%s,%s,%s\n",
                g_settings.foot, FW_VERSION, (unsigned)samplerGetRate(),
                kChannelNames[0], kChannelNames[1], kChannelNames[2],
                kChannelNames[3], kChannelNames[4], kChannelNames[5]);
  // Extra `#` comment lines. Parsers must ignore anything starting with `#`,
  // so these are safe to add and useful when debugging on a bare bench.
  Serial.printf("# mac=%s gpio=%u,%u,%u,%u,%u,%u adc_bits=%u transport=%s\n",
                settingsMacString(), kChannelGpio[0], kChannelGpio[1],
                kChannelGpio[2], kChannelGpio[3], kChannelGpio[4],
                kChannelGpio[5], kAdcBits,
                settingsTransportName(g_settings.transport));
  Serial.printf(
      "# tare_mv=%u,%u,%u,%u,%u,%u (reported only -- D lines below are TRUE "
      "measured mV, NOT tare-subtracted)\n",
      g_settings.tareMv[0], g_settings.tareMv[1], g_settings.tareMv[2],
      g_settings.tareMv[3], g_settings.tareMv[4], g_settings.tareMv[5]);
  Serial.println("# type 'help' for commands");
}

bool transportWsConnected() { return wsStarted && webSocket.isConnected(); }

bool transportWifiConnected() { return WiFi.status() == WL_CONNECTED; }

String transportLocalIp() {
  if (WiFi.status() != WL_CONNECTED) return String("0.0.0.0");
  return WiFi.localIP().toString();
}

TransportStats transportGetStats() { return stats; }

void transportLog(const char* fmt, ...) {
  char buf[200];
  va_list args;
  va_start(args, fmt);
  vsnprintf(buf, sizeof(buf), fmt, args);
  va_end(args);
  // The "# " prefix is what keeps logs from corrupting the CSV stream.
  Serial.print("# ");
  Serial.println(buf);
}
