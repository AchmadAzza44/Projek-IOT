# Laporan Praktikum Lab-4 — Minggu 6
## Teknologi IoT: Broker Mosquitto, MQTT Pub/Sub, QoS 0/1/2, Retained & LWT
**Prodi S1 Informatika — Fakultas Teknik UNIB**

| Item         | Keterangan                           |
|--------------|--------------------------------------|
| Kelompok     | *(isi nama kelompok)*                |
| Anggota      | *(isi nama dan NIM)*                 |
| Tanggal      | *(isi tanggal praktikum)*            |
| Asisten Lab  | *(isi nama asisten)*                 |

---

## Bagian 3.1 — Tabel Pengamatan

### Tabel 3.1 — Observasi Paket Kontrol QoS 0/1/2 & Waktu LWT

| Skenario Pengujian        | Hasil Terukur     | Urutan Paket Kontrol / Bukti Log Mosquitto |
|---------------------------|-------------------|--------------------------------------------|
| Publikasi QoS 0           | ... paket/pesan   | PUBLISH (tidak ada ACK)                    |
| Publikasi QoS 1           | ... paket/pesan   | PUBLISH → PUBACK                           |
| Publikasi QoS 2           | ... paket/pesan   | PUBLISH → PUBREC → PUBREL → PUBCOMP        |
| Crash LWT (Keep-Alive=10s)| Δt = ... detik    | *(isi dari pengamatan)*                    |

### Tabel 3.2 — Observasi Retained Message & Persistent Session

| Pengujian Mekanisme                          | Hasil / Flag         | Penjelasan Perilaku Broker Mosquitto |
|----------------------------------------------|----------------------|--------------------------------------|
| Subscriber baru gabung setelah LWT           | Flag RETAINED: ...   | *(isi dari pengamatan)*              |
| Persistent Session (kirim 4 pesan QoS 1)     | SessionPresent: ...  | *(isi dari pengamatan)*              |
| Persistent Session (kirim 4 pesan QoS 0)     | Pesan diterima: ...  | *(isi dari pengamatan)*              |

---

## Bagian 3.2 — Jawaban Analisis C1–C6

### C1 — Mengingat
> Sebutkan keempat paket kontrol pada jabat tangan QoS 2 secara berurutan, serta cara menghapus Retained Message!

Keempat paket kontrol QoS 2 secara berurutan:
1. **PUBLISH** — Publisher mengirim pesan ke broker
2. **PUBREC** *(Publish Received)* — Broker mengonfirmasi menerima pesan
3. **PUBREL** *(Publish Release)* — Publisher melepas pesan
4. **PUBCOMP** *(Publish Complete)* — Broker mengonfirmasi transaksi selesai

**Menghapus Retained Message:**
Publish pesan dengan payload **kosong** (`""`) ke topik yang sama dengan flag `retain=True`:
```bash
mosquitto_pub -h 127.0.0.1 -t "unib/rejang-lebong/kebun-kopi/node-01/status" -m "" -r
```

---

### C2 — Memahami
> Bandingkan log broker saat Ctrl+C vs --crash-after. Mengapa LWT tidak terpicu pada penutupan normal?

Ketika simulator dihentikan dengan **Ctrl+C**, program mengirim paket **DISCONNECT** secara eksplisit ke broker sebelum menutup koneksi TCP. Saat broker menerima paket DISCONNECT, ia menganggap klien keluar secara bersih (*graceful disconnect*), sehingga menghapus pesan LWT yang telah didaftarkan dan **tidak mempublikasikannya**.

Sebaliknya, pada mode `--crash-after`, program memanggil `os._exit(1)` yang langsung menutup proses tanpa mengirim DISCONNECT. Koneksi TCP tiba-tiba terputus (*ungraceful disconnect*). Broker mendeteksi hilangnya koneksi setelah melewati batas waktu Keep-Alive (≈ 1,5 × T_KA), lalu secara otomatis **mempublikasikan pesan LWT** ke topik status dengan flag Retained.

Log Mosquitto akan menunjukkan perbedaan:
- Normal: `Client <id> disconnected.`
- Crash: `Client <id> closed its connection.` → LWT dipublikasikan

---

### C3 — Menerapkan
> Bandingkan Δt terukur dengan rumus OASIS (1,5 × Keep-Alive). QoS akhir jika publisher QoS 2 dan subscriber QoS 1?

**Pengukuran Δt:**
- t_crash = *(catat dari terminal)*
- t_LWT   = *(catat dari terminal subscriber)*
- Δt terukur = t_LWT − t_crash = **... detik**
- Teori OASIS: 1,5 × 10 = **15 detik**

Hasil biasanya mendekati 15 detik, dengan selisih kecil karena latensi jaringan dan resolusi timer sistem operasi.

**QoS Efektif:**
Ketika publisher mengirim QoS 2 tetapi subscriber berlangganan QoS 1, broker akan **menurunkan QoS menjadi 1** (*downgrade*). Subscriber hanya menerima QoS 1 (PUBLISH + PUBACK), karena QoS dinegosiasikan berdasarkan nilai **minimum** antara QoS publikasi dan QoS berlangganan.

---

### C4 — Menganalisis
> Mengapa pesan QoS 0 tidak diantrekan untuk Persistent Session, sedangkan QoS 1 seluruhnya terkirim kembali?

QoS 0 (*at most once*) tidak memiliki mekanisme konfirmasi pengiriman. Broker **tidak menyimpan** pesan QoS 0 untuk klien yang sedang offline, bahkan dengan Persistent Session sekalipun. Spesifikasi MQTT menyatakan bahwa broker hanya **mewajibkan pengantrean** (*queuing*) untuk pesan QoS 1 dan QoS 2 pada sesi persisten.

QoS 1 (*at least once*) menjamin pesan terkirim minimal sekali. Broker menyimpan pesan di antrean sesi ketika subscriber sedang offline (clean_session=False). Saat subscriber terhubung kembali dengan client ID yang sama, broker mendeteksi `SessionPresent=True` dan mengirimkan semua pesan yang tertunda.

---

### C5 — Mengevaluasi
> Apakah tepat menetapkan Keep-Alive = 2 detik untuk sensor kebun kopi bertenaga baterai 18650?

**Tidak tepat.** Analisis kompromi:

| Aspek                  | Keep-Alive = 2 detik          | Keep-Alive = 60 detik           |
|------------------------|-------------------------------|----------------------------------|
| Kecepatan deteksi LWT  | ≈ 3 detik ✅                   | ≈ 90 detik ❌                    |
| Trafik PINGREQ/PINGRESP | Setiap 2 detik = 1800 paket/jam ❌ | Setiap 60 detik = 60 paket/jam ✅ |
| Konsumsi baterai        | Sangat tinggi ❌               | Jauh lebih hemat ✅              |
| Cocok untuk deep-sleep  | Tidak ❌                       | Ya ✅                            |

**Rekomendasi:** Untuk sensor kebun bertenaga baterai 18650, gunakan **Keep-Alive = 30–60 detik**. Waktu deteksi LWT ≈ 45–90 detik masih dapat diterima untuk monitoring pertanian. Jika deteksi cepat kritis, pertimbangkan power supply eksternal atau baterai berkapasitas besar.

---

### C6 — Mencipta
> Modifikasi ESP32 dengan logika peringatan kering otomatis (soil_moisture_pct < 30%)

Kode modifikasi sudah diimplementasikan pada `esp32_wokwi/src/main.cpp` di fungsi `publishTelemetry()`:

```cpp
// C6: Peringatan Kering Otomatis
if (soil < SOIL_ALERT_THRESHOLD) {   // SOIL_ALERT_THRESHOLD = 30.0f
    // Publish alert JSON ke topik .../alert dengan retain=false
    StaticJsonDocument<128> alert;
    alert["node_id"]           = NODE_ID;
    alert["alert"]             = "TANAH_KERING";
    alert["soil_moisture_pct"] = round(soil * 10.0f) / 10.0f;
    char alertBuf[128];
    serializeJson(alert, alertBuf);
    mqtt.publish(topicAlert, alertBuf, false);  // retain=false

    // Nyalakan pompa secara lokal
    if (!pumpState) {
        pumpState = true;
        digitalWrite(PIN_LED_POMPA, HIGH);
    }
}
```

**Topik alert:** `unib/rejang-lebong/kebun-kopi/node-01/alert`

**Contoh payload:**
```json
{
  "node_id": "node-01",
  "alert": "TANAH_KERING",
  "soil_moisture_pct": 24.5
}
```

*(Lampirkan screenshot MQTT Explorer di sini)*

---

## Desain Topik MQTT Proyek PjBL

```
unib/<GROUP_ID>/<KEBUN_ID>/
├── <NODE_ID>/
│   ├── telemetry          ← publish (QoS 1) — data sensor periodik
│   ├── status             ← publish (QoS 1, Retained) — LWT + online
│   ├── cmd/
│   │   └── pump           ← subscribe (QoS 1) — kendali pompa
│   └── alert              ← publish (QoS 1, retain=false) — darurat C6
└── broadcast/
    └── cmd                ← subscribe semua node — perintah siaran
```

---

*Laporan ini disusun sebagai pemenuhan tugas Lab-4 Praktikum IoT Minggu 6.*
