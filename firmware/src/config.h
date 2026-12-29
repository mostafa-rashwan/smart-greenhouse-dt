// config.h: every pin, threshold and network setting of the greenhouse edge in one place.
// Thresholds MUST equal contracts/edge_logic.md (checked by tools/check_diagram.py).
#pragma once

// 64-bit epoch-ms timestamps in JSON (must come before any ArduinoJson include).
#define ARDUINOJSON_USE_LONG_LONG 1

#define FW_VERSION "1.0.0"
#define DEVICE_ID "gh-edge-01"

// ---- Team / network ------------------------------------------------------------------
#ifndef TEAM_ID
#define TEAM_ID "gh-change-me"  // tools/pack_wokwi.py writes your .env TEAM_ID here
#endif
#define WIFI_SSID "Wokwi-GUEST"
#define WIFI_PASS ""
#define WIFI_CHANNEL 6
#define MQTT_HOST "broker.hivemq.com"
#define MQTT_PORT 1883
// PubSubClient silently drops any packet larger than this. twin/predict carries a 31-point trajectory
// (about 1.1 kB, more with a decision), and it is the watchdog heartbeat, so it must fit.
#define MQTT_BUFFER_BYTES 2048
#define TOPIC_PREFIX "course/" TEAM_ID "/greenhouse/"

// ---- Sensor source -------------------------------------------------------------------
#define SRC_HW 0     // read the Wokwi/real sensors (mode C, or real hardware)
#define SRC_PLANT 1  // use the Python plant's values from sim/env (mode B, software-in-the-loop)
#ifndef SENSOR_SOURCE
#define SENSOR_SOURCE SRC_HW
#endif
#define RELAY_ACTIVE_LOW 0
#define TELEMETRY_SRC "wokwi"  // "hw" on a real board

// ---- Pins (must match diagram.json) ---------------------------------------------------
#define PIN_DHT_IN 4
#define PIN_DHT_OUT 13
#define PIN_SOIL 34
#define PIN_LIGHT 35
#define PIN_FAN 26
#define PIN_PUMP 27
#define PIN_HEATER 25
#define PIN_GROW 32
#define PIN_SDA 21
#define PIN_SCL 22

// ---- Timing (ms) ---------------------------------------------------------------------
#define SAMPLE_MS 5000
#define STATE_EVERY_MS 60000
#define ALARM_EVERY_MS 60000
#define WATCHDOG_MS 30000
#define PUMP_MAX_MS 30000
#define PUMP_LOCK_MS 60000

// ---- Rule thresholds (edge_logic.md section 3) ----------------------------------------
#define FAN_ON_C 30.0
#define FAN_OFF_C 27.0
#define HEATER_ON_C 16.0
#define HEATER_OFF_C 19.0
#define PUMP_ON_PCT 35.0
#define PUMP_OFF_PCT 60.0
#define GROW_ON_LUX 5000
#define GROW_OFF_LUX 9000
#define GROW_DUTY 80
#define PHOTO_START_H 6
#define PHOTO_END_H 20

// ---- Safety and alarms (sections 4 and 7) ---------------------------------------------
#define T_CUTOFF_C 35.0
#define T_FAN_FORCE_C 38.0
#define T_UNDER_C 12.0
#define SOIL_DRY_PCT 20.0
#define NULL_LIMIT 3

// ---- Soil calibration (raw ADC) -------------------------------------------------------
#define SOIL_RAW_DRY 3000
#define SOIL_RAW_WET 1200
