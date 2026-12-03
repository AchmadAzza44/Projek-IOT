#!/bin/bash
# Lab-5 Minggu 7: Setup & Run Script (Bash)
# Jalankan: chmod +x start.sh && ./start.sh

echo "========================================"
echo "Lab-5: CoAP & Benchmarking Protokol"
echo "Minggu 7 - Teknologi IoT FT UNIB"
echo "========================================"
echo ""

# Cek Docker
echo "[1/4] Checking Docker..."
if ! command -v docker &> /dev/null; then
    echo "ERROR: Docker tidak ditemukan. Install Docker terlebih dahulu."
    exit 1
fi
echo "  Docker OK"

# Cek Docker Compose
echo "[2/4] Checking Docker Compose..."
if ! docker compose version &> /dev/null; then
    echo "ERROR: Docker Compose tidak tersedia."
    exit 1
fi
echo "  Docker Compose OK"

# Build dan jalankan kontainer
echo "[3/4] Building & Starting containers..."
docker compose up -d --build

if [ $? -ne 0 ]; then
    echo "ERROR: Gagal menjalankan container."
    exit 1
fi

# Tunggu services ready
echo "[4/4] Waiting for services..."
sleep 5

# Cek status kontainer
echo ""
echo "Container Status:"
docker compose ps

echo ""
echo "========================================"
echo "Setup Complete!"
echo "========================================"
echo ""
echo "Perintah yang tersedia:"
echo ""
echo "  # Resource Discovery (CoAP):"
echo "  docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode discover"
echo ""
echo "  # Observe sensor:"
echo "  docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode observe"
echo ""
echo "  # PUT siren:"
echo "  docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode put --payload ON"
echo ""
echo "  # Benchmark (Skenario A - Baseline):"
echo "  docker exec -it lab5_bench_client python3 benchmark_protocols.py --http-host http-server --mqtt-host mosquitto --coap-host coap-server --samples 30 --label A_baseline"
echo ""
echo "  # Stop semua container:"
echo "  docker compose down"
echo ""
