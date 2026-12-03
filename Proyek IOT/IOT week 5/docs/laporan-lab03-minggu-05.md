# Laporan Praktikum Lab-3 — Minggu Ke-5
**Teknologi Internet of Things (IoT): HTTP/REST (FastAPI), WebSocket Full-Duplex, & Wireshark**  
Prodi S1 Informatika, Fakultas Teknik Universitas Bengkulu

---

## 3.1 Tabel Pengamatan Eksperimen Laboratorium

### Tabel 3.1 — Pengukuran Paket Wireshark: HTTP POST (Ganjil) vs WebSocket Frame (Genap)

> Catatan: Isi kolom angka berdasarkan tangkapan paket Wireshark pada antarmuka Loopback (`lo0` / `Npcap Loopback`) dengan filter `tcp.port == 8000 && (http || websocket)`.

| Metrik Pengamatan | HTTP POST | WebSocket Frame | Sumber Bukti Wireshark |
| :--- | :---: | :---: | :--- |
| Ukuran Payload JSON Aplikasi (B) | `[Isi B]` | `[Isi B]` | Detail JSON / Text item |
| Ukuran Total Frame di Wireshark (B) | `[Isi B]` | `[Isi B]` | Kolom *Length* daftar paket |
| Overhead Protokol Aplikasi (B) | `[Isi B]` | `[Isi B]` | Selisih header teks vs 2–6 B |
| Status Bit Masked (Client→Srv) | Tidak Berlaku | `True` (Masked) | Seksi *WebSocket* di Wireshark |

### Tabel 3.2 — Uji Kode Status HTTP (Swagger UI) & Latensi Push Kendali Aktuator

| Skenario Pengujian | Status / Latensi | Respons Server / Log Klien |
| :--- | :--- | :--- |
| `POST /api/v1/telemetry` (Data Valid) | `201 Created` | `{"status":"accepted","desired_pump_state":"OFF"}` |
| `POST /api/v1/telemetry` (`temp_c = -99`) | `422 Unprocessable Entity` | `Input should be greater than or equal to -40` |
| Klik **Nyalakan Pompa** via WS Push | `[Isi Latensi ms]` | `[WS-PUSH] -> ACK` di Dashboard & log klien |

---

## 3.2 Pertanyaan Analisis Laporan Praktikum Lab-3 (Level C1 – C6)

### 1. [C1 – Mengingat] Arti Kode Status HTTP (IETF RFC 9110) & Aksi pada Firmware ESP32
- **`101 Switching Protocols`**: Server menyetujui permintaan klien untuk meningkatkan protokol koneksi TCP yang ada dari HTTP/1.1 menjadi WebSocket. *Aksi ESP32*: Klien WebSocket (`WebSocketsClient`) mempertahankan soket TCP tetap terbuka untuk komunikasi dua arah (*full-duplex*) dan mulai menjalankan `webSocket.loop()` secara non-blocking.
- **`201 Created`**: Permintaan `POST` berhasil diproses dan menghasilkan sumber daya/rekaman telemetri baru di server. *Aksi ESP32*: Mencatat keberhasilan pengiriman, menaikkan `seqCounter`, membaca `desired_pump_state` jika perlu, lalu memanggil `http.end()` untuk membebaskan soket.
- **`422 Unprocessable Content` (Unprocessable Entity)**: Sintaks JSON valid, namun isi data gagal melewati validasi skema semantik (Pydantic, misalnya `temp_c = -99.0` di luar rentang `-40.0..85.0`). *Aksi ESP32*: Tidak mengulang pengiriman payload rusak tersebut; catat galat ke Serial Monitor dan periksa pembacaan sensor (mis. tangani `isnan()` sebelum mengirim ulang).
- **`503 Service Unavailable`**: Server sementara tidak siap menangani permintaan (kelebihan beban atau dalam pemeliharaan). *Aksi ESP32*: Tutup koneksi dengan `http.end()` dan terapkan jeda *backoff* non-blocking (`millis()`) sebelum mencoba mengirim ulang agar tidak membanjiri server.

### 2. [C2 – Memahami] Tangkapan Layar HTTP/1.1 101 Switching Protocols, `Sec-WebSocket-Accept`, & Bit Mask
`[Lampirkan tangkapan layar Wireshark paket HTTP/1.1 101 Switching Protocols di sini]`

- **Mekanisme `Sec-WebSocket-Accept`**: Klien mengirim nilai acak 16-byte ter-encode Base64 pada header `Sec-WebSocket-Key`. Server menggabungkan nilai tersebut dengan GUID standar RFC 6455 (`258EAFA5-E914-47DA-95CA-C5AB0DC85B11`), menghitung hash **SHA-1** (20 byte), lalu mengenkode hasilnya ke **Base64** dan mengirimkannya pada header `Sec-WebSocket-Accept` dalam respons `101 Switching Protocols`.
- **Mengapa bit `Mask` bernilai `True` (Klien → Server) tetapi `False` (Server → Klien)**: Sesuai RFC 6455, semua frame dari klien ke server wajib di-*masking* menggunakan *masking key* 32-bit acak untuk mencegah serangan *cache poisoning* pada proxy/perantara jaringan yang mungkin salah menafsirkan payload klien sebagai permintaan HTTP terpisah. Sebaliknya, frame dari server ke klien tidak di-*masking* (`Mask = False`) karena server terpercaya dan tidak memicu serangan injeksi permintaan HTTP melalui perantara.

### 3. [C3 – Menerapkan] Rasio Efisiensi Muatan ($\eta$) & Penghematan Bandwidth
Gunakan nilai nyata dari **Tabel 3.1**:

$$\eta = \frac{\text{Payload}}{\text{Total Frame}}$$

- **Efisiensi HTTP POST**: $\eta_{\text{HTTP}} = \frac{\text{[Payload HTTP]}}{\text{[Total Frame HTTP]}} = \text{[Isi Hasil]}$
- **Efisiensi WebSocket Frame**: $\eta_{\text{WS}} = \frac{\text{[Payload WS]}}{\text{[Total Frame WS]}} = \text{[Isi Hasil]}$
- **Persentase Penghematan Bandwidth**:

$$\text{Penghematan (\%)} = \frac{\text{Total Frame HTTP} - \text{Total Frame WS}}{\text{Total Frame HTTP}} \times 100\% = \text{[Isi Hasil \%]}$$

### 4. [C4 – Menganalisis] Alur Perjalanan Pesan Kendali Pompa & Perbandingan dengan Short Polling
1. **Browser Dashboard**: Pengguna menekan tombol **Nyalakan Pompa** -> fungsi JS `sendPump('ON')` mengirim JSON `{"type": "PUMP_CMD", "node_id": "...", "pump_state": "ON"}` melalui koneksi WebSocket `/ws/dashboard`.
2. **Backend FastAPI (`backend/main.py`)**:
   - Coroutine `websocket_dashboard()` menerima JSON tersebut melalui `await websocket.receive_json()`.
   - Memanggil `await push_command_to_device(target_node, target_state, source="DASHBOARD")`.
   - `push_command_to_device()` memperbarui `device_state`, mencatat waktu kirim `pending_push_ts`, mencari soket perangkat di `device_sockets[node_id]` (yang terdaftar di `websocket_device()` pada `/ws/device/{node_id}`), lalu mengirim `ACTUATOR_CMD` melalui `await ws.send_json(cmd_payload)`.
   - `await broadcast_dashboards(event)` menyiarkan status `CMD_SENT` ke browser.
3. **Klien ESP32 / Simulator**:
   - Callback `onWebSocketEvent()` (atau `listen_commands()` di simulator) menerima frame `WStype_TEXT`, memanggil `applyPumpState(true)` pada GPIO 26, lalu langsung mengirim balik `{"type": "ACK", ...}`.
   - `websocket_device()` di server menerima `ACK`, menghitung latensi, dan memanggil `broadcast_dashboards()` agar browser menampilkan `[WS-ACK]`.
4. **Mengapa jauh lebih cepat dari HTTP short polling 5 detik**: Pada *short polling* 5 detik, rata-rata waktu tunggu perintah baru terbaca adalah ~2,5 detik (maksimal 5 detik) ditambah *overhead* TCP/HTTP handshake baru di setiap siklus. Dengan WebSocket *full-duplex*, koneksi TCP sudah persisten sehingga server dapat langsung mendorong (*push*) perintah dalam hitungan milidetik segera setelah tombol ditekan.

### 5. [C5 – Mengevaluasi] Evaluasi WebSocket vs HTTP/REST pada Proyek PjBL IoT
WebSocket **tidak selalu** lebih baik daripada HTTP/REST untuk seluruh komponen proyek IoT. WebSocket memerlukan pemeliharaan koneksi persisten (memori soket dan *heartbeat*), sedangkan HTTP/REST bersifat *stateless*, mudah di-*cache*, dan standar untuk operasi *request-response* periodik atau administratif.

Dua contoh fitur proyek PjBL yang lebih tepat menggunakan **HTTP/REST**:
1. **Pengambilan Data Historis / Statistik Agregat (`GET /api/v1/stats` atau ekspor CSV)**: Permintaan hanya terjadi sesekali saat pengguna membuka halaman analitik atau mengunduh laporan; HTTP/REST lebih hemat sumber daya karena tidak perlu mempertahankan kanal *streaming* yang menganggur.
2. **Manajemen Autentikasi, Registrasi Perangkat, atau Pembaruan Konfigurasi/OTA (`POST /api/v1/devices`, `GET /firmware.bin`)**: Operasi ini bersifat satu kali (*one-off*), membutuhkan kode status HTTP eksplisit (`201`, `401`, `404`), dan dapat memanfaatkan mekanisme *caching* serta CDN/proxy standar HTTP.

### 6. [C6 – Mencipta] Modifikasi `backend/main.py`: `/api/v1/stats` & `AUTO_FLOOD_GUARD`
Potongan implementasi yang telah ditambahkan pada `backend/main.py`:

```python
@app.get("/api/v1/stats")
async def get_water_level_stats() -> dict[str, Any]:
    """Endpoint C6 (a): statistik water_level_cm dari 50 rekaman terakhir."""
    recent = list(telemetry_history)[-50:]
    if not recent:
        return {
            "sample_size": 0,
            "avg_water_level_cm": None,
            "min_water_level_cm": None,
            "max_water_level_cm": None,
        }
    levels = [float(item["water_level_cm"]) for item in recent]
    return {
        "sample_size": len(levels),
        "avg_water_level_cm": round(sum(levels) / len(levels), 2),
        "min_water_level_cm": round(min(levels), 2),
        "max_water_level_cm": round(max(levels), 2),
    }
```

Dan logika `AUTO_FLOOD_GUARD` di dalam `process_telemetry_record()`:

```python
if payload.water_level_cm >= 150.0:
    await push_command_to_device(
        payload.node_id,
        "ON",
        source="AUTO_FLOOD_GUARD",
    )
```

`[Lampirkan tangkapan layar eksekusi GET /api/v1/stats dan log AUTO_FLOOD_GUARD di sini]`
