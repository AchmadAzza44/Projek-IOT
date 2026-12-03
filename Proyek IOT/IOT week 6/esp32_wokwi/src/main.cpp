/*
 * main.cpp
 * =========
 * Praktikum Minggu 6 — Teknologi IoT FT UNIB
 * Lab-4: ESP32 MQTT Pub/Sub + LWT + Retained + C6 (Auto Alert Kering)
 *
 * Wokwi Hardware:
 *   ESP32 DevKit v1
 *   DHT22              → GPIO 4   (pin SDA di diagram)
 *   Potensiometer      → GPIO 34  (simulasi sensor lengas tanah)
 *   LED biru + R 220Ω  → GPIO 26  (simulasi pompa irigasi)
 *
 * Topik MQTT:
 *   unib/rejang-lebong/kebun-kopi/node-01/telemetry  ← PUBLISH
 *   unib/rejang-lebong/kebun-kopi/node-01/status     ← LWT + online (Retained)
 *   unib/rejang-lebong/kebun-kopi/node-01/cmd/pump   ← SUBSCRIBE
 *   unib/rejang-lebong/kebun-kopi/node-01/alert      ← PUBLISH C6
 *
 * Broker: broker.hivemq.com:1883  (publik, tanpa auth — cocok untuk Wokwi)
 * Pantau via MQTT Explorer → sambung ke broker.hivemq.com port 1883
 */

#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>
#include <ArduinoJson.h>

// ── Wi-Fi ────────────────────────────────────────────────────────────────────
const char* WIFI_SSID     = "Wokwi-GUEST";
const char* WIFI_PASSWORD = "";

// ── Broker MQTT ──────────────────────────────────────────────────────────────
const char* MQTT_BROKER = "broker.hivemq.com";
const int   MQTT_PORT   = 1883;

// ── Identitas node ───────────────────────────────────────────────────────────
// GANTI group_id jika bentrok dengan kelompok lain di broker publik
const char* GROUP_ID = "rejang-lebong";
const char* KEBUN_ID = "kebun-kopi";
const char* NODE_ID  = "node-01";

// ── Pin ──────────────────────────────────────────────────────────────────────
#define PIN_DHT       4
#define PIN_SOIL      34
#define PIN_LED_PUMP  26
#define DHT_TYPE      DHT22

// ── Waktu ────────────────────────────────────────────────────────────────────
#define INTERVAL_MS        5000UL   // kirim telemetri tiap 5 detik
#define RECONNECT_MS       5000UL   // coba reconnect tiap 5 detik
#define SOIL_ALERT_PCT     30.0f    // C6: alert jika lengas tanah < 30%

// ── Objek ────────────────────────────────────────────────────────────────────
DHT          dht(PIN_DHT, DHT_TYPE);
WiFiClient   wifiClient;
PubSubClient mqttClient(wifiClient);

// ── Topik (diisi di setup) ───────────────────────────────────────────────────
char tTelemetry[96];
char tStatus[96];
char tCmdPump[96];
char tAlert[96];
char clientId[48];

// ── State ────────────────────────────────────────────────────────────────────
unsigned long lastTelemetryMs  = 0;
unsigned long lastReconnectMs  = 0;
int           msgSeq           = 0;
bool          pumpOn           = false;

// ── Deklarasi fungsi ─────────────────────────────────────────────────────────
void connectWifi();
bool mqttReconnect();
void publishTelemetry();
void mqttCallback(char* topic, byte* payload, unsigned int len);

// =============================================================================
void setup() {
  Serial.begin(115200);
  delay(300);

  Serial.println("\n========================================");
  Serial.println("  Praktikum IoT Minggu 6  —  ESP32 MQTT");
  Serial.println("========================================");

  pinMode(PIN_LED_PUMP, OUTPUT);
  digitalWrite(PIN_LED_PUMP, LOW);
  dht.begin();

  // Susun topik
  snprintf(tTelemetry, sizeof(tTelemetry), "unib/%s/%s/%s/telemetry", GROUP_ID, KEBUN_ID, NODE_ID);
  snprintf(tStatus,    sizeof(tStatus),    "unib/%s/%s/%s/status",    GROUP_ID, KEBUN_ID, NODE_ID);
  snprintf(tCmdPump,   sizeof(tCmdPump),   "unib/%s/%s/%s/cmd/pump",  GROUP_ID, KEBUN_ID, NODE_ID);
  snprintf(tAlert,     sizeof(tAlert),     "unib/%s/%s/%s/alert",     GROUP_ID, KEBUN_ID, NODE_ID);
  snprintf(clientId,   sizeof(clientId),   "unib-%s-%s-%04X",
           GROUP_ID, NODE_ID, (uint16_t)(ESP.getEfuseMac() & 0xFFFF));

  Serial.printf("  Client ID   : %s\n", clientId);
  Serial.printf("  Telemetri   : %s\n", tTelemetry);
  Serial.printf("  Status/LWT  : %s\n", tStatus);
  Serial.printf("  Cmd Pump    : %s\n", tCmdPump);
  Serial.printf("  Alert (C6)  : %s\n\n", tAlert);

  connectWifi();

  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
  mqttClient.setCallback(mqttCallback);
  mqttClient.setBufferSize(512);
}

// =============================================================================
void loop() {
  if (!mqttClient.connected()) {
    unsigned long now = millis();
    if (now - lastReconnectMs >= RECONNECT_MS) {
      lastReconnectMs = now;
      mqttReconnect();
    }
  } else {
    mqttClient.loop();

    unsigned long now = millis();
    if (now - lastTelemetryMs >= INTERVAL_MS) {
      lastTelemetryMs = now;
      publishTelemetry();
    }
  }
}

// =============================================================================
// publishTelemetry — baca DHT22 + potensiometer, kirim JSON
// =============================================================================
void publishTelemetry() {
  float suhu     = dht.readTemperature();
  float lembab   = dht.readHumidity();
  int   rawSoil  = analogRead(PIN_SOIL);
  // Potensiometer penuh kiri = basah (ADC rendah), penuh kanan = kering (ADC tinggi)
  float soil     = 100.0f - ((float)rawSoil / 4095.0f * 100.0f);

  if (isnan(suhu) || isnan(lembab)) {
    Serial.println("[WARN] DHT22 gagal dibaca");
    return;
  }

  msgSeq++;

  // Payload telemetri
  StaticJsonDocument<256> doc;
  doc["node_id"]           = NODE_ID;
  doc["seq"]               = msgSeq;
  doc["suhu_c"]            = round(suhu  * 100.0f) / 100.0f;
  doc["kelembaban_pct"]    = round(lembab * 10.0f)  / 10.0f;
  doc["soil_moisture_pct"] = round(soil  * 10.0f)   / 10.0f;
  doc["pompa_aktif"]       = pumpOn;

  char buf[256];
  serializeJson(doc, buf);

  bool ok = mqttClient.publish(tTelemetry, buf, false);
  Serial.printf("[%5lus] PUBLISH seq=%d %s\n", millis() / 1000, msgSeq, ok ? "OK" : "GAGAL");
  Serial.printf("          suhu=%.1fC  lembab=%.1f%%  tanah=%.1f%%  pompa=%s\n",
                suhu, lembab, soil, pumpOn ? "ON" : "OFF");

  // ── C6: Peringatan kering otomatis ───────────────────────────────────────
  if (soil < SOIL_ALERT_PCT) {
    StaticJsonDocument<128> alertDoc;
    alertDoc["node_id"]           = NODE_ID;
    alertDoc["alert"]             = "TANAH_KERING";
    alertDoc["soil_moisture_pct"] = round(soil * 10.0f) / 10.0f;

    char alertBuf[128];
    serializeJson(alertDoc, alertBuf);
    mqttClient.publish(tAlert, alertBuf, false);   // retain=false sesuai C6
    Serial.printf("  [C6] ALERT TANAH_KERING → %s\n", tAlert);

    // Nyalakan pompa lokal meskipun tidak ada perintah dari server
    if (!pumpOn) {
      pumpOn = true;
      digitalWrite(PIN_LED_PUMP, HIGH);
      Serial.println("  [C6] Pompa DINYALAKAN otomatis (tanah kering)");
    }
  }
}

// =============================================================================
// mqttReconnect — daftarkan LWT pada setiap CONNECT
// =============================================================================
bool mqttReconnect() {
  Serial.print("[MQTT] Connecting...");

  // LWT payload
  StaticJsonDocument<128> lwtDoc;
  lwtDoc["node_id"] = NODE_ID;
  lwtDoc["status"]  = "offline";
  lwtDoc["reason"]  = "lwt";
  char lwtBuf[128];
  serializeJson(lwtDoc, lwtBuf);

  // connect(clientId, willTopic, willQoS, willRetain, willMsg)
  if (mqttClient.connect(clientId, tStatus, 1, true, lwtBuf)) {
    Serial.println(" OK");

    // Publish status ONLINE retained
    StaticJsonDocument<64> onDoc;
    onDoc["node_id"] = NODE_ID;
    onDoc["status"]  = "online";
    char onBuf[64];
    serializeJson(onDoc, onBuf);
    mqttClient.publish(tStatus, onBuf, true);    // retain=true

    // Subscribe perintah pompa (QoS 1)
    mqttClient.subscribe(tCmdPump, 1);
    Serial.printf("  Subscribe → %s\n", tCmdPump);
    return true;
  }

  Serial.printf(" GAGAL state=%d\n", mqttClient.state());
  return false;
}

// =============================================================================
// mqttCallback — terima payload "ON" / "OFF" dari MQTT Explorer
// =============================================================================
void mqttCallback(char* topic, byte* payload, unsigned int len) {
  String msg = "";
  for (unsigned int i = 0; i < len; i++) msg += (char)payload[i];
  msg.trim();

  Serial.printf("[CMD] topic=%s  payload=%s\n", topic, msg.c_str());

  if (String(topic) == String(tCmdPump)) {
    if (msg.equalsIgnoreCase("ON")) {
      pumpOn = true;
      digitalWrite(PIN_LED_PUMP, HIGH);
      Serial.println("  Pompa ON  (via MQTT)");
    } else if (msg.equalsIgnoreCase("OFF")) {
      pumpOn = false;
      digitalWrite(PIN_LED_PUMP, LOW);
      Serial.println("  Pompa OFF (via MQTT)");
    }
  }
}

// =============================================================================
// connectWifi
// =============================================================================
void connectWifi() {
  Serial.printf("[WiFi] Connecting to %s", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) {
    delay(500);
    Serial.print(".");
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("\n[WiFi] Connected! IP=%s\n\n", WiFi.localIP().toString().c_str());
  } else {
    Serial.println("\n[WiFi] GAGAL — cek SSID/password");
  }
}
