#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <time.h>
#include <DHT.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ArduinoJson.h>

// =====================================
// WIFI, MQTT (mTLS), & HTTP FALLBACK
// =====================================
// Isi dengan kredensial Wi-Fi & IP PC/Server Docker Anda
const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

const char* MQTT_HOST = "192.168.1.100";
const int   MQTT_PORT = 8883;
const char* MQTT_USER = "esp32_smr_001";
const char* MQTT_PASS = "esp32_mqtt_pass_change_me";

// Fallback HTTP/HTTPS REST jika MQTT sedang terputus
const char* API_SYNC_URL = "http://192.168.1.100:8000/api/esp32/sync";
const char* DEVICE_TOKEN = "";

const char* DEVICE_ID = "ESP32-SMR-001";
const char* FIRMWARE_VERSION = "v2.5.0-esp32-mqtt-tls";

// Topik MQTT
const char* TOPIC_TELEMETRY = "smr/devices/ESP32-SMR-001/telemetry";
const char* TOPIC_LWT       = "smr/devices/ESP32-SMR-001/lwt";
const char* TOPIC_COMMAND   = "smr/devices/ESP32-SMR-001/command";
const char* TOPIC_SCHEDULES = "smr/devices/ESP32-SMR-001/schedules";

// =====================================
// SERTIFIKAT TLS / mTLS (Hasil scripts/generate-certs.ps1)
// Tempel isi certs/ca.crt, certs/esp32.crt, dan certs/esp32.key
// =====================================
const char* MQTT_CA_CERT = R"EOF(
-----BEGIN CERTIFICATE-----
PASTE_CA_CRT_HERE
-----END CERTIFICATE-----
)EOF";

const char* MQTT_CLIENT_CERT = R"EOF(
-----BEGIN CERTIFICATE-----
PASTE_ESP32_CRT_HERE
-----END CERTIFICATE-----
)EOF";

const char* MQTT_CLIENT_KEY = R"EOF(
-----BEGIN RSA PRIVATE KEY-----
PASTE_ESP32_KEY_HERE
-----END RSA PRIVATE KEY-----
)EOF";

// Zona waktu WIB (UTC+7)
const long GMT_OFFSET = 7 * 3600;
const int DAYLIGHT_OFFSET = 0;

// =====================================
// PIN ESP32 (Sesuai sketch_dec2b.ino)
// =====================================
#define DHT_PIN       4
#define DHT_TYPE      DHT11

#define PIR_PIN       27
#define RELAY_PIN     26
#define BUZZER_PIN    25

#define LED_RED       18
#define LED_YELLOW    19
#define LED_GREEN     23

#define BUTTON_PIN    32

// OLED
#define SCREEN_WIDTH  128
#define SCREEN_HEIGHT 64
#define OLED_ADDRESS  0x3C

// =====================================
// OBJEK HARDWARE & NETWORK
// =====================================
DHT dht(DHT_PIN, DHT_TYPE);
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

WiFiClientSecure tlsClient;
PubSubClient mqttClient(tlsClient);

const bool RELAY_ACTIVE_LOW = true;

enum SystemMode {
  AUTO_MODE,
  MANUAL_ON,
  MANUAL_OFF
};

struct ScheduleWindow {
  int startMinutes;
  int endMinutes;
};

const int MAX_SCHEDULES = 10;
ScheduleWindow schedules[MAX_SCHEDULES] = {
  { 18 * 60, 18 * 60 + 30 },
  { 20 * 60, 20 * 60 + 30 }
};
int scheduleCount = 2;

SystemMode currentMode = AUTO_MODE;

bool repellentState = false;
bool pirMotion = false;
bool oledReady = false;
bool backendConnected = false;

float temperature = NAN;
float humidity = NAN;

bool timeReady = false;
bool buttonChangedPending = false;
long lastCommandSeq = 0;

unsigned long lastDHTRead = 0;
unsigned long lastDisplayUpdate = 0;
unsigned long lastWiFiAttempt = 0;
unsigned long lastBeep = 0;
unsigned long lastSyncAttempt = 0;
unsigned long lastMqttReconnect = 0;

const unsigned long DHT_INTERVAL = 2500;
const unsigned long DISPLAY_INTERVAL = 500;
const unsigned long DEBOUNCE_TIME = 50;
const unsigned long SYNC_INTERVAL = 2500;

// =====================================
// HELPER KONVERSI
// =====================================
const char* modeToString(SystemMode mode) {
  switch (mode) {
    case AUTO_MODE:  return "AUTO";
    case MANUAL_ON:  return "MANUAL_ON";
    case MANUAL_OFF: return "MANUAL_OFF";
  }
  return "AUTO";
}

SystemMode stringToMode(const char* modeStr) {
  if (strcmp(modeStr, "MANUAL_ON") == 0) return MANUAL_ON;
  if (strcmp(modeStr, "MANUAL_OFF") == 0) return MANUAL_OFF;
  return AUTO_MODE;
}

int parseHHMMToMinutes(const char* hhmm) {
  if (!hhmm || strlen(hhmm) < 5) return -1;
  int hh = (hhmm[0] - '0') * 10 + (hhmm[1] - '0');
  int mm = (hhmm[3] - '0') * 10 + (hhmm[4] - '0');
  if (hh < 0 || hh > 23 || mm < 0 || mm > 59) return -1;
  return hh * 60 + mm;
}

void beep() {
  digitalWrite(BUZZER_PIN, HIGH);
  lastBeep = millis();
}

void updateBuzzer() {
  if (digitalRead(BUZZER_PIN) == HIGH && millis() - lastBeep >= 100) {
    digitalWrite(BUZZER_PIN, LOW);
  }
}

void setRepellent(bool state) {
  repellentState = state;
  digitalWrite(RELAY_PIN, RELAY_ACTIVE_LOW ? (state ? LOW : HIGH) : (state ? HIGH : LOW));
  digitalWrite(LED_RED, state ? HIGH : LOW);
  digitalWrite(LED_GREEN, state ? LOW : HIGH);
}

bool isScheduleActive() {
  time_t now = time(nullptr);
  if (now < 1735689600) {
    timeReady = false;
    return false;
  }
  timeReady = true;

  struct tm timeInfo;
  localtime_r(&now, &timeInfo);
  int currentMinutes = timeInfo.tm_hour * 60 + timeInfo.tm_min;

  for (int i = 0; i < scheduleCount; i++) {
    if (currentMinutes >= schedules[i].startMinutes &&
        currentMinutes < schedules[i].endMinutes) {
      return true;
    }
  }
  return false;
}

void readSensors() {
  if (millis() - lastDHTRead >= DHT_INTERVAL) {
    lastDHTRead = millis();
    float h = dht.readHumidity();
    float t = dht.readTemperature();
    if (!isnan(h) && !isnan(t)) {
      humidity = h;
      temperature = t;
    }
  }
  pirMotion = digitalRead(PIR_PIN);
  digitalWrite(LED_YELLOW, pirMotion ? HIGH : LOW);
}

void connectWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWiFiAttempt = millis();
}

void maintainWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  backendConnected = false;
  if (millis() - lastWiFiAttempt >= 15000) {
    lastWiFiAttempt = millis();
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  }
}

void handleButton() {
  static bool lastReading = HIGH;
  static bool stableState = HIGH;
  static unsigned long lastChange = 0;

  bool reading = digitalRead(BUTTON_PIN);
  if (reading != lastReading) {
    lastChange = millis();
    lastReading = reading;
  }

  if (millis() - lastChange >= DEBOUNCE_TIME && reading != stableState) {
    stableState = reading;
    if (stableState == LOW) {
      if (currentMode == AUTO_MODE) currentMode = MANUAL_ON;
      else if (currentMode == MANUAL_ON) currentMode = MANUAL_OFF;
      else currentMode = AUTO_MODE;

      buttonChangedPending = true;
      beep();
    }
  }
}

void updateSystem() {
  switch (currentMode) {
    case AUTO_MODE:  setRepellent(isScheduleActive()); break;
    case MANUAL_ON:  setRepellent(true); break;
    case MANUAL_OFF: setRepellent(false); break;
  }
}

String buildTelemetryJson() {
  JsonDocument doc;
  doc["deviceId"] = DEVICE_ID;
  doc["firmwareVersion"] = FIRMWARE_VERSION;
  if (!isnan(temperature)) doc["temperatureC"] = round(temperature * 10.0) / 10.0;
  else doc["temperatureC"] = nullptr;
  if (!isnan(humidity)) doc["humidityPercent"] = round(humidity * 10.0) / 10.0;
  else doc["humidityPercent"] = nullptr;

  doc["pirMotion"] = pirMotion;
  doc["repellentState"] = repellentState ? "ON" : "OFF";
  doc["localMode"] = modeToString(currentMode);
  doc["buttonChanged"] = buttonChangedPending;
  doc["wifiSsid"] = WiFi.SSID();
  doc["wifiSignalRssi"] = WiFi.RSSI();
  doc["ipAddress"] = WiFi.localIP().toString();
  doc["macAddress"] = WiFi.macAddress();
  doc["uptimeSeconds"] = millis() / 1000;
  doc["freeHeapBytes"] = ESP.getFreeHeap();
  doc["ntpSynced"] = timeReady;

  String out;
  serializeJson(doc, out);
  return out;
}

void applySchedulesFromArray(JsonArray arr) {
  int idx = 0;
  for (JsonObject item : arr) {
    if (idx >= MAX_SCHEDULES) break;
    int sMin = parseHHMMToMinutes(item["startTime"] | "");
    int eMin = parseHHMMToMinutes(item["endTime"] | "");
    if (sMin >= 0 && eMin > sMin) {
      schedules[idx].startMinutes = sMin;
      schedules[idx].endMinutes = eMin;
      idx++;
    }
  }
  scheduleCount = idx;
}

// =====================================
// MQTT CALLBACK & RECONNECT (mTLS)
// =====================================
void onMqttMessage(char* topic, byte* payload, unsigned int length) {
  String msg;
  msg.reserve(length + 1);
  for (unsigned int i = 0; i < length; i++) {
    msg += static_cast<char>(payload[i]);
  }

  JsonDocument doc;
  if (deserializeJson(doc, msg)) return;

  if (strcmp(topic, TOPIC_COMMAND) == 0) {
    long seq = doc["commandSeq"] | 0L;
    const char* modeStr = doc["operatingMode"] | "AUTO";
    if (seq != lastCommandSeq) {
      lastCommandSeq = seq;
      SystemMode nextMode = stringToMode(modeStr);
      if (nextMode != currentMode) {
        currentMode = nextMode;
        beep();
      }
    }
  } else if (strcmp(topic, TOPIC_SCHEDULES) == 0) {
    if (doc["schedules"].is<JsonArray>()) {
      applySchedulesFromArray(doc["schedules"].as<JsonArray>());
      beep();
    }
  }
}

void maintainMqtt() {
  if (WiFi.status() != WL_CONNECTED) return;
  if (mqttClient.connected()) {
    mqttClient.loop();
    return;
  }
  if (millis() - lastMqttReconnect < 5000) return;
  lastMqttReconnect = millis();

  // Pastikan NTP sudah sinkron sebelum validasi sertifikat TLS
  if (time(nullptr) < 1735689600) return;

  if (mqttClient.connect(DEVICE_ID, MQTT_USER, MQTT_PASS, TOPIC_LWT, 1, true, "OFFLINE")) {
    mqttClient.publish(TOPIC_LWT, "ONLINE", true);
    mqttClient.subscribe(TOPIC_COMMAND, 1);
    mqttClient.subscribe(TOPIC_SCHEDULES, 1);
    backendConnected = true;
  } else {
    backendConnected = false;
  }
}

// =====================================
// HTTP REST FALLBACK SYNC
// =====================================
void syncViaHttpFallback() {
  if (WiFi.status() != WL_CONNECTED) return;
  HTTPClient http;
  http.setTimeout(3000);
  if (!http.begin(API_SYNC_URL)) return;

  http.addHeader("Content-Type", "application/json");
  if (strlen(DEVICE_TOKEN) > 0) {
    http.addHeader("X-Device-Token", DEVICE_TOKEN);
  }

  int code = http.POST(buildTelemetryJson());
  if (code == HTTP_CODE_OK) {
    JsonDocument resDoc;
    if (!deserializeJson(resDoc, http.getString())) {
      backendConnected = true;
      buttonChangedPending = false;
      long seq = resDoc["commandSeq"] | 0L;
      const char* modeStr = resDoc["operatingMode"] | "AUTO";
      if (seq != lastCommandSeq) {
        lastCommandSeq = seq;
        SystemMode nextMode = stringToMode(modeStr);
        if (nextMode != currentMode) {
          currentMode = nextMode;
          beep();
        }
      }
      if (resDoc["schedules"].is<JsonArray>()) {
        applySchedulesFromArray(resDoc["schedules"].as<JsonArray>());
      }
    }
  }
  http.end();
}

void updateDisplay() {
  if (!oledReady) return;
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(1);
  display.setCursor(0, 0);

  display.print("MOSQUITO ");
  display.println(mqttClient.connected() ? "[MQTTS]" : (backendConnected ? "[HTTP]" : "[LOCAL]"));
  display.println("---------------------");

  display.print("Mode: ");
  display.println(modeToString(currentMode));

  display.print("Temp : ");
  if (isnan(temperature)) display.println("-- C");
  else { display.print(temperature, 1); display.println(" C"); }

  display.print("Hum  : ");
  if (isnan(humidity)) display.println("-- %");
  else { display.print(humidity, 1); display.println(" %"); }

  display.print("PIR  : ");
  display.println(pirMotion ? "MOTION" : "CLEAR");

  display.print("Repellent: ");
  display.println(repellentState ? "ON" : "OFF");

  display.print("Time: ");
  time_t now = time(nullptr);
  if (now >= 1735689600) {
    struct tm timeInfo;
    localtime_r(&now, &timeInfo);
    char timeBuffer[10];
    strftime(timeBuffer, sizeof(timeBuffer), "%H:%M:%S", &timeInfo);
    display.println(timeBuffer);
  } else {
    display.println("NOT SYNC");
  }

  display.display();
}

void setup() {
  Serial.begin(115200);

  pinMode(PIR_PIN, INPUT);
  pinMode(RELAY_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  pinMode(LED_YELLOW, OUTPUT);
  pinMode(LED_GREEN, OUTPUT);
  pinMode(BUTTON_PIN, INPUT_PULLUP);

  digitalWrite(RELAY_PIN, RELAY_ACTIVE_LOW ? HIGH : LOW);
  digitalWrite(BUZZER_PIN, LOW);
  digitalWrite(LED_RED, LOW);
  digitalWrite(LED_YELLOW, LOW);
  digitalWrite(LED_GREEN, HIGH);
  repellentState = false;

  Wire.begin(21, 22);
  oledReady = display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS);
  if (oledReady) {
    display.clearDisplay();
    display.setTextSize(1);
    display.setTextColor(SSD1306_WHITE);
    display.setCursor(0, 15);
    display.println("SMART MOSQUITO");
    display.setCursor(0, 30);
    display.println("SYSTEM STARTING...");
    display.display();
  }

  dht.begin();
  connectWiFi();
  configTime(GMT_OFFSET, DAYLIGHT_OFFSET, "pool.ntp.org", "time.google.com");

  // Konfigurasi sertifikat TLS + mTLS untuk MQTT
  tlsClient.setCACert(MQTT_CA_CERT);
  tlsClient.setCertificate(MQTT_CLIENT_CERT);
  tlsClient.setPrivateKey(MQTT_CLIENT_KEY);

  mqttClient.setServer(MQTT_HOST, MQTT_PORT);
  mqttClient.setBufferSize(1024);
  mqttClient.setCallback(onMqttMessage);

  Serial.println("System Started (MQTT mTLS + HTTP Fallback)");
}

void loop() {
  maintainWiFi();
  readSensors();
  handleButton();
  updateSystem();
  updateBuzzer();
  maintainMqtt();

  if (millis() - lastSyncAttempt >= SYNC_INTERVAL) {
    lastSyncAttempt = millis();
    if (mqttClient.connected()) {
      String payload = buildTelemetryJson();
      if (mqttClient.publish(TOPIC_TELEMETRY, payload.c_str(), false)) {
        buttonChangedPending = false;
        backendConnected = true;
      }
    } else {
      syncViaHttpFallback();
    }
  }

  if (millis() - lastDisplayUpdate >= DISPLAY_INTERVAL) {
    lastDisplayUpdate = millis();
    updateDisplay();
  }
}
