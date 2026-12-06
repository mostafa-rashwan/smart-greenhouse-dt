// display.cpp: shows what the edge sees and does, so the demo video explains itself.
#include "display.h"

#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Wire.h>

static Adafruit_SSD1306 oled(128, 64, &Wire, -1);
static bool ok = false;

void displayBegin() {
  Wire.begin(PIN_SDA, PIN_SCL);
  ok = oled.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  if (!ok) {
    Serial.println("OLED not found, continuing without display");
    return;
  }
  oled.clearDisplay();
  oled.setTextColor(SSD1306_WHITE);
  oled.setTextSize(1);
  oled.setCursor(0, 0);
  oled.println("Greenhouse edge");
  oled.println(TEAM_ID);
  oled.display();
}

void displayShow(const Reading& r, float soilPct, const EdgeLogic& edge, bool mqttOk) {
  if (!ok) return;
  Act a = edge.effective();
  oled.clearDisplay();
  oled.setCursor(0, 0);
  if (isnan(r.temp)) oled.printf("T  --.- C  RH --.-%%\n");
  else oled.printf("T %5.1f C  RH %4.1f%%\n", r.temp, r.hum);
  oled.printf("Soil %5.1f%%  raw %4d\n", soilPct, r.soilRaw);
  oled.printf("Lux %6d\n", r.lux);
  oled.printf("Fan %d Heat %d Pump %d\n", a.fan, a.heater, a.pump);
  oled.printf("Grow %3d%%\n", a.grow);
  oled.printf("Mode %s%s\n", modeName(edge.currentMode()), edge.inFallback() ? " FB" : "");
  oled.printf("MQTT %s %s\n", mqttOk ? "ok" : "--", edge.safetyFlags() ? "SAFETY" : "");
  oled.display();
}
