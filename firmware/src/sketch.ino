// sketch.ino: ESP32 greenhouse edge. setup()/loop() only; the work lives in the other files.
// Non-blocking: a millis() scheduler samples every 5 s (SRC_HW) or on each sim/env message (SRC_PLANT).
#include "actuators.h"
#include "display.h"
#include "logic.h"
#include "net.h"
#include "sensors.h"

static EdgeLogic edge(MODE_RULE);
static uint32_t lastSampleMs = 0;
static uint32_t lastStateCheckMs = 0;
[[maybe_unused]] static int64_t lastSimTs = 0;  // newest sim/env ts (SRC_PLANT time base)
static Reading lastReading = {0, NAN, NAN, 0, 0, NAN, NAN};

static int64_t nowMs() {
#if SENSOR_SOURCE == SRC_PLANT
  return lastSimTs;
#else
  return netNowMs();
#endif
}

static void process(const Reading& r) {
  JsonDocument tel;
  Alarm alarms[5];
  int n = edge.onSample(r, tel, alarms);
  actuatorsApply(edge.effective());
  lastReading = r;
  bool sent = netPublish("telemetry", tel);
  Serial.printf("tel seq=%u T=%.1f soil=%.1f lux=%d act=%d%d%d/%d mode=%s %s\n", tel["seq"].as<unsigned>(),
                r.temp, tel["soil"].as<float>(), r.lux, edge.effective().fan, edge.effective().heater,
                edge.effective().pump, edge.effective().grow, modeName(edge.currentMode()), sent ? "" : "(not sent)");
  for (int i = 0; i < n; i++) {
    JsonDocument a;
    a["v"] = 1;
    a["ts"] = r.ts;
    a["src"] = "edge";
    a["code"] = alarms[i].code;
    a["severity"] = alarms[i].severity;
    if (isnan(alarms[i].value)) a["value"] = nullptr; else a["value"] = alarms[i].value;
    a["msg"] = alarms[i].msg;
    netPublish("alarm", a);
    Serial.printf("ALARM %s: %s\n", alarms[i].code, alarms[i].msg);
  }
  displayShow(r, EdgeLogic::soilPercent(r.soilRaw), edge, netMqttConnected());
}

static void onMessage(const char* topic, const uint8_t* payload, unsigned int len) {
  JsonDocument doc;
  if (deserializeJson(doc, payload, len)) {
    Serial.printf("bad JSON on %s\n", topic);
    return;
  }
  const char* suffix = topic + strlen(TOPIC_PREFIX);
  if (!strcmp(suffix, "cmd")) {
    JsonDocument state;
    edge.onCommand(nowMs(), doc, state);
    actuatorsApply(edge.effective());
    netPublish("state", state, true);
    Serial.printf("cmd %s accepted=%d\n", doc["id"] | "?", state["last_cmd"]["accepted"].as<bool>());
  } else if (!strcmp(suffix, "twin/predict")) {
    if (doc["ts"].is<int64_t>()) edge.onTwinHeartbeat(doc["ts"].as<int64_t>());
  } else if (!strcmp(suffix, "sim/env")) {
#if SENSOR_SOURCE == SRC_PLANT
    Reading r;
    if (sensorsFromEnv(doc, r)) {
      lastSimTs = r.ts;
      process(r);
    }
#endif
  }
}

void setup() {
  Serial.begin(115200);
  Serial.printf("\nGreenhouse edge fw %s team %s source %s\n", FW_VERSION, TEAM_ID,
                SENSOR_SOURCE == SRC_PLANT ? "PLANT" : "HW");
  actuatorsBegin();
  sensorsBegin();
  displayBegin();
  netBegin(onMessage);
}

void loop() {
  netLoop();
  uint32_t ms = millis();
#if SENSOR_SOURCE == SRC_HW
  if (ms - lastSampleMs >= SAMPLE_MS && netTimeValid()) {
    lastSampleMs = ms;
    process(sensorsReadHw(netNowMs()));
  }
#endif
  if (ms - lastStateCheckMs >= 1000) {
    lastStateCheckMs = ms;
    int64_t now = nowMs();
    JsonDocument state;
    if (now > 0 && edge.popStateIfDue(now, state)) {
      actuatorsApply(edge.effective());
      netPublish("state", state, true);
    }
  }
  delay(10);
}
