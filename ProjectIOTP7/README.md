# Lab-5: CoAP (aiocoap) & Benchmarking Protokol (tc netem)
## Minggu 7 - Teknologi IoT | Prodi S1 Informatika FT UNIB

---

## Struktur Proyek

```
ProjectIOT/
├── docker-compose.yml          # Orkestrasi 4 kontainer Docker
├── http_server/                # FastAPI HTTP Server
│   ├── Dockerfile
│   └── main.py
├── mosquitto/                  # MQTT Broker
│   └── mosquitto.conf
├── coap_server/                # CoAP Server (aiocoap)
│   ├── Dockerfile
│   └── coap_server.py
├── bench_client/               # Benchmark Client
│   ├── Dockerfile
│   ├── coap_client_demo.py
│   ├── benchmark_protocols.py
│   └── plot_results.py
├── wokwi/                      # Simulasi Wokwi ESP32
│   ├── sketch.ino
│   ├── diagram.json
│   └── wokwi.toml
└── docs/
    └── laporan-lab05-minggu-07.md
```

---

## Prasyarat

- Docker Engine & Docker Compose v2
- Python 3.10+ (untuk plotting lokal)
- Git

---

## Cara Menjalankan

### 1. Build & Jalankan Semua Kontainer

```bash
cd D:\projects\Muski7os\ProjectIOT
docker compose up -d --build
```

Verifikasi semua kontainer aktif:
```bash
docker compose ps
```

### 2. Eksperimen 1: CoAP Discovery & Observe

```bash
# Resource Discovery
docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode discover

# GET sensor (CON)
docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode get

# PUT aktuator siren
docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode put --payload ON

# Observe sensor water
docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode observe

# GET battery (C6)
docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode battery

# PUT battery threshold (C6)
docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode battery-put --threshold 3.5
```

### 3. Eksperimen 2: Benchmark dengan tc netem

```bash
# Skenario A: Baseline (0% loss, 0ms delay)
docker exec -it lab5_bench_client python3 benchmark_protocols.py \
  --http-host http-server --mqtt-host mosquitto --coap-host coap-server \
  --samples 30 --label "A_baseline_0loss_0ms"

# Skenario B: Seluler Menengah (5% loss, 100ms delay)
docker exec -it lab5_bench_client tc qdisc add dev eth0 root netem delay 100ms 20ms loss 5%
docker exec -it lab5_bench_client python3 benchmark_protocols.py \
  --http-host http-server --mqtt-host mosquitto --coap-host coap-server \
  --samples 30 --label "B_cellular_5loss_100ms"

# Skenario C: Sinyal Buruk (15% loss, 200ms delay)
docker exec -it lab5_bench_client tc qdisc change dev eth0 root netem delay 200ms 50ms loss 15%
docker exec -it lab5_bench_client python3 benchmark_protocols.py \
  --http-host http-server --mqtt-host mosquitto --coap-host coap-server \
  --samples 30 --label "C_poor_15loss_200ms"

# RESET tc netem (WAJIB!)
docker exec -it lab5_bench_client tc qdisc del dev eth0 root
```

### 4. Eksperimen 3: Plot Grafik

```bash
# Salin CSV ke host
docker cp lab5_bench_client:/app/benchmark_results.csv ./benchmark_results.csv

# Generate grafik
python bench_client/plot_results.py --csv benchmark_results.csv
```

---

## Endpoint

### HTTP Server (FastAPI)
| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| GET | `/sensor/water` | Ambil data level air |
| POST | `/sensor/water` | Kirim data sensor |
| GET | `/actuator/siren` | Status siren |
| PUT | `/actuator/siren` | Ubah state siren (ON/OFF) |
| GET | `/sensor/battery` | Status baterai |
| PUT | `/sensor/battery` | Ubah threshold baterai |

### CoAP Server (aiocoap)
| Method | Path | Deskripsi |
|--------|------|-----------|
| GET | `/.well-known/core` | Resource Discovery |
| GET/POST | `/sensor/water` | Sensor level air (Observable) |
| GET/PUT | `/actuator/siren` | Aktuator siren |
| GET/PUT | `/sensor/battery` | Sensor baterai (C6) |

### MQTT Topics
| Topic | QoS | Deskripsi |
|-------|-----|-----------|
| `sensor/water` | 0/1 | Publikasi data sensor |
| `actuator/siren` | 0/1 | Kontrol siren |

---

## Pertanyaan Analisis (C1-C6)

Lihat file `docs/laporan-lab05-minggu-07.md` untuk panduan menjawab.

---

## Referensi

- RFC 7252: The Constrained Application Protocol (CoAP)
- RFC 7641: Observing Resources in CoAP
- RFC 6690: CoRE Link Format
- RFC 7959: Block-Wise Transfers in CoAP
- aiocoap Documentation: https://aiocoap.readthedocs.io/

---

## Author

Lab-5 Minggu 7 - Teknologi IoT
Prodi S1 Informatika FT UNIB
