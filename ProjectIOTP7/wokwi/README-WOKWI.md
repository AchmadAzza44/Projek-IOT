# Simulasi Wokwi — ESP32 CoAP Client (Lab-5 Minggu 7)

ESP32 bertindak sebagai **klien CoAP**: POST telemetri level air (CON),
GET status air + baterai, lalu menampilkan RTT dan level air di OLED.
Alarm lokal (LED merah + buzzer) menyala saat `water_cm > 150`.

## File

| File | Fungsi |
|---|---|
| `diagram.json` | ESP32 DevKit v1, OLED SSD1306 (I2C 21/22), LED TX(biru/GPIO5), Alarm(merah/GPIO4), OK(hijau/GPIO2), buzzer (GPIO18), tombol ACK (GPIO15) & MODE (GPIO16) — tombol menarik pin ke **GND** (INPUT_PULLUP) |
| `src/main.cpp` | Firmware klien CoAP |
| `lib/CoAP-simple/` | Library CoAP (vendored — 2 file, tanpa registry) |
| `platformio.ini` | Build + `COAP_SERVER_IP` |
| `wokwi.toml` | Ekstensi Wokwi for VS Code |
| `libraries.txt` | Untuk mode Wokwi Web (Arduino) |

## Arsitektur

```
[Wokwi ESP32] --WiFi virtual--> [Wokwi Gateway di PC] --LAN--> [Docker coap-server :5683/udp]
      |                                                                   |
      OLED/LED/buzzer/tombol                                aiocoap + Observe RFC 7641
```

## Langkah

### 1. Server CoAP harus jalan

```powershell
cd D:\projects\Muski7os\ProjectIOT
docker compose up -d --build
```

### 2. Cari IP LAN komputer

```powershell
ipconfig    # ambil "IPv4 Address", mis. 192.168.1.5
```

### 3. Set IP di `platformio.ini`

```ini
build_flags =
  -DCOAP_SERVER_IP=\"192.168.1.5\"   ; <- IP Anda
```

### 4. Build

```powershell
cd D:\projects\Muski7os\ProjectIOT\wokwi
pio run
```

### 5. Wokwi Gateway (biarkan terminal ini berjalan)

```powershell
npx wokwi-gateway
```

SSID virtual-nya `Wokwi-GUEST` (tanpa password) — firmware sudah
menggunakannya secara default.

### 6. Jalankan simulasi

**VS Code:** install ekstensi *Wokwi for VS Code* → buka folder `wokwi/`
→ `F1` → `Wokwi: Start Simulator`.

**Web:** project ESP32 baru di wokwi.com → salin `diagram.json`,
`src/main.cpp` (jadi sketch.ino), dan daftar di `libraries.txt`.

## Yang harus terlihat

- Serial: `[WiFi] OK IP=...` → `[TX] #1 {"device":...}` → `[CoAP] <- {...}`
- `docker logs lab5_coap_server` — request masuk tiap interval
- OLED: IP, server, `TX#n RTT:xms`, bar level air
- LED biru berkedip tiap TX, hijau saat respons diterima
- Saat level air (dari server) > 150 cm: LED merah + buzzer, tombol
  ACK untuk mute, tombol MODE untuk interval 5/10/2 detik

## Troubleshooting

- **ESP32 tak dapat respons**: izinkan UDP 5683 inbound di Windows
  Defender Firewall, dan pastikan `npx wokwi-gateway` masih berjalan.
- **WiFi GAGAL**: gateway belum jalan / versi Node < 18.
- **Build gagal di coap-simple.h**: pastikan folder `lib/CoAP-simple/`
  ikut tersalin (2 file: .h dan .cpp).
