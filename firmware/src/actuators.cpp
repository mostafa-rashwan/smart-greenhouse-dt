// actuators.cpp: relays are plain GPIO outputs; the grow light uses the ESP32 LEDC PWM peripheral.
// Arduino-ESP32 3.x replaced ledcSetup/ledcAttachPin with ledcAttach, so both APIs are supported.
#include "actuators.h"

static const int GROW_FREQ = 5000;
static const int GROW_BITS = 8;
#if !(defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3)
static const int GROW_CHANNEL = 0;
#endif

static void relay(int pin, uint8_t on) {
  digitalWrite(pin, (on ? HIGH : LOW) ^ (RELAY_ACTIVE_LOW ? HIGH : LOW));
}

void actuatorsBegin() {
  pinMode(PIN_FAN, OUTPUT);
  pinMode(PIN_HEATER, OUTPUT);
  pinMode(PIN_PUMP, OUTPUT);
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttach(PIN_GROW, GROW_FREQ, GROW_BITS);
#else
  ledcSetup(GROW_CHANNEL, GROW_FREQ, GROW_BITS);
  ledcAttachPin(PIN_GROW, GROW_CHANNEL);
#endif
  actuatorsApply(Act());
}

void actuatorsApply(const Act& a) {
  relay(PIN_FAN, a.fan);
  relay(PIN_HEATER, a.heater);
  relay(PIN_PUMP, a.pump);
  uint32_t duty = (uint32_t)a.grow * 255u / 100u;
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(PIN_GROW, duty);
#else
  ledcWrite(GROW_CHANNEL, duty);
#endif
}
