// sensors.cpp: DHT22 x2 (indoor/outdoor), soil ADC (potentiometer in Wokwi), photoresistor -> lux.
#include "sensors.h"

#include <DHT.h>

static DHT dhtIn(PIN_DHT_IN, DHT22);
static DHT dhtOut(PIN_DHT_OUT, DHT22);

static const float GAMMA = 0.7f;  // Wokwi photoresistor model
static const float RL10 = 50.0f;  // kOhm at 10 lux

void sensorsBegin() {
  dhtIn.begin();
  dhtOut.begin();
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);
}

static int readLux() {
  int adc = analogRead(PIN_LIGHT);
  float voltage = adc / 4095.0f * 3.3f;
  if (voltage <= 0.001f) return 0;
  if (voltage >= 3.299f) return 65535;
  float resistance = 2000.0f * voltage / (1.0f - voltage / 3.3f);
  float lux = powf(RL10 * 1e3f * powf(10.0f, GAMMA) / resistance, 1.0f / GAMMA);
  if (lux > 65535.0f) lux = 65535.0f;
  return (int)roundf(lux);
}

Reading sensorsReadHw(int64_t nowMs) {
  Reading r;
  r.ts = nowMs;
  r.temp = dhtIn.readTemperature();
  r.hum = isnan(r.temp) ? NAN : dhtIn.readHumidity();
  if (isnan(r.hum)) r.temp = NAN;  // null together, like the contract
  r.tOut = dhtOut.readTemperature();
  r.hOut = isnan(r.tOut) ? NAN : dhtOut.readHumidity();
  if (isnan(r.hOut)) r.tOut = NAN;
  r.soilRaw = analogRead(PIN_SOIL);
  r.lux = readLux();
  return r;
}

static float numOrNan(JsonVariant v) { return v.isNull() ? NAN : v.as<float>(); }

bool sensorsFromEnv(JsonDocument& env, Reading& out) {
  if (env["v"].as<int>() != 1 || !env["ts"].is<int64_t>()) return false;
  out.ts = env["ts"].as<int64_t>();
  out.temp = numOrNan(env["temp"]);
  out.hum = numOrNan(env["hum"]);
  out.soilRaw = env["soil_raw"] | 0;
  out.lux = env["lux"] | 0;
  out.tOut = numOrNan(env["t_out"]);
  out.hOut = numOrNan(env["h_out"]);
  return true;
}
