# Lab-5 Minggu 7: Setup & Run Script (PowerShell)
# Jalankan script ini untuk memulai praktikum

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Lab-5: CoAP & Benchmarking Protokol" -ForegroundColor Cyan
Write-Host "Minggu 7 - Teknologi IoT FT UNIB" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Cek Docker
Write-Host "[1/4] Checking Docker..." -ForegroundColor Yellow
if (!(Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host "ERROR: Docker tidak ditemukan. Install Docker Desktop terlebih dahulu." -ForegroundColor Red
    exit 1
}
Write-Host "  Docker OK" -ForegroundColor Green

# Cek Docker Compose
Write-Host "[2/4] Checking Docker Compose..." -ForegroundColor Yellow
$composeVersion = docker compose version 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Docker Compose tidak tersedia." -ForegroundColor Red
    exit 1
}
Write-Host "  Docker Compose OK" -ForegroundColor Green

# Build dan jalankan kontainer
Write-Host "[3/4] Building & Starting containers..." -ForegroundColor Yellow
docker compose up -d --build

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Gagal menjalankan container." -ForegroundColor Red
    exit 1
}

# Tunggu services ready
Write-Host "[4/4] Waiting for services..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

# Cek status kontainer
Write-Host ""
Write-Host "Container Status:" -ForegroundColor Cyan
docker compose ps

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "Setup Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Perintah yang tersedia:" -ForegroundColor White
Write-Host ""
Write-Host "  # Resource Discovery (CoAP):" -ForegroundColor Yellow
Write-Host "  docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode discover"
Write-Host ""
Write-Host "  # Observe sensor:" -ForegroundColor Yellow
Write-Host "  docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode observe"
Write-Host ""
Write-Host "  # PUT siren:" -ForegroundColor Yellow
Write-Host "  docker exec -it lab5_bench_client python3 coap_client_demo.py --host coap-server --mode put --payload ON"
Write-Host ""
Write-Host "  # Benchmark (Skenario A - Baseline):" -ForegroundColor Yellow
Write-Host "  docker exec -it lab5_bench_client python3 benchmark_protocols.py --http-host http-server --mqtt-host mosquitto --coap-host coap-server --samples 30 --label A_baseline"
Write-Host ""
Write-Host "  # Stop semua container:" -ForegroundColor Yellow
Write-Host "  docker compose down"
Write-Host ""
