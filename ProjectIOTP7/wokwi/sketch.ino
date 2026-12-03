/*
 * Lab-5 Minggu 7: CoAP Client dengan ESP32
 * - Simulasi sensor water level & battery
 * - LED indicator untuk status
 */

#include <WiFi.h>
#include <WiFiUdp.h>
#include <ArduinoJson.h>

// WiFi Configuration (Wokwi Guest)
const char* ssid = "Wokwi-GUEST";
const char* password = "";

// CoAP Server (ganti dengan IP server Anda)
const char* coapServer = "192.168.1.100";
const int coapPort = 5683;

// Pin Definitions
#define LED_RED 2
#define LED_GREEN 5
#define BUZZER_PIN 18

// Sensor Variables
float waterLevel = 0.0;
float batteryVoltage = 3.7;
int batteryPercentage = 85;
float lowBattThreshold = 3.3;

// UDP Client
WiFiUDP udp;

unsigned long lastSendTime = 0;
const long sendInterval = 3000;

void setup() {
  Serial.begin(115200);
  delay(1000);
  
  pinMode(LED_RED, OUTPUT);
  pinMode(LED_GREEN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  
  Serial.println("\n=== Lab-5 CoAP Client ESP32 ===");
  Serial.print("Connecting to WiFi...");
  
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi Connected!");
  Serial.print("IP Address: ");
  Serial.println(WiFi.localIP());
  
  // Blink LED on connect
  for (int i = 0; i < 3; i++) {
    digitalWrite(LED_GREEN, HIGH);
    delay(100);
    digitalWrite(LED_GREEN, LOW);
    delay(100);
  }
}

void loop() {
  unsigned long currentTime = millis();
  
  if (currentTime - lastSendTime >= sendInterval) {
    lastSendTime = currentTime;
    
    // Simulate sensor readings
    waterLevel = 115.0 + random(0, 550) / 10.0;
    batteryVoltage = 3.0 + random(0, 120) / 100.0;
    batteryPercentage = (int)((batteryVoltage - 2.8) / 1.4 * 100);
    batteryPercentage = constrain(batteryPercentage, 0, 100);
    
    // Print sensor data
    Serial.printf("[SENSOR] Water: %.1f cm, Battery: %.2fV (%d%%)\n", 
                  waterLevel, batteryVoltage, batteryPercentage);
    
    // Check battery warning
    if (batteryVoltage < lowBattThreshold) {
      digitalWrite(LED_RED, HIGH);
      Serial.println("[WARNING] Low Battery!");
    } else {
      digitalWrite(LED_RED, LOW);
    }
    
    // Blink green LED
    digitalWrite(LED_GREEN, HIGH);
    delay(100);
    digitalWrite(LED_GREEN, LOW);
  }
  
  delay(100);
}
