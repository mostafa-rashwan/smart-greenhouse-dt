// net.h: Wi-Fi, NTP clock and MQTT (PubSubClient) with a non-blocking reconnect state machine.
#pragma once
#include "logic.h"

typedef void (*MessageHandler)(const char* topic, const uint8_t* payload, unsigned int len);

void netBegin(MessageHandler handler);
void netLoop();             // call every loop(); never blocks for long
bool netMqttConnected();
bool netTimeValid();
int64_t netNowMs();         // epoch ms from NTP (0 until synced)
bool netPublish(const char* suffix, JsonDocument& doc, bool retain = false);
const char* netTopic(const char* suffix);  // "course/<team>/greenhouse/<suffix>"
