#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>
#include <DHT.h>

// Konfigurasi Wi-Fi (Wokwi-GUEST untuk simulator Wokwi)
const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASS = "";

// Ganti dengan host tunnel (cloudflared) atau IP lokal saat memakai Wokwi Private Gateway
const char* SERVER_HOST = "host.wokwi.internal";
const uint16_t SERVER_PORT = 8000;
const char* NODE_ID = "esp32-bengkulu-01";

// Pinout perangkat keras sesuai panduan praktikum
constexpr int PIN_DHT = 4;
constexpr int PIN_WATER_POT = 34;
constexpr int PIN_PUMP_LED = 26;
constexpr int PIN_OVERRIDE_BTN = 15;

DHT dht(PIN_DHT, DHT22);
WebSocketsClient webSocket;

bool pumpState = false;
unsigned long seqCounter = 1;
unsigned long lastTelemetryMs = 0;
constexpr unsigned long TELEMETRY_INTERVAL_MS = 3000;

// Debounce non-blocking untuk tombol Manual Pump Override (GPIO 15)
int lastBtnReading = HIGH;
int stableBtnState = HIGH;
unsigned long lastDebounceMs = 0;
constexpr unsigned long DEBOUNCE_DELAY_MS = 50;

void applyPumpState(bool on) {
  pumpState = on;
  digitalWrite(PIN_PUMP_LED, pumpState ? HIGH : LOW);
  Serial.printf("[POMPA] Status berubah menjadi: %s\n", pumpState ? "ON" : "OFF");
}

void onWebSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
  if (type == WStype_CONNECTED) {
    Serial.println("[WS] Terhubung ke server FastAPI!");
  } else if (type == WStype_DISCONNECTED) {
    Serial.println("[WS] Koneksi terputus dari server.");
  } else if (type == WStype_TEXT) {
    JsonDocument doc;
    if (!deserializeJson(doc, payload, length) && strcmp(doc["type"] | "", "ACTUATOR_CMD") == 0) {
      bool targetOn = strcmp(doc["pump_state"] | "OFF", "ON") == 0;
      applyPumpState(targetOn);

      JsonDocument ack;
      ack["type"] = "ACK";
      ack["node_id"] = NODE_ID;
      ack["pump_state"] = pumpState ? "ON" : "OFF";
      String ackStr;
      serializeJson(ack, ackStr);
      webSocket.sendTXT(ackStr);
    }
  }
}

void sendTelemetryHttp(float temp, float hum, float waterCm) {
  if (WiFi.status() != WL_CONNECTED) return;

  HTTPClient http;
  http.begin(String("http://") + SERVER_HOST + ":" + SERVER_PORT + "/api/v1/telemetry");
  http.addHeader("Content-Type", "application/json");
  http.setTimeout(3000);

  JsonDocument doc;
  doc["node_id"] = NODE_ID;
  doc["seq"] = seqCounter;
  doc["temp_c"] = temp;
  doc["hum_pct"] = hum;
  doc["water_level_cm"] = waterCm;
  doc["pump_state"] = pumpState ? "ON" : "OFF";

  String body;
  serializeJson(doc, body);
  int code = http.POST(body);
  Serial.printf("[HTTP POST #%lu] Kode=%d Payload=%u B\n", seqCounter, code, body.length());
  http.end();
}

void sendTelemetryWs(float temp, float hum, float waterCm) {
  if (!webSocket.isConnected()) return;

  JsonDocument doc;
  doc["node_id"] = NODE_ID;
  doc["seq"] = seqCounter;
  doc["temp_c"] = temp;
  doc["hum_pct"] = hum;
  doc["water_level_cm"] = waterCm;
  doc["pump_state"] = pumpState ? "ON" : "OFF";

  String body;
  serializeJson(doc, body);
  webSocket.sendTXT(body);
  Serial.printf("[WS SEND #%lu] Payload=%u B\n", seqCounter, body.length());
}

void handleManualOverrideButton() {
  int reading = digitalRead(PIN_OVERRIDE_BTN);
  if (reading != lastBtnReading) {
    lastDebounceMs = millis();
  }
  if ((millis() - lastDebounceMs) > DEBOUNCE_DELAY_MS) {
    if (reading != stableBtnState) {
      stableBtnState = reading;
      if (stableBtnState == LOW) {
        applyPumpState(!pumpState);
        Serial.println("[OVERRIDE] Tombol GPIO 15 ditekan -> respons instan non-blocking!");
      }
    }
  }
  lastBtnReading = reading;
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_PUMP_LED, OUTPUT);
  pinMode(PIN_OVERRIDE_BTN, INPUT_PULLUP);
  applyPumpState(false);

  dht.begin();

  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.print("Menghubungkan ke Wi-Fi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(250);
    Serial.print(".");
  }
  Serial.printf("\nWi-Fi terhubung! IP: %s\n", WiFi.localIP().toString().c_str());

  webSocket.begin(SERVER_HOST, SERVER_PORT, String("/ws/device/") + NODE_ID);
  webSocket.onEvent(onWebSocketEvent);
  webSocket.setReconnectInterval(3000);
  webSocket.enableHeartbeat(15000, 3000, 2);
}

void loop() {
  webSocket.loop();
  handleManualOverrideButton();

  unsigned long now = millis();
  if (now - lastTelemetryMs >= TELEMETRY_INTERVAL_MS) {
    lastTelemetryMs = now;

    float temp = dht.readTemperature();
    float hum = dht.readHumidity();
    if (isnan(temp)) temp = 28.5;
    if (isnan(hum)) hum = 75.0;

    int rawAdc = analogRead(PIN_WATER_POT);
    float waterCm = (rawAdc / 4095.0f) * 200.0f;

    if (seqCounter % 2 == 1) {
      sendTelemetryHttp(temp, hum, waterCm);
    } else {
      sendTelemetryWs(temp, hum, waterCm);
    }
    seqCounter++;
  }
}
