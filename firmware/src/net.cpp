// net.cpp: connects to Wokwi-GUEST, syncs time with NTP, keeps one MQTT session to broker.hivemq.com.
// The status topic has a retained last-will {"online":false} so everyone sees when the device drops.
#include "net.h"

#include <PubSubClient.h>
#include <WiFi.h>
#include <sys/time.h>
#include <time.h>

static WiFiClient wifiClient;
static PubSubClient mqtt(wifiClient);
static MessageHandler onMsg = nullptr;
static bool wifiAnnounced = false, ntpAnnounced = false, ntpStarted = false;
static uint32_t lastMqttTry = 0;
static char topicBuf[96];
static char clientId[40];

const char* netTopic(const char* suffix) {
  snprintf(topicBuf, sizeof topicBuf, "%s%s", TOPIC_PREFIX, suffix);
  return topicBuf;
}

static void callback(char* topic, uint8_t* payload, unsigned int len) {
  if (onMsg) onMsg(topic, payload, len);
}

void netBegin(MessageHandler handler) {
  onMsg = handler;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS, WIFI_CHANNEL);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(MQTT_BUFFER_BYTES);  // default 256 B is too small for our JSON
  mqtt.setKeepAlive(30);
  mqtt.setSocketTimeout(3);
  mqtt.setCallback(callback);
  snprintf(clientId, sizeof clientId, "ghdt-%s-%06lx", DEVICE_ID, (unsigned long)(ESP.getEfuseMac() & 0xFFFFFF));
}

bool netTimeValid() { return time(nullptr) > 1600000000; }

int64_t netNowMs() {
  if (!netTimeValid()) return 0;
  struct timeval tv;
  gettimeofday(&tv, nullptr);
  return (int64_t)tv.tv_sec * 1000LL + tv.tv_usec / 1000;
}

bool netMqttConnected() { return mqtt.connected(); }

static void tryMqtt() {
  JsonDocument lwt;
  lwt["v"] = 1;
  lwt["ts"] = netNowMs();
  lwt["online"] = false;
  lwt["dev"] = DEVICE_ID;
  lwt["fw"] = FW_VERSION;
  char will[160];
  serializeJson(lwt, will, sizeof will);
  char willTopic[96];
  strncpy(willTopic, netTopic("status"), sizeof willTopic);
  if (!mqtt.connect(clientId, nullptr, nullptr, willTopic, 1, true, will)) {
    Serial.printf("MQTT connect failed (state %d), retrying\n", mqtt.state());
    return;
  }
  Serial.println("MQTT connected");
  mqtt.subscribe(netTopic("cmd"), 1);
  mqtt.subscribe(netTopic("twin/predict"), 0);
#if SENSOR_SOURCE == SRC_PLANT
  mqtt.subscribe(netTopic("sim/env"), 0);
#endif
  JsonDocument st;
  st["v"] = 1;
  st["ts"] = netNowMs();
  st["online"] = true;
  st["dev"] = DEVICE_ID;
  st["fw"] = FW_VERSION;
  netPublish("status", st, true);
}

void netLoop() {
  if (WiFi.status() != WL_CONNECTED) {
    wifiAnnounced = false;
    static uint32_t lastWifiLog = 0;
    if (millis() - lastWifiLog > 5000) {  // visible progress while Wokwi-GUEST associates
      lastWifiLog = millis();
      Serial.printf("WiFi connecting to %s ... status %d\n", WIFI_SSID, (int)WiFi.status());
    }
    return;
  }
  if (!wifiAnnounced) {
    wifiAnnounced = true;
    Serial.printf("WiFi OK %s\n", WiFi.localIP().toString().c_str());
  }
  if (!ntpStarted) {
    configTime(0, 0, "pool.ntp.org", "time.google.com");
    ntpStarted = true;
  }
  if (!ntpAnnounced && netTimeValid()) {
    ntpAnnounced = true;
    Serial.println("NTP OK");
  }
  if (!mqtt.connected()) {
    if (netTimeValid() && millis() - lastMqttTry > 5000) {
      lastMqttTry = millis();
      tryMqtt();
    }
    return;
  }
  mqtt.loop();
}

bool netPublish(const char* suffix, JsonDocument& doc, bool retain) {
  if (!mqtt.connected()) return false;
  static char out[1024];
  size_t n = serializeJson(doc, out, sizeof out);
  if (n == 0 || n >= sizeof out) return false;
  return mqtt.publish(netTopic(suffix), (const uint8_t*)out, n, retain);
}
