// sensors.h: produce one Reading, either from the real/Wokwi sensors (SRC_HW) or from the
// Python plant's last sim/env message (SRC_PLANT, software-in-the-loop).
#pragma once
#include "logic.h"

void sensorsBegin();
// SRC_HW: read all sensors now, timestamp = `nowMs`.
Reading sensorsReadHw(int64_t nowMs);
// SRC_PLANT: parse a sim/env payload into a Reading (timestamp = its ts). False if malformed.
bool sensorsFromEnv(JsonDocument& env, Reading& out);
