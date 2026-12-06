// actuators.h: drive the three relays (fan, heater, pump) and the grow-light PWM.
#pragma once
#include "logic.h"

void actuatorsBegin();
void actuatorsApply(const Act& a);
