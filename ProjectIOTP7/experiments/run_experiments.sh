#!/bin/bash
# run_experiments.sh — Otomatis seluruh eksperimen tc netem Lab-5
# Lab-5 Teknologi IoT — Prodi S1 Informatika FT UNIB
#
# Jalankan dari root ProjectIOT (Git Bash / WSL):
#   bash experiments/run_experiments.sh
#
# Hasil: ./results/benchmark_results.csv  (otomatis via volume mount)

set -e

BENCH=lab5_bench_client
COMMON="--http-host http-server --mqtt-host mosquitto --coap-host coap-server --samples 30"

echo "============================================================"
echo " Lab-5 — Benchmarking Otomatis 3 Skenario tc netem"
echo "============================================================"

# ── Skenario A: Baseline (Delay 0 ms, Loss 0%) ─────────────────
echo ""
echo "[A] Baseline — Delay 0 ms, Loss 0%"
docker exec -it $BENCH python3 benchmark_protocols.py \
    $COMMON --label "A_baseline_0loss_0ms"

# ── Skenario B: Seluler Menengah (100ms ±20ms, Loss 5%) ────────
echo ""
echo "[B] Seluler — Delay 100ms ±20ms, Loss 5%"
docker exec -it $BENCH tc qdisc add dev eth0 root netem delay 100ms 20ms loss 5%
docker exec -it $BENCH python3 benchmark_protocols.py \
    $COMMON --label "B_cellular_5loss_100ms"

# ── Skenario C: Sinyal Buruk (200ms ±50ms, Loss 15%) ────────────
echo ""
echo "[C] Sinyal Buruk — Delay 200ms ±50ms, Loss 15%"
docker exec -it $BENCH tc qdisc change dev eth0 root netem delay 200ms 50ms loss 15%
docker exec -it $BENCH python3 benchmark_protocols.py \
    $COMMON --label "C_poor_15loss_200ms"

# ── WAJIB: Reset tc netem (Panduan §1.2) ────────────────────────
echo ""
echo "[RESET] Menghapus aturan tc netem"
docker exec -it $BENCH tc qdisc del dev eth0 root
echo "[RESET] tc netem di-reset ke kondisi normal."

# ── Grafik (C3) — PNG tersimpan di ./results/ ──────────────────
echo ""
echo "[PLOT] Membuat grafik P50/P95 RTT & Delivery Ratio..."
docker exec -it $BENCH python3 plot_results.py \
    --csv /results/benchmark_results.csv --out /results

echo ""
echo "============================================================"
echo " Selesai! Hasil di ./results/"
echo "   - benchmark_results.csv"
echo "   - plot_rtt_p50_p95.png"
echo "   - plot_delivery_ratio.png"
echo "============================================================"
