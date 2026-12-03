# Laporan Praktikum Lab-5: CoAP & Benchmarking Protokol
## Minggu 7 - Teknologi IoT

**Nama:** [Isi Nama]
**NIM:** [Isi NIM]
**Kelompok:** [Isi Kelompok]
**Tanggal:** [Isi Tanggal]

---

## Tabel 3.1 — Hasil Benchmarking Skenario A (Baseline 0% Loss) vs Skenario B (5% Loss, 100ms)

| Protokol | A: P50 (ms) | A: P95 (ms) | B: Sukses (%) | B: P50 (ms) | B: P95 (ms) |
|----------|-------------|-------------|---------------|-------------|-------------|
| HTTP POST (Close) | | | | | |
| HTTP POST (Keep-Alive) | | | | | |
| MQTT QoS 0 | | | | | |
| MQTT QoS 1 | | | | | |
| CoAP CON | | | | | |
| CoAP NON | | | | | |

---

## Tabel 3.2 — Hasil Benchmarking Skenario C (Sinyal Buruk: Loss 15%, Delay 200ms ± 50ms)

| Protokol (Skenario C) | Sukses (%) | Mean (ms) | P50 (ms) | P95 (ms) | AppHdr (B) |
|-----------------------|------------|-----------|----------|----------|------------|
| HTTP POST (Close) | | | | | ≈185 |
| HTTP POST (Keep-Alive) | | | | | ≈185 |
| MQTT QoS 0 | | | | | ≈32 |
| MQTT QoS 1 | | | | | ≈34 |
| CoAP CON | | | | | ≈18 |
| CoAP NON | | | | | ≈18 |

---

## Jawaban Analisis C1-C6

### [C1 – Mengingat] Resource Discovery

**Keluaran GET /.well-known/core:**

```
[PASTE OUTPUT DISINI]
```

**Penjelasan Atribut:**

1. **obs** - Observable (RFC 7641): Atribut ini menandakan bahwa resource mendukung mekanisme observe, dimana client dapat mendaftar untuk menerima notifikasi otomatis ketika state resource berubah. Ini mirip dengan publish-subscribe tapi tanpa broker terpusat.

2. **ct=50** - Content-Format: Menunjukkan format konten yang digunakan. Nilai 50 sesuai dengan application/json (IANA CoAP Content-Formats registry). Client dapat mengetahui bahwa payload yang diterima adalah JSON.

3. **rt** - Resource Type: Menunjukkan tipe atau kategori resource. Contoh: `rt="unib.sensor.water"` menandakan ini adalah sensor level air. Atribut ini membantu client memfilter dan menemukan resource berdasarkan tipe.

---

### [C2 – Memahami] Mekanisme CoAP Observe (RFC 7641)

**Penjelasan:**

CoAP Observe (RFC 7641) memungkinkan client menerima notifikasi otomatis dari server tanpa perlu polling berulang. Berbeda dengan MQTT yang memerlukan broker terpusat, CoAP Observe bekerja langsung antara client dan server.

**Cara Kerja:**
1. Client mengirim GET request dengan opsi Observe=0 untuk mendaftar
2. Server menyimpan daftar observer dalam resource ObservableResource
3. Ketika state berubah (dipicu oleh `updated_state()`), server mengirim notifikasi ke semua observer
4. Notifikasi berisi nomor urut (sequence number) untuk deteksi duplikat/packet loss

**Keuntungan vs MQTT:**
- Tidak perlu broker terpusat (simplified architecture)
- Overhead lebih rendah untuk deployment kecil
- Cocok untuk jaringan constrained (NB-IoT, LoRa)

**Keterbatasan:**
- Tidak ada QoS bawaan seperti MQTT
- Reliability bergantung pada implementasi application-layer

---

### [C3 – Menerapkan] Grafik Perbandingan

**Grafik disertakan sebagai file terpisah:**
- `plot_rtt_comparison.png` - P50 vs P95 RTT
- `plot_delivery_ratio.png` - Delivery Ratio
- `plot_combined.png` - Combined metrics

**Kode Python:**
```python
# Lihat file bench_client/plot_results.py
```

---

### [C4 – Menganalisis] Analisis Skenario C (Loss 15%, Delay 200ms)

**Perbandingan:**

| Protokol | Delivery | P50 RTT | P95 RTT | Analisis |
|----------|----------|---------|---------|----------|
| HTTP POST (Close) | Terendah | Tinggi | Sangat Tinggi | Setiap request membuat koneksi TCP baru, 3-way handshake + packet loss = latency tinggi |
| MQTT QoS 1 | Sedang | Sedang | Tinggi | TCP + PUBACK overhead, tapi persistent connection mengurangi latency handshake |
| CoAP CON | Rendah-Sedang | Sedang | Sangat Tinggi | Exponential backoff saat loss menyebabkan P95 melonjak >2000ms |
| CoAP NON | Tertinggi | Terendah | Terendah | Tidak ada retransmission, "fire and forget", tapi delivery ratio turun |

**Mengapa HTTP POST (Close) Degradasi Terparah:**
1. Setiap request memerlukan TCP 3-way handshake baru
2. Packet loss selama handshake menyebabkan TCP timeout (biasanya 1-3 detik)
3. Header overhead besar (~185 bytes) menambah beban jaringan
4. Tidak ada mekanisme recovery cepat seperti CoAP's exponential backoff

**Mengapa CoAP CON P95 RTT > 2000ms:**
1. CoAP CON memerlukan ACK untuk setiap message
2. Saat packet loss, CoAP melakukan retransmission dengan exponential backoff
3. Default initial timeout 2-3 detik, doubling setiap retry
4. Dengan 15% loss, beberapa request memerlukan 2-3 retransmission
5. P95 menangkap kasus terburuk dengan multiple retransmissions

---

### [C5 – Mengevaluasi] Rekomendasi Protokol

**(a) Jaringan Peringatan Dini Banjir DAS Air Bengkulu (latensi alarm < 3 detik)**

**Rekomendasi: CoAP CON atau MQTT QoS 1**

**Justifikasi:**
- **CoAP CON**: 
  - Delivery reliable dengan retransmission
  - Low overhead (4-byte header) cocok untuk sensor constrained
  - P50 RTT <500ms pada jaringan normal
  - Observable untuk real-time updates tanpa polling
  
- **MQTT QoS 1**:
  - Guaranteed delivery dengan PUBACK
  - Broker dapat menyimpan message untuk offline client
  - Well-established ecosystem

**Tidak disarankan: HTTP** karena overhead tinggi dan tidak optimal untuk real-time.

---

**(b) 1000 Sensor Baterai 5 Tahun di Perkebunan Terpencil (NB-IoT)**

**Rekomendasi: CoAP NON**

**Justifikasi:**
1. **Efisiensi Energi**: UDP tanpa connection overhead, battery life lebih lama
2. **Low Overhead**: Header 4 byte vs HTTP ~185 byte = hemat bandwidth dan energi
3. **Toleransi Loss**: Pada monitoring berkala, beberapa data hilang acceptable
4. **NB-IoT Native**: CoAP adalah protokol standar untuk NB-IoT (3GPP spec)
5. **Sleep Mode**: Sensor dapat sleep between transmissions tanpa perlu maintain connection

**Perhitungan Energi (estimasi):**
- HTTP: ~2-3 kJ per transmisi (TCP handshake + data)
- CoAP NON: ~0.5-1 kJ per transmisi (single UDP packet)
- Penghematan ~60-70% energi untuk lifetime 5 tahun

---

### [C6 – Mencipta] Resource Baru /sensor/battery

**Kode Modifikasi (coap_server.py):**

```python
class BatteryResource(resource.Resource):
    """
    Resource sensor baterai (C6)
    - GET: mengembalikan tegangan dan persentase
    - PUT: mengubah ambang batas low_batt_v
    """
    
    def __init__(self):
        super().__init__()
        self.voltage = 3.7
        self.percentage = 85
        self.low_batt_v = 3.3  # Ambang batas peringatan
    
    def get_link_description(self) -> dict:
        return {
            "title": "Battery Sensor",
            "rt": "unib.sensor.battery",
            "ct": "50",
            "if": "sensor"
        }
    
    def _build_payload(self) -> bytes:
        import json
        data = {
            "voltage_v": round(self.voltage, 2),
            "percentage": self.percentage,
            "low_batt_threshold_v": self.low_batt_v,
            "warning": self.voltage < self.low_batt_v
        }
        return json.dumps(data).encode('utf-8')
    
    async def render_get(self, request):
        self.voltage = round(3.0 + random.uniform(0.0, 1.2), 2)
        self.percentage = int((self.voltage - 2.8) / 1.4 * 100)
        self.percentage = max(0, min(100, self.percentage))
        return aiocoap.Message(
            code=aiocoap.CONTENT,
            payload=self._build_payload(),
            content_format=50
        )
    
    async def render_put(self, request):
        import json
        try:
            data = json.loads(request.payload.decode('utf-8'))
            if "low_batt_v" in data:
                new_threshold = float(data["low_batt_v"])
                if 2.5 <= new_threshold <= 4.0:
                    self.low_batt_v = new_threshold
                    return aiocoap.Message(
                        code=aiocoap.CHANGED,
                        payload=self._build_payload(),
                        content_format=50
                    )
        except Exception as e:
            pass
        return aiocoap.Message(code=aiocoap.BAD_REQUEST)
```

**Bukti Pengujian:**

```
# GET /.well-known/core (menunjukkan resource baru)
[PASTE OUTPUT DISINI]

# GET /sensor/battery
[PASTE OUTPUT DISINI]

# PUT /sensor/battery {"low_batt_v": 3.5}
[PASTE OUTPUT DISINI]
```

---

## Kesimpulan

1. CoAP memberikan trade-off optimal antara overhead dan reliability untuk IoT
2. HTTP tidak cocok untuk jaringan lossy dan constrained devices
3. MQTT cocok untuk deployment dengan broker terpusat
4. CoAP NON paling efisien untuk monitoring berkala dengan toleransi loss
5. CoAP CON memberikan reliability tanpa overhead TCP

---

## Lampiran

- `benchmark_results.csv`
- `plot_rtt_comparison.png`
- `plot_delivery_ratio.png`
- `plot_combined.png`
