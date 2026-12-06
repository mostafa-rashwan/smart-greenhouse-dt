// display.h: 128x64 SSD1306 OLED status screen (T, RH, soil, lux, actuators, mode, link).
#pragma once
#include "logic.h"

void displayBegin();
void displayShow(const Reading& r, float soilPct, const EdgeLogic& edge, bool mqttOk);
