# Smart Mosquito Repellent IoT Platform

Sistem monitoring dan pengendalian obat nyamuk otomatis berbasis **ESP32** dengan arsitektur IoT komersial:

- **Protokol Ganda**: **MQTT over TLS/mTLS (port 8883)** untuk komunikasi ESP32 $\leftrightarrow$ Mosquitto $\leftrightarrow$ FastAPI + **WebSocket (`/ws/status`)** untuk pembaruan real-time ke browser + **HTTP/HTTPS RESTful API** sebagai kontrol & fallback.
- **OpenAPI 3.1.0**: Dokumentasi interaktif otomatis di `/docs`, `/redoc`, dan `/openapi.json`.
- **Basis Data Time-Series & NoSQL**: **MongoDB 7** (`sensor_readings` menggunakan Time-Series Collection + koleksi dokumen NoSQL untuk `device_state`, `schedules`, `activity_logs`, dan `alerts`), serta fallback SQLite untuk pengujian lokal tanpa Docker.
- **Enkripsi TLS/mTLS & Autentikasi**:
  - Mutual TLS (CA + sertifikat klien untuk ESP32 & backend) + username/password pada Mosquitto.
  - HTTPS TLS + WSS reverse proxy pada Nginx.
  - HMAC-signed Bearer token authentication pada endpoint kontrol admin FastAPI.
- **Real-Time Alerting & Analitik Data**:
  - Alert engine otomatis untuk suhu tinggi, kelembapan tinggi, lonjakan gerakan PIR, dan perangkat offline.
  - **Mosquito Risk Index (0–100)**, statistik suhu/kelembapan (`min`, `max`, `avg`, `stdDev`), jam puncak gerakan PIR, dan rekomendasi jadwal `AUTO`.
- **Deployment Berbasis Docker Compose**: Orkestrasi lengkap `mongodb`, `mosquitto`, `backend`, dan `frontend`.

## Cara Menjalankan dengan Docker Compose

1. Generate sertifikat TLS/mTLS (ganti IP LAN PC Anda):
   ```powershell
   .\scripts\generate-certs.ps1 -LanIp 192.168.1.100
   ```
2. Buat password Mosquitto:
   ```powershell
   docker run --rm -v "${PWD}\mosquitto\config:/mosquitto/config" eclipse-mosquitto:2.0 mosquitto_passwd -b -c /mosquitto/config/passwd smr_backend smr_mqtt_pass_change_me
   docker run --rm -v "${PWD}\mosquitto\config:/mosquitto/config" eclipse-mosquitto:2.0 mosquitto_passwd -b /mosquitto/config/passwd esp32_smr_001 esp32_mqtt_pass_change_me
   ```
3. Jalankan seluruh stack:
   ```powershell
   docker compose up -d --build
   ```
4. Akses Dashboard HTTPS di `https://localhost` dan dokumentasi OpenAPI 3.1 di `https://localhost/docs`.

## Cara Menjalankan Lokal Tanpa Docker (Development)

- **Backend FastAPI**:
  ```powershell
  cd backend
  pip install -r requirements.txt
  uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
  ```
- **Frontend Vite**:
  ```powershell
  npm install
  npm run dev
  ```
- **Firmware ESP32**: Buka [smart_mosquito_esp32.ino](file:///e:/nyamuk/firmware/smart_mosquito_esp32/smart_mosquito_esp32.ino) di Arduino IDE, isi `WIFI_SSID`, `WIFI_PASSWORD`, `MQTT_HOST` / `API_SYNC_URL`, dan sertifikat dari folder `certs/`, lalu upload ke **ESP32 DevKit V1**.
