# Lab-4: Mosquitto Broker, ESP32 Pub/Sub, QoS & LWT
## Praktikum Minggu 6 — Teknologi IoT FT UNIB

---

## Struktur Folder

```
week-6/
├── docker-compose.yml              ← Jalankan broker Mosquitto 2.0
├── mosquitto/
│   ├── config/mosquitto.conf       ← Konfigurasi broker (listener, log, persistence)
│   ├── data/                       ← Data persistensi broker (auto-generated)
│   └── log/                        ← Log file broker
├── python_tools/
│   ├── requirements.txt            ← paho-mqtt>=2.1.0
│   ├── mqtt_monitor_sub.py         ← Subscriber monitor (wildcard, retained, persistent)
│   └── mqtt_device_sim.py          ← Simulator perangkat + LWT crash-test
├── esp32_wokwi/
│   ├── src/main.cpp                ← Kode ESP32 (DHT22, Soil, LED Pompa, LWT, C6)
│   ├── diagram.json                ← Skematik Wokwi
│   ├── wokwi.toml                  ← Konfigurasi Wokwi
│   └── platformio.ini              ← Build PlatformIO
└── docs/
    └── laporan-lab04-minggu-06.md  ← Template laporan + jawaban C1–C6
```

---

## Prasyarat

| Kebutuhan       | Versi / Keterangan                               |
|-----------------|--------------------------------------------------|
| Docker Desktop  | Sudah berjalan                                   |
| Python          | 3.10+                                            |
| paho-mqtt       | ≥ 2.1.0 (`pip install -r python_tools/requirements.txt`) |
| MQTT Explorer   | Download: https://mqtt-explorer.com/             |
| Wokwi (opsional)| https://wokwi.com — simulasi ESP32               |
| PlatformIO      | Untuk build ESP32 lokal (opsional)               |

---

## Langkah Praktikum

### Eksperimen 1 — Deploy Broker & Wildcard (25 menit)

**Terminal 1 — Jalankan broker:**
```bash
cd week-6
docker compose up
```

**Terminal 2 — Jalankan monitor subscriber:**
```bash
pip install -r python_tools/requirements.txt
python3 python_tools/mqtt_monitor_sub.py --topic "unib/rejang-lebong/kebun-kopi/#" --qos 2
```

Hubungkan **MQTT Explorer** ke `127.0.0.1:1883`.

---

### Eksperimen 2 — QoS 0, 1, dan 2 (35 menit)

Jalankan simulator secara bergantian, amati log broker di Terminal 1:

```bash
# QoS 0 — fire and forget (tidak ada ACK)
python3 python_tools/mqtt_device_sim.py --qos 0 --count 5

# QoS 1 — at least once (PUBLISH + PUBACK)
python3 python_tools/mqtt_device_sim.py --qos 1 --count 5

# QoS 2 — exactly once (PUBLISH + PUBREC + PUBREL + PUBCOMP)
python3 python_tools/mqtt_device_sim.py --qos 2 --count 5
```

Catat urutan paket kontrol ke **Tabel 3.1**.

---

### Eksperimen 3 — Retained & Crash LWT (40 menit)

```bash
# Simulasi crash setelah 15 detik (Keep-Alive=10s)
python3 python_tools/mqtt_device_sim.py --qos 1 --keepalive 10 --crash-after 15
```

- Catat `t_crash` dan `t_LWT` (waktu pesan offline muncul di subscriber).
- Hitung Δt dan bandingkan dengan 1,5 × 10 = **15 detik**.
- Restart `mqtt_monitor_sub.py` untuk melihat pesan **[RETAINED]** status offline.

---

### Eksperimen 4 — Persistent Session & Kendali ESP32 (50 menit)

**Step 1 — Subscriber Persistent:**
```bash
python3 python_tools/mqtt_monitor_sub.py --persistent --client-id tim01-sub --qos 1
```
Hentikan dengan `Ctrl+C`.

**Step 2 — Kirim 4 pesan saat subscriber offline:**
```bash
python3 python_tools/mqtt_device_sim.py --qos 1 --count 4
```

**Step 3 — Nyalakan ulang subscriber** dan amati apakah 4 pesan tertunda dikirim oleh broker.

**Step 4 — Uji QoS 0 (tidak diantrekan):**
```bash
python3 python_tools/mqtt_device_sim.py --qos 0 --count 4
```
Nyalakan subscriber, verifikasi pesan QoS 0 **tidak** masuk.

**Step 5 — Kendali LED via MQTT Explorer:**
Publish ke topik `unib/rejang-lebong/kebun-kopi/node-01/cmd/pump`:
- Payload `ON`  → LED pompa menyala
- Payload `OFF` → LED pompa mati

---

## Topik MQTT

| Topik                                                      | Arah      | QoS | Retain | Keterangan           |
|------------------------------------------------------------|-----------|-----|--------|----------------------|
| `unib/rejang-lebong/kebun-kopi/node-01/telemetry`         | Pub       | 1   | false  | Data sensor periodik |
| `unib/rejang-lebong/kebun-kopi/node-01/status`            | Pub + LWT | 1   | true   | Online/Offline       |
| `unib/rejang-lebong/kebun-kopi/node-01/cmd/pump`          | Sub       | 1   | false  | Kendali pompa        |
| `unib/rejang-lebong/kebun-kopi/node-01/alert`             | Pub (C6)  | 1   | false  | Darurat tanah kering |

---

## Catatan Keamanan

> ⚠️ Konfigurasi `allow_anonymous true` **hanya** untuk laboratorium lokal.  
> Di produksi wajib gunakan TLS (port 8883) + `password_file` + ACL.
