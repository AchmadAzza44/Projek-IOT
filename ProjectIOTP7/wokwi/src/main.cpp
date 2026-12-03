/* ============================================================
   Lab-5 IoT UNIB — Minggu 7 : Firmware ESP32 CoAP Client
   ------------------------------------------------------------
   1. WiFi station  -> Wokwi Gateway (SSID Wokwi-GUEST)
   2. Klien CoAP    -> POST CON telemetri  -> sensor/water
                       GET  CON status air -> sensor/water
                       GET  CON baterai   -> sensor/battery (C6)
   3. OLED SSD1306  -> IP, RTT, jumlah kirim, bar level air
   4. Alarm lokal   -> LED merah + buzzer saat water_cm > 150
   5. Tombol        -> ACK (mute alarm), MODE (interval 5/10/2 s)

   Server CoAP = kontainer Docker "coap-server" (aiocoap, UDP 5683).
   Library    : CoAP-simple (vendored di lib/CoAP-simple).
   ============================================================ */

#include <Arduino.h>
#include <WiFi.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <WiFiUdp.h>
#include <coap-simple.h>

// ---------------- KONFIG (override via platformio.ini) -----------
#ifndef WIFI_SSID
  #define WIFI_SSID "Wokwi-GUEST"
#endif
#ifndef WIFI_PASS
  #define WIFI_PASS ""
#endif
#ifndef COAP_SERVER_IP
  #define COAP_SERVER_IP "192.168.1.5"
#endif
#ifndef COAP_SERVER_PORT
  #define COAP_SERVER_PORT 5683
#endif

// ---------------- PIN & KONSTANTA --------------------------------
#define OLED_SDA    21
#define OLED_SCL    22
#define OLED_ADDR   0x3C
#define LED_TX      5      // biru  — indikator TX CoAP
#define LED_ALARM   4      // merah — alarm banjir
#define LED_OK      2      // hijau — respons diterima / normal
#define BUZZER_PIN  18
#define BTN_ACK     15
#define BTN_MODE    16

#define ALARM_THRESHOLD_CM 150.0

Adafruit_SSD1306 display(128, 64, &Wire, -1);

WiFiUDP coapUdp;
Coap coap(coapUdp);
IPAddress coapServer;

// ---------------- STATE ------------------------------------------
volatile bool  flagAck  = false;
volatile bool  flagMode = false;
volatile unsigned long lastIntr[2] = {0, 0};

float   waterCm    = 0.0;    // level air yang dilaporkan server
float   simulatedCm = 120.0; // sumber telemetri lokal (sensor virtual)
int     seqSend    = 0;
int     ackRttMs   = -1;
int     sendIntervalMs = 5000;
int     modeCycle  = 0;
bool    alarmActive = false, alarmMuted = false;
unsigned long tSent = 0;
bool    awaitingAck = false;

// ---------------- ISR (debounce 250 ms) -------------------------
void IRAM_ATTR isrAck() {
  unsigned long t = millis();
  if (t - lastIntr[0] > 250) { flagAck = true;  lastIntr[0] = t; }
}
void IRAM_ATTR isrMode() {
  unsigned long t = millis();
  if (t - lastIntr[1] > 250) { flagMode = true; lastIntr[1] = t; }
}

// ---------------- Callback respons CoAP -------------------------
void coapResponse(CoapPacket &packet, IPAddress ip, int port) {
  if (awaitingAck) {                      // RTT CON -> respons
    ackRttMs = (int)(millis() - tSent);
    awaitingAck = false;
  }

  char p[96] = {0};
  size_t len = packet.payloadlen < sizeof(p) - 1 ? packet.payloadlen : sizeof(p) - 1;
  memcpy(p, packet.payload, len);

  // Respons GET sensor/water: {"seq":N,"water_cm":X.X,...}
  int idx = -1;
  for (size_t i = 0; i + 9 < len; i++) {
    if (strncmp(p + i, "water_cm", 8) == 0) { idx = (int)i; break; }
  }
  if (idx >= 0) {
    waterCm = atof(p + idx + 9);          // lompat "water_cm":
    if (waterCm > ALARM_THRESHOLD_CM) { alarmActive = true;  alarmMuted = false; }
    else                              { alarmActive = false; alarmMuted = false; }
  }

  digitalWrite(LED_OK, HIGH);            // hijau: respons diterima
  Serial.printf("[CoAP] <- %s\n", p);
}

// ---------------- OLED -------------------------------------------
void oledShow() {
  static unsigned long t = 0;
  if (millis() - t < 250) return;         // refresh 4 Hz — hemat CPU
  t = millis();

  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);

  display.setCursor(0, 0);
  display.printf("CoAP-Client  %s  %2ds",
                 WiFi.status() == WL_CONNECTED ? "WIFI" : "----",
                 sendIntervalMs / 1000);
  display.drawLine(0, 10, 127, 10, SSD1306_WHITE);

  display.setCursor(0, 14);
  display.printf("IP : %s", WiFi.localIP().toString().c_str());
  display.setCursor(0, 24);
  display.printf("Srv: %s:%d", coapServer.toString().c_str(), COAP_SERVER_PORT);
  display.setCursor(0, 34);
  display.printf("TX#%d  RTT:%dms  %s", seqSend, ackRttMs,
                 alarmActive ? (alarmMuted ? "MUTE" : "ALM!") : "ok");

  // Bar level air 0..200 cm
  int barW = (int)(constrain(waterCm, 0, 200) / 200.0 * 126);
  display.drawRect(0, 45, 128, 10, SSD1306_WHITE);
  display.fillRect(1, 46, barW, 8, SSD1306_WHITE);
  display.setCursor(0, 57);
  display.printf("W:%5.1fcm  #%.1f%%", waterCm,
                 (WiFi.status() == WL_CONNECTED) ? WiFi.RSSI() / -10.0 : 0.0);
  display.display();
}

// ---------------- SETUP -------------------------------------------
void setup() {
  Serial.begin(115200);
  delay(300);

  pinMode(LED_TX, OUTPUT);
  pinMode(LED_ALARM, OUTPUT);
  pinMode(LED_OK, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(BTN_ACK, INPUT_PULLUP);        // tekan -> LOW (lihat diagram.json)
  pinMode(BTN_MODE, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(BTN_ACK),  isrAck,  FALLING);
  attachInterrupt(digitalPinToInterrupt(BTN_MODE), isrMode, FALLING);

  Wire.begin(OLED_SDA, OLED_SCL);
  if (display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR)) {
    display.clearDisplay();
    display.setCursor(0, 0);
    display.println("CoAP Client ESP32");
    display.println("Minggu-7 Lab-5 UNIB");
    display.display();
  }

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.printf("[WiFi] Menghubungkan ke \"%s\"", WIFI_SSID);
  unsigned long t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 20000) {
    delay(250);
    digitalWrite(LED_TX, !digitalRead(LED_TX));
    Serial.print(".");
  }
  digitalWrite(LED_TX, LOW);
  if (WiFi.status() == WL_CONNECTED)
    Serial.printf("\n[WiFi] OK  IP=%s  RSSI=%d dBm\n",
                  WiFi.localIP().toString().c_str(), WiFi.RSSI());
  else
    Serial.println("\n[WiFi] GAGAL (Wokwi Gateway aktif? npx wokwi-gateway)");

  coapServer.fromString(COAP_SERVER_IP);
  coap.response(coapResponse);
  coap.start();                          // bind UDP 5683
  Serial.printf("[CoAP] Target udp://%s:%d\n", COAP_SERVER_IP, COAP_SERVER_PORT);
}

// ---------------- LOOP --------------------------------------------
void loop() {
  coap.loop();                            // WAJIB: proses paket UDP masuk

  // --- Tombol ACK: mute alarm ---
  if (flagAck) {
    flagAck = false;
    if (alarmActive) { alarmMuted = true; Serial.println("[BTN] Alarm di-mute"); }
  }

  // --- Tombol MODE: interval kirim 5 -> 10 -> 2 detik ---
  if (flagMode) {
    flagMode = false;
    sendIntervalMs = (sendIntervalMs == 5000) ? 10000
                   : (sendIntervalMs == 10000) ? 2000 : 5000;
    Serial.printf("[BTN] Interval kirim => %d ms\n", sendIntervalMs);
  }

  // --- Alarm lokal ---
  digitalWrite(LED_ALARM, alarmActive && !alarmMuted);
  digitalWrite(BUZZER_PIN, alarmActive && !alarmMuted && (millis() % 600 < 300));

  // --- Telemetri periodik ---
  static unsigned long tSend = 0;
  if (millis() - tSend >= (unsigned long)sendIntervalMs) {
    tSend = millis();
    modeCycle++;

    // Sensor virtual: random walk 110..175 cm
    simulatedCm += random(-40, 60) / 10.0;
    simulatedCm  = constrain(simulatedCm, 110.0, 175.0);
    seqSend++;

    char payload[80];
    snprintf(payload, sizeof(payload),
             "{\"device\":\"esp32-01\",\"seq\":%d,\"water_cm\":%.1f}",
             seqSend, simulatedCm);

    digitalWrite(LED_TX, HIGH);          // biru: sedang TX
    digitalWrite(LED_OK, LOW);
    tSent = millis();
    awaitingAck = true;

    // 1) POST CON telemetri ke sensor/water (RFC 7252)
    coap.send(coapServer, COAP_SERVER_PORT, "sensor/water",
              COAP_CON, COAP_POST, NULL, 0,
              (const uint8_t *)payload, strlen(payload),
              COAP_APPLICATION_JSON);

    // 2) GET CON status air (server push-observe-nya juga dari sini)
    coap.get(coapServer, COAP_SERVER_PORT, "sensor/water");

    // 3) Tiap siklus ke-3: GET baterai (C6)
    if (modeCycle % 3 == 0)
      coap.get(coapServer, COAP_SERVER_PORT, "sensor/battery");

    Serial.printf("[TX] #%d %s\n", seqSend, payload);
    digitalWrite(LED_TX, LOW);
  }

  oledShow();
  delay(10);
}
