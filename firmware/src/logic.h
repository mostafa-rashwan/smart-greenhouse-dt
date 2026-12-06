// logic.h: the edge brain, an exact port of contracts/edge_logic.md (same as src/ghdt/edge/logic.py).
// Requested actuators come from the active mode; effective = requested + safety. All times are
// epoch milliseconds from the sample/command timestamps (sim time in mode B, NTP time otherwise).
#pragma once
#include "config.h"  // first: sets ARDUINOJSON_USE_LONG_LONG
#include <Arduino.h>
#include <ArduinoJson.h>

struct Act {
  uint8_t fan = 0, heater = 0, pump = 0, grow = 0;
  bool operator==(const Act& o) const {
    return fan == o.fan && heater == o.heater && pump == o.pump && grow == o.grow;
  }
  bool operator!=(const Act& o) const { return !(*this == o); }
};

struct Reading {
  int64_t ts;
  float temp, hum;  // NAN = failed read
  int soilRaw;
  int lux;
  float tOut, hOut;  // NAN = failed read
};

enum Mode : uint8_t { MODE_MANUAL = 0, MODE_RULE = 1, MODE_TWIN = 2 };
const char* modeName(Mode m);

// Safety flags, in the order of edge_logic.md section 4.
enum SafetyFlag : uint8_t {
  SF_HEATER_CUTOFF = 1, SF_FAN_FORCED = 2, SF_SENSOR_FAIL_SAFE = 4, SF_INTERLOCK = 8, SF_PUMP_LOCKOUT = 16
};

struct Alarm {
  const char* code;
  const char* severity;
  float value;  // NAN = null
  char msg[64];
};

class EdgeLogic {
 public:
  explicit EdgeLogic(Mode boot = MODE_RULE) : mode(boot) {}

  // One 5-s sample. Fills telemetry JSON and up to 5 alarms; returns the alarm count.
  int onSample(const Reading& r, JsonDocument& tel, Alarm* alarms);
  // A cmd payload (already parsed). Always fills the resulting state JSON.
  void onCommand(int64_t now, JsonDocument& cmd, JsonDocument& state);
  void onTwinHeartbeat(int64_t ts);
  // True (and fills `state`) if something changed or 60 s passed since the last state.
  bool popStateIfDue(int64_t now, JsonDocument& state);

  Act effective() const { return eff; }
  Mode currentMode() const { return mode; }
  bool inFallback() const { return fallback; }
  uint8_t safetyFlags() const { return safety; }

  static float soilPercent(int raw);

 private:
  Mode mode;
  bool fallback = false;
  uint32_t seq = 0;
  Act req, eff;
  uint8_t safety = 0;
  bool haveT = false;
  float tLast = NAN;
  int nullCount = 0;
  bool haveTwin = false;
  int64_t lastTwinTs = 0;
  bool pumpOn = false;
  int64_t pumpOnSince = 0;
  bool pumpLocked = false;
  int64_t pumpLockedUntil = 0;
  int64_t lastAlarm[5] = {0, 0, 0, 0, 0};
  bool alarmSent[5] = {false, false, false, false, false};
  bool dirty = true;
  bool stateSent = false;
  int64_t lastStateTs = 0;
  bool haveLastCmd = false;
  char lastCmdId[33] = "";
  bool lastCmdAccepted = true;
  char lastCmdReason[96] = "";

  void setMode(Mode m, int64_t now);
  void setFallback(bool v);
  void applyRules(float temp, float soil, int lux, int64_t now);
  void applySafety(int64_t now);
  bool alarm(int idx, int64_t now, const char* code, float value, const char* msg, Alarm* out, int& n);
  bool validateCmd(JsonDocument& cmd, char* why, size_t whyLen);
  void fillState(int64_t now, JsonDocument& state);
};
