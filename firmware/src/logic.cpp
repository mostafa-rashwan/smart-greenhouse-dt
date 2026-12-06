// logic.cpp: rule control, safety, watchdog, command precedence (contracts/edge_logic.md).
#include "logic.h"

#include "config.h"

static const char* ALARM_CODES[5] = {"OVERHEAT", "UNDERTEMP", "SOIL_DRY", "SENSOR_FAIL", "TWIN_OFFLINE"};
static const char* ALARM_SEV[5] = {"crit", "warn", "warn", "crit", "warn"};

const char* modeName(Mode m) {
  switch (m) {
    case MODE_MANUAL: return "manual";
    case MODE_TWIN: return "twin";
    default: return "rule";
  }
}

static bool parseMode(const char* s, Mode& out) {
  if (!s) return false;
  if (!strcmp(s, "manual")) { out = MODE_MANUAL; return true; }
  if (!strcmp(s, "rule")) { out = MODE_RULE; return true; }
  if (!strcmp(s, "twin")) { out = MODE_TWIN; return true; }
  return false;
}

static int utcHour(int64_t ts) { return (int)((ts / 3600000LL) % 24LL); }

float EdgeLogic::soilPercent(int raw) {
  float pct = (float)(SOIL_RAW_DRY - raw) / (float)(SOIL_RAW_DRY - SOIL_RAW_WET) * 100.0f;
  if (pct < 0) pct = 0;
  if (pct > 100) pct = 100;
  return roundf(pct * 10.0f) / 10.0f;
}

static void putNum(JsonDocument& d, const char* key, float v, int decimals = 1) {
  if (isnan(v)) {
    d[key] = nullptr;
  } else {
    float f = powf(10.0f, decimals);
    d[key] = roundf(v * f) / f;
  }
}

static void putAct(JsonObject o, const Act& a) {
  o["fan"] = a.fan;
  o["heater"] = a.heater;
  o["pump"] = a.pump;
  o["grow"] = a.grow;
}

// ---- modes -----------------------------------------------------------------------------
void EdgeLogic::setFallback(bool v) {
  if (fallback != v) { fallback = v; dirty = true; }
}

void EdgeLogic::setMode(Mode m, int64_t now) {
  if (m == mode) return;
  mode = m;
  dirty = true;
  if (m == MODE_TWIN) { haveTwin = true; lastTwinTs = now; }
  else setFallback(false);
}

void EdgeLogic::onTwinHeartbeat(int64_t ts) {
  haveTwin = true;
  lastTwinTs = ts;
  setFallback(false);
}

// ---- rules (section 3) -------------------------------------------------------------------
void EdgeLogic::applyRules(float temp, float soil, int lux, int64_t now) {
  if (!isnan(temp)) {
    if (temp > FAN_ON_C) req.fan = 1; else if (temp < FAN_OFF_C) req.fan = 0;
    if (temp < HEATER_ON_C) req.heater = 1; else if (temp > HEATER_OFF_C) req.heater = 0;
  }
  if (soil < PUMP_ON_PCT) req.pump = 1; else if (soil > PUMP_OFF_PCT) req.pump = 0;
  int h = utcHour(now);
  bool day = h >= PHOTO_START_H && h < PHOTO_END_H;
  if (!day || lux > GROW_OFF_LUX) req.grow = 0;
  else if (lux < GROW_ON_LUX) req.grow = GROW_DUTY;
}

// ---- safety (section 4) ------------------------------------------------------------------
void EdgeLogic::applySafety(int64_t now) {
  Act e = req;
  uint8_t s = 0;
  if (haveT && tLast >= T_CUTOFF_C) { e.heater = 0; s |= SF_HEATER_CUTOFF; }
  if (haveT && tLast >= T_FAN_FORCE_C) { e.fan = 1; s |= SF_FAN_FORCED; }
  if (nullCount >= NULL_LIMIT) { e.heater = 0; s |= SF_SENSOR_FAIL_SAFE; }
  if (e.fan && e.heater) { e.heater = 0; s |= SF_INTERLOCK; }

  if (pumpLocked && now >= pumpLockedUntil) pumpLocked = false;
  if (!pumpLocked && e.pump && pumpOn && now - pumpOnSince >= PUMP_MAX_MS) {
    pumpLocked = true;
    pumpLockedUntil = now + PUMP_LOCK_MS;
    req.pump = 0;
  }
  if (pumpLocked) { e.pump = 0; s |= SF_PUMP_LOCKOUT; }
  if (e.pump && !eff.pump) { pumpOn = true; pumpOnSince = now; }
  else if (!e.pump) pumpOn = false;

  if (e != eff || s != safety) dirty = true;
  eff = e;
  safety = s;
}

// ---- alarms (section 7) ------------------------------------------------------------------
bool EdgeLogic::alarm(int idx, int64_t now, const char* code, float value, const char* msg, Alarm* out, int& n) {
  if (alarmSent[idx] && now - lastAlarm[idx] < ALARM_EVERY_MS) return false;
  alarmSent[idx] = true;
  lastAlarm[idx] = now;
  out[n].code = code;
  out[n].severity = ALARM_SEV[idx];
  out[n].value = value;
  strncpy(out[n].msg, msg, sizeof(out[n].msg) - 1);
  out[n].msg[sizeof(out[n].msg) - 1] = 0;
  n++;
  return true;
}

// ---- sample ------------------------------------------------------------------------------
int EdgeLogic::onSample(const Reading& r, JsonDocument& tel, Alarm* alarms) {
  int64_t now = r.ts;
  int n = 0;
  float soil = soilPercent(r.soilRaw);
  if (isnan(r.temp)) {
    nullCount++;
  } else {
    nullCount = 0;
    haveT = true;
    tLast = r.temp;
  }

  if (mode == MODE_TWIN) {
    if (!haveTwin) { haveTwin = true; lastTwinTs = now; }
    if (!fallback && now - lastTwinTs > WATCHDOG_MS) {
      setFallback(true);
      alarm(4, now, ALARM_CODES[4], NAN, "no twin/predict for 30 s, rule fallback", alarms, n);
    }
  }
  if (mode == MODE_RULE || (mode == MODE_TWIN && fallback)) applyRules(r.temp, soil, r.lux, now);
  applySafety(now);

  char buf[64];
  if (!isnan(r.temp) && r.temp >= T_CUTOFF_C) {
    snprintf(buf, sizeof buf, "T >= %.1f, heater cut off", T_CUTOFF_C);
    alarm(0, now, ALARM_CODES[0], r.temp, buf, alarms, n);
  }
  if (!isnan(r.temp) && r.temp <= T_UNDER_C) {
    snprintf(buf, sizeof buf, "T <= %.1f", T_UNDER_C);
    alarm(1, now, ALARM_CODES[1], r.temp, buf, alarms, n);
  }
  if (soil < SOIL_DRY_PCT) {
    snprintf(buf, sizeof buf, "soil < %.1f %%", SOIL_DRY_PCT);
    alarm(2, now, ALARM_CODES[2], soil, buf, alarms, n);
  }
  if (nullCount >= NULL_LIMIT) {
    snprintf(buf, sizeof buf, "%d consecutive failed reads", nullCount);
    alarm(3, now, ALARM_CODES[3], NAN, buf, alarms, n);
  }

  tel.clear();
  tel["v"] = 1;
  tel["dev"] = DEVICE_ID;
  tel["src"] = TELEMETRY_SRC;
  tel["seq"] = seq++;
  tel["ts"] = now;
  putNum(tel, "temp", r.temp);
  putNum(tel, "hum", r.hum);
  tel["soil"] = soil;
  tel["soil_raw"] = r.soilRaw;
  tel["lux"] = r.lux;
  putNum(tel, "t_out", r.tOut);
  putNum(tel, "h_out", r.hOut);
  putAct(tel["act"].to<JsonObject>(), eff);
  tel["mode"] = modeName(mode);
  tel["fallback"] = fallback;
  return n;
}

// ---- commands (section 6) ------------------------------------------------------------------
bool EdgeLogic::validateCmd(JsonDocument& cmd, char* why, size_t whyLen) {
  if (!cmd.is<JsonObject>()) { snprintf(why, whyLen, "invalid: not an object"); return false; }
  JsonObject o = cmd.as<JsonObject>();
  for (JsonPair kv : o) {
    const char* k = kv.key().c_str();
    if (strcmp(k, "v") && strcmp(k, "id") && strcmp(k, "src") && strcmp(k, "ts") && strcmp(k, "mode") &&
        strcmp(k, "set") && strcmp(k, "decision")) {
      snprintf(why, whyLen, "invalid: unexpected key %s", k);
      return false;
    }
  }
  if (o["v"].as<int>() != 1 || !o["v"].is<int>()) { snprintf(why, whyLen, "invalid: v"); return false; }
  const char* id = o["id"].as<const char*>();
  if (!id || !*id || strlen(id) > 32) { snprintf(why, whyLen, "invalid: id"); return false; }
  const char* src = o["src"].as<const char*>();
  if (!src || (strcmp(src, "twin") && strcmp(src, "dashboard") && strcmp(src, "cli"))) {
    snprintf(why, whyLen, "invalid: src");
    return false;
  }
  if (!o["ts"].is<int64_t>() || o["ts"].as<int64_t>() < 0) { snprintf(why, whyLen, "invalid: ts"); return false; }
  bool hasMode = !o["mode"].isNull();
  bool hasSet = !o["set"].isNull();
  if (!hasMode && !hasSet) { snprintf(why, whyLen, "invalid: needs mode or set"); return false; }
  Mode m;
  if (hasMode && !parseMode(o["mode"].as<const char*>(), m)) { snprintf(why, whyLen, "invalid: mode"); return false; }
  if (hasSet) {
    if (!o["set"].is<JsonObject>() || o["set"].as<JsonObject>().size() == 0) {
      snprintf(why, whyLen, "invalid: set");
      return false;
    }
    JsonObject setObj = o["set"].as<JsonObject>();
    for (JsonPair kv : setObj) {
      const char* k = kv.key().c_str();
      if (!kv.value().is<int>()) { snprintf(why, whyLen, "invalid: set/%s", k); return false; }
      int v = kv.value().as<int>();
      bool bin = !strcmp(k, "fan") || !strcmp(k, "heater") || !strcmp(k, "pump");
      if (bin && (v < 0 || v > 1)) { snprintf(why, whyLen, "invalid: set/%s: %d", k, v); return false; }
      if (!bin && strcmp(k, "grow")) { snprintf(why, whyLen, "invalid: set/%s", k); return false; }
      if (!bin && (v < 0 || v > 100)) { snprintf(why, whyLen, "invalid: set/grow: %d", v); return false; }
    }
  }
  return true;
}

void EdgeLogic::onCommand(int64_t now, JsonDocument& cmd, JsonDocument& state) {
  char why[96] = "";
  bool ok = validateCmd(cmd, why, sizeof why);
  if (ok) {
    JsonObject o = cmd.as<JsonObject>();
    bool hasMode = !o["mode"].isNull();
    Mode m;
    if (hasMode && parseMode(o["mode"].as<const char*>(), m)) setMode(m, now);
    if (!o["set"].isNull()) {
      const char* src = o["src"].as<const char*>();
      bool human = !strcmp(src, "dashboard") || !strcmp(src, "cli");
      if (!human && mode != MODE_TWIN) { ok = false; snprintf(why, sizeof why, "not in twin mode"); }
      else if (!human && fallback) { ok = false; snprintf(why, sizeof why, "fallback active"); }
      else {
        if (human && !hasMode) setMode(MODE_MANUAL, now);
        JsonObject setObj = o["set"].as<JsonObject>();
        for (JsonPair kv : setObj) {
          const char* k = kv.key().c_str();
          uint8_t v = (uint8_t)kv.value().as<int>();
          if (!strcmp(k, "fan")) req.fan = v;
          else if (!strcmp(k, "heater")) req.heater = v;
          else if (!strcmp(k, "pump")) req.pump = v;
          else if (!strcmp(k, "grow")) req.grow = v;
        }
      }
    }
  }
  haveLastCmd = true;
  const char* id = cmd["id"].is<const char*>() ? cmd["id"].as<const char*>() : "?";
  strncpy(lastCmdId, id, 32);
  lastCmdId[32] = 0;
  lastCmdAccepted = ok;
  strncpy(lastCmdReason, ok ? "" : why, sizeof(lastCmdReason) - 1);
  applySafety(now);
  fillState(now, state);
  dirty = false;
  stateSent = true;
  lastStateTs = now;
}

// ---- state (section 8) ---------------------------------------------------------------------
void EdgeLogic::fillState(int64_t now, JsonDocument& st) {
  st.clear();
  st["v"] = 1;
  st["dev"] = DEVICE_ID;
  st["ts"] = now;
  putAct(st["act"].to<JsonObject>(), eff);
  st["mode"] = modeName(mode);
  st["fallback"] = fallback;
  if (haveLastCmd) {
    JsonObject lc = st["last_cmd"].to<JsonObject>();
    lc["id"] = lastCmdId;
    lc["accepted"] = lastCmdAccepted;
    if (lastCmdAccepted) lc["reason"] = nullptr; else lc["reason"] = lastCmdReason;
  } else {
    st["last_cmd"] = nullptr;
  }
  JsonArray s = st["safety"].to<JsonArray>();
  if (safety & SF_HEATER_CUTOFF) s.add("HEATER_CUTOFF");
  if (safety & SF_FAN_FORCED) s.add("FAN_FORCED");
  if (safety & SF_SENSOR_FAIL_SAFE) s.add("SENSOR_FAIL_SAFE");
  if (safety & SF_INTERLOCK) s.add("INTERLOCK");
  if (safety & SF_PUMP_LOCKOUT) s.add("PUMP_LOCKOUT");
}

bool EdgeLogic::popStateIfDue(int64_t now, JsonDocument& state) {
  if (dirty || !stateSent || now - lastStateTs >= STATE_EVERY_MS) {
    fillState(now, state);
    dirty = false;
    stateSent = true;
    lastStateTs = now;
    return true;
  }
  return false;
}
