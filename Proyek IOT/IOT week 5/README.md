# Lab-3: HTTP/REST (FastAPI), WebSocket Full-Duplex & Wireshark

Proyek lengkap untuk memenuhi seluruh ceklis **Praktikum Minggu Ke-5 Teknologi IoT (FT UNIB)**.

## Struktur Direktori
- `backend/main.py` — Server FastAPI + Pydantic (`201`/`422`), WebSocket `/ws/device/{node_id}` & `/ws/dashboard`, Dashboard HTML, endpoint `GET /latest`, `GET /api/v1/stats` (C6a), dan `AUTO_FLOOD_GUARD` (C6b).
- `backend/requirements.txt` & `docker-compose.yml` — Dependensi Python & kontainerisasi.
- `simulated_esp32_client.py` — Simulator lokal Python (`seq` ganjil via HTTP POST, `seq` genap via WebSocket, plus penerima `[WS-PUSH]` + `ACK`).
- `esp32_wokwi/` — Proyek PlatformIO & Wokwi (`src/main.cpp`, `platformio.ini`, `diagram.json`, `wokwi.toml`) dengan `http.setTimeout(3000)`, `webSocket.loop()`, `enableHeartbeat(15000, 3000, 2)`, dan tombol override non-blocking GPIO 15.
- `docs/laporan-lab03-minggu-05.md` — Lembar pengamatan Tabel 3.1–3.2 dan jawaban analisis C1–C6.
- `tests/test_lab05.py` — Pengujian otomatis seluruh fungsionalitas backend.

## Cara Menjalankan

### 1. Menjalankan Server FastAPI (Mode Lokal)
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
Buka:
- Dashboard Web: `http://127.0.0.1:8000/`
- Swagger UI: `http://127.0.0.1:8000/docs`

*(Alternatif Docker: jalankan `docker compose up --build` di folder induk).*

### 2. Menjalankan Simulator Lokal & Wireshark
1. Buka **Wireshark**, pilih antarmuka **Loopback** (`lo0` / `Npcap Loopback`), lalu pasang display filter:
   ```
   tcp.port == 8000 && (http || websocket)
   ```
2. Di terminal kedua, jalankan simulator selama 30 detik:
   ```bash
   python3 simulated_esp32_client.py
   ```
3. Tekan tombol **Nyalakan Pompa** / **Matikan Pompa** di dashboard browser untuk melihat `[WS-PUSH]` dan `ACK`.
4. Untuk menguji **Auto-Flood Guard** (`water_level_cm >= 150.0`), jalankan:
   ```bash
   python3 simulated_esp32_client.py --test-flood
   ```

### 3. Simulasi ESP32 di Wokwi / PlatformIO
1. Muat folder `esp32_wokwi/` ke VS Code (PlatformIO + ekstensi Wokwi).
2. Jika memakai Wokwi web/cloud, arahkan `SERVER_HOST` ke tunnel publik (`cloudflared`) atau gunakan **Wokwi Private Gateway** agar terhubung ke server lokal Anda.
3. Tekan tombol biru **Manual Pump (GPIO 15)** untuk membuktikan LED merah **(GPIO 26)** merespons instan tanpa memblokir `webSocket.loop()`.
