#!/usr/bin/env python3
# benchmark_protocols.py — Benchmarking HTTP vs MQTT vs CoAP (CON & NON)
# Lab-5 Teknologi IoT — Prodi S1 Informatika FT UNIB
#
# Output: benchmark_results.csv  (append per skenario)
#
# Contoh penggunaan:
#   # Skenario A: Baseline
#   python3 benchmark_protocols.py \
#       --http-host http-server --mqtt-host mosquitto --coap-host coap-server \
#       --samples 30 --label "A_baseline_0loss_0ms"
#
#   # Skenario B: Seluler (setelah tc netem aktif)
#   python3 benchmark_protocols.py \
#       --http-host http-server --mqtt-host mosquitto --coap-host coap-server \
#       --samples 30 --label "B_cellular_5loss_100ms"

import argparse
import asyncio
import csv
import json
import os
import statistics
import time
import uuid

import aiocoap
import httpx
import paho.mqtt.client as mqtt

# ---------------------------------------------------------------------------
# Payload benchmark — 60 byte JSON seragam (Panduan §1.2)
# ---------------------------------------------------------------------------
SAMPLE_PAYLOAD = json.dumps(
    {"node": "bench-01", "water_cm": 142.5, "ts": 0}
).encode()[:60].ljust(60, b" ")

OUTPUT_FILE = "/results/benchmark_results.csv"   # di-volume-mount ke ./results/
OUTPUT_FILE_LOCAL = "benchmark_results.csv"     # fallback jika dijalankan lokal


def percentile(data: list[float], pct: int) -> float:
    """Persentil ke-N dari list latensi (ms). Kembalikan 0 jika kosong."""
    if not data:
        return 0.0
    sorted_data = sorted(data)
    idx = max(0, int(len(sorted_data) * pct / 100) - 1)
    return round(sorted_data[idx], 2)


# ---------------------------------------------------------------------------
# HTTP Benchmarking
# ---------------------------------------------------------------------------
async def bench_http(host: str, port: int, n: int, keep_alive: bool) -> dict:
    label = "http_keepalive" if keep_alive else "http_close"
    latencies, ok = [], 0
    headers = {} if keep_alive else {"Connection": "close"}
    limits = httpx.Limits(max_keepalive_connections=1 if keep_alive else 0)

    async with httpx.AsyncClient(
        base_url=f"http://{host}:{port}",
        headers=headers,
        limits=limits,
        timeout=10.0,
    ) as client:
        for _ in range(n):
            payload = json.loads(SAMPLE_PAYLOAD)
            payload["ts"] = time.time()
            t0 = time.perf_counter()
            try:
                resp = await client.post("/sensor/water", json=payload)
                if resp.status_code in (200, 201):
                    latencies.append((time.perf_counter() - t0) * 1000)
                    ok += 1
            except Exception:
                pass

    return {
        "protocol": label,
        "n": n,
        "ok": ok,
        "delivery_pct": round(ok / n * 100, 1),
        "mean_ms": round(statistics.mean(latencies), 2) if latencies else 0,
        "p50_ms": percentile(latencies, 50),
        "p95_ms": percentile(latencies, 95),
        "app_header_b": 185,  # estimasi header HTTP minimal
    }


# ---------------------------------------------------------------------------
# MQTT Benchmarking
# ---------------------------------------------------------------------------
def bench_mqtt_sync(host: str, port: int, n: int, qos: int) -> dict:
    """MQTT sinkron menggunakan paho-mqtt (blocking per pesan)."""
    label = f"mqtt_qos{qos}"
    latencies, ok = [], 0
    client_id = f"bench-{uuid.uuid4().hex[:8]}"
    client = mqtt.Client(client_id=client_id)

    received_mids: set = set()
    pending: dict = {}

    def on_publish(c, userdata, mid):
        nonlocal ok
        if mid in pending:
            elapsed = (time.perf_counter() - pending.pop(mid)) * 1000
            latencies.append(elapsed)
            ok += 1

    client.on_publish = on_publish

    try:
        client.connect(host, port, keepalive=30)
        client.loop_start()

        for _ in range(n):
            payload = SAMPLE_PAYLOAD
            t0 = time.perf_counter()
            info = client.publish("unib/lab5/water", payload, qos=qos)
            if qos == 0:
                # QoS 0: tidak ada ACK — ukur waktu publish saja
                elapsed = (time.perf_counter() - t0) * 1000
                latencies.append(elapsed)
                ok += 1
            else:
                pending[info.mid] = t0
                info.wait_for_publish(timeout=5.0)
                if info.mid in pending:
                    # Timeout — hapus dari pending
                    pending.pop(info.mid, None)

        time.sleep(0.3)  # tunggu on_publish callback terakhir
        client.loop_stop()
        client.disconnect()
    except Exception:
        pass

    return {
        "protocol": label,
        "n": n,
        "ok": ok,
        "delivery_pct": round(ok / n * 100, 1),
        "mean_ms": round(statistics.mean(latencies), 2) if latencies else 0,
        "p50_ms": percentile(latencies, 50),
        "p95_ms": percentile(latencies, 95),
        "app_header_b": 32 + qos * 2,  # estimasi header MQTT
    }


# ---------------------------------------------------------------------------
# CoAP Benchmarking
# ---------------------------------------------------------------------------
async def bench_coap(host: str, port: int, n: int, confirmable: bool) -> dict:
    label = "coap_con" if confirmable else "coap_non"
    mtype = aiocoap.CON if confirmable else aiocoap.NON
    latencies, ok = [], 0

    ctx = await aiocoap.Context.create_client_context()
    for _ in range(n):
        payload = SAMPLE_PAYLOAD
        req = aiocoap.Message(
            code=aiocoap.POST,
            uri=f"coap://{host}:{port}/sensor/water",
            mtype=mtype,
            payload=payload,
            content_format=50,
        )
        t0 = time.perf_counter()
        try:
            resp = await asyncio.wait_for(ctx.request(req).response, timeout=4.5)
            if resp.code.is_successful():
                latencies.append((time.perf_counter() - t0) * 1000)
                ok += 1
        except Exception:
            pass

    await ctx.shutdown()

    return {
        "protocol": label,
        "n": n,
        "ok": ok,
        "delivery_pct": round(ok / n * 100, 1),
        "mean_ms": round(statistics.mean(latencies), 2) if latencies else 0,
        "p50_ms": percentile(latencies, 50),
        "p95_ms": percentile(latencies, 95),
        "app_header_b": 18,  # header CoAP 4 byte + token + minimal options
    }


# ---------------------------------------------------------------------------
# CSV Writer
# ---------------------------------------------------------------------------
def write_csv(results: list[dict], label: str):
    output = OUTPUT_FILE if os.path.exists("/results") else OUTPUT_FILE_LOCAL
    fieldnames = [
        "label", "protocol", "n", "ok", "delivery_pct",
        "mean_ms", "p50_ms", "p95_ms", "app_header_b",
    ]
    file_exists = os.path.isfile(output)
    with open(output, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        for r in results:
            r["label"] = label
            writer.writerow({k: r.get(k, "") for k in fieldnames})
    print(f"[CSV] Ditulis ke {output} (skenario: {label})")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
async def run(args):
    print(f"\n{'='*60}")
    print(f" Lab-5 Benchmark  |  Skenario: {args.label}  |  N={args.samples}")
    print(f"{'='*60}")

    results = []

    # --- HTTP ---
    print(f"\n[1/6] HTTP POST (Close)  → {args.http_host}:8000")
    r = await bench_http(args.http_host, 8000, args.samples, keep_alive=False)
    _print_result(r)
    results.append(r)

    print(f"[2/6] HTTP POST (Keep-Alive) → {args.http_host}:8000")
    r = await bench_http(args.http_host, 8000, args.samples, keep_alive=True)
    _print_result(r)
    results.append(r)

    # --- MQTT ---
    print(f"[3/6] MQTT QoS 0  → {args.mqtt_host}:1883")
    r = bench_mqtt_sync(args.mqtt_host, 1883, args.samples, qos=0)
    _print_result(r)
    results.append(r)

    print(f"[4/6] MQTT QoS 1  → {args.mqtt_host}:1883")
    r = bench_mqtt_sync(args.mqtt_host, 1883, args.samples, qos=1)
    _print_result(r)
    results.append(r)

    # --- CoAP ---
    print(f"[5/6] CoAP CON  → {args.coap_host}:5683")
    r = await bench_coap(args.coap_host, 5683, args.samples, confirmable=True)
    _print_result(r)
    results.append(r)

    print(f"[6/6] CoAP NON  → {args.coap_host}:5683")
    r = await bench_coap(args.coap_host, 5683, args.samples, confirmable=False)
    _print_result(r)
    results.append(r)

    write_csv(results, args.label)

    # --- Ringkasan Tabel ---
    print(f"\n{'─'*72}")
    print(f"{'Protokol':<22} {'Sukses':>8} {'P50(ms)':>9} {'P95(ms)':>9} {'Hdr(B)':>7}")
    print(f"{'─'*72}")
    for r in results:
        print(
            f"{r['protocol']:<22} {r['delivery_pct']:>7}%"
            f" {r['p50_ms']:>9.1f} {r['p95_ms']:>9.1f} {r['app_header_b']:>7}"
        )
    print(f"{'─'*72}\n")


def _print_result(r: dict):
    print(
        f"   Sukses={r['delivery_pct']}%  "
        f"Mean={r['mean_ms']} ms  P50={r['p50_ms']} ms  P95={r['p95_ms']} ms"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Benchmarking HTTP vs MQTT vs CoAP — Lab-5 UNIB")
    parser.add_argument("--http-host", default="http-server")
    parser.add_argument("--mqtt-host", default="mosquitto")
    parser.add_argument("--coap-host", default="coap-server")
    parser.add_argument("--samples", type=int, default=30, help="Jumlah sampel (≥30)")
    parser.add_argument("--label", default="baseline", help="Label skenario CSV")
    args = parser.parse_args()

    if args.samples < 30:
        print("⚠ PERINGATAN: N < 30 — tidak memenuhi syarat validitas statistik (Panduan §1.2)")

    asyncio.run(run(args))
