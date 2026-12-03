#!/usr/bin/env python3
"""
Benchmark HTTP vs MQTT vs CoAP dengan tc netem
Lab-5 Minggu 7 - Teknologi IoT
"""

import asyncio
import argparse
import csv
import time
import json
import statistics
from datetime import datetime
from typing import Optional

import aiocoap
import httpx
import paho.mqtt.client as mqtt

# Constants
SAMPLE_PAYLOAD = b'{"water_cm":125.5,"battery_v":3.7,"battery_pct":85}'
CSV_FILE = "benchmark_results.csv"


def percentile(data: list, p: int) -> float:
    """Calculate percentile without numpy"""
    if not data:
        return 0.0
    sorted_data = sorted(data)
    k = (len(sorted_data) - 1) * p / 100
    f = int(k)
    c = f + 1 if f + 1 < len(sorted_data) else f
    return sorted_data[f] + (k - f) * (sorted_data[c] - sorted_data[f]) if c != f else sorted_data[f]


async def bench_http(host: str, port: int, n: int, keep_alive: bool = True) -> dict:
    """Benchmark HTTP POST"""
    latencies = []
    ok = 0
    errors = 0
    
    base_url = f"http://{host}:{port}"
    headers = {"Content-Type": "application/json"}
    
    async with httpx.AsyncClient() if keep_alive else httpx.AsyncClient() as client:
        for _ in range(n):
            t0 = time.perf_counter()
            try:
                resp = await asyncio.wait_for(
                    client.post(f"{base_url}/sensor/water", content=SAMPLE_PAYLOAD, headers=headers),
                    timeout=5.0
                )
                if resp.status_code in [200, 201]:
                    latencies.append((time.perf_counter() - t0) * 1000.0)
                    ok += 1
                else:
                    errors += 1
            except Exception as e:
                errors += 1
    
    return {
        "protocol": f"HTTP-POST-{'KeepAlive' if keep_alive else 'Close'}",
        "delivery_pct": round(ok / n * 100, 1) if n > 0 else 0,
        "mean_ms": round(statistics.mean(latencies), 2) if latencies else 0,
        "p50_ms": round(percentile(latencies, 50), 2),
        "p95_ms": round(percentile(latencies, 95), 2),
        "header_bytes": 185,
        "samples": n,
        "ok": ok,
        "errors": errors
    }


def bench_mqtt_sync(host: str, port: int, n: int, qos: int = 0) -> dict:
    """Benchmark MQTT publish"""
    latencies = []
    ok = 0
    errors = 0
    
    client = mqtt.Client(client_id=f"bench_{int(time.time())}")
    
    try:
        t0 = time.perf_counter()
        client.connect(host, port, keepalive=60)
        connect_time = (time.perf_counter() - t0) * 1000
        
        for _ in range(n):
            t0 = time.perf_counter()
            try:
                result = client.publish("sensor/water", SAMPLE_PAYLOAD, qos=qos)
                if result.rc == mqtt.MQTT_ERR_SUCCESS:
                    latencies.append((time.perf_counter() - t0) * 1000.0)
                    ok += 1
                else:
                    errors += 1
            except Exception:
                errors += 1
        
        client.disconnect()
        
    except Exception as e:
        errors = n
        ok = 0
    
    return {
        "protocol": f"MQTT-QoS{qos}",
        "delivery_pct": round(ok / n * 100, 1) if n > 0 else 0,
        "mean_ms": round(statistics.mean(latencies), 2) if latencies else 0,
        "p50_ms": round(percentile(latencies, 50), 2),
        "p95_ms": round(percentile(latencies, 95), 2),
        "header_bytes": 32 + qos * 2,
        "samples": n,
        "ok": ok,
        "errors": errors
    }


async def bench_coap(host: str, port: int, n: int, confirmable: bool = True) -> dict:
    """Benchmark CoAP POST"""
    ctx = await aiocoap.Context.create_client_context()
    mtype = aiocoap.CON if confirmable else aiocoap.NON
    
    latencies = []
    ok = 0
    errors = 0
    
    for _ in range(n):
        req = aiocoap.Message(
            code=aiocoap.POST,
            uri=f"coap://{host}:{port}/sensor/water",
            mtype=mtype,
            payload=SAMPLE_PAYLOAD,
            content_format=50
        )
        
        t0 = time.perf_counter()
        try:
            resp = await asyncio.wait_for(ctx.request(req).response, timeout=4.5)
            if resp.code.is_successful():
                latencies.append((time.perf_counter() - t0) * 1000.0)
                ok += 1
            else:
                errors += 1
        except Exception:
            errors += 1
    
    await ctx.shutdown()
    
    return {
        "protocol": f"CoAP-{'CON' if confirmable else 'NON'}",
        "delivery_pct": round(ok / n * 100, 1) if n > 0 else 0,
        "mean_ms": round(statistics.mean(latencies), 2) if latencies else 0,
        "p50_ms": round(percentile(latencies, 50), 2),
        "p95_ms": round(percentile(latencies, 95), 2),
        "header_bytes": 18,
        "samples": n,
        "ok": ok,
        "errors": errors
    }


def save_to_csv(results: list, label: str):
    """Save results to CSV file"""
    file_exists = False
    try:
        with open(CSV_FILE, 'r') as f:
            file_exists = True
    except FileNotFoundError:
        pass
    
    with open(CSV_FILE, 'a', newline='') as f:
        fieldnames = ['timestamp', 'scenario', 'protocol', 'delivery_pct', 'mean_ms', 'p50_ms', 'p95_ms', 
                      'header_bytes', 'samples', 'ok', 'errors']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        
        if not file_exists:
            writer.writeheader()
        
        for r in results:
            r['timestamp'] = datetime.now().isoformat()
            r['scenario'] = label
            writer.writerow(r)
    
    print(f"[CSV] Results saved to {CSV_FILE}")


async def run_benchmark(args):
    """Run all benchmarks"""
    results = []
    
    print(f"\n{'='*60}")
    print(f"BENCHMARK SCENARIO: {args.label}")
    print(f"{'='*60}")
    print(f"Samples per protocol: {args.samples}")
    print(f"HTTP Server: {args.http_host}:8000")
    print(f"MQTT Broker: {args.mqtt_host}:1883")
    print(f"CoAP Server: {args.coap_host}:5683")
    print(f"{'='*60}\n")
    
    # HTTP POST (Close connection)
    print("[1/6] Benchmarking HTTP POST (Close connection)...")
    r = await bench_http(args.http_host, 8000, args.samples, keep_alive=False)
    results.append(r)
    print(f"  Delivery: {r['delivery_pct']}%, P50: {r['p50_ms']}ms, P95: {r['p95_ms']}ms")
    
    # HTTP POST (Keep-Alive)
    print("[2/6] Benchmarking HTTP POST (Keep-Alive)...")
    r = await bench_http(args.http_host, 8000, args.samples, keep_alive=True)
    results.append(r)
    print(f"  Delivery: {r['delivery_pct']}%, P50: {r['p50_ms']}ms, P95: {r['p95_ms']}ms")
    
    # MQTT QoS 0
    print("[3/6] Benchmarking MQTT QoS 0...")
    r = bench_mqtt_sync(args.mqtt_host, 1883, args.samples, qos=0)
    results.append(r)
    print(f"  Delivery: {r['delivery_pct']}%, P50: {r['p50_ms']}ms, P95: {r['p95_ms']}ms")
    
    # MQTT QoS 1
    print("[4/6] Benchmarking MQTT QoS 1...")
    r = bench_mqtt_sync(args.mqtt_host, 1883, args.samples, qos=1)
    results.append(r)
    print(f"  Delivery: {r['delivery_pct']}%, P50: {r['p50_ms']}ms, P95: {r['p95_ms']}ms")
    
    # CoAP CON
    print("[5/6] Benchmarking CoAP CON...")
    r = await bench_coap(args.coap_host, 5683, args.samples, confirmable=True)
    results.append(r)
    print(f"  Delivery: {r['delivery_pct']}%, P50: {r['p50_ms']}ms, P95: {r['p95_ms']}ms")
    
    # CoAP NON
    print("[6/6] Benchmarking CoAP NON...")
    r = await bench_coap(args.coap_host, 5683, args.samples, confirmable=False)
    results.append(r)
    print(f"  Delivery: {r['delivery_pct']}%, P50: {r['p50_ms']}ms, P95: {r['p95_ms']}ms")
    
    # Save to CSV
    save_to_csv(results, args.label)
    
    # Print summary table
    print(f"\n{'='*80}")
    print(f"SUMMARY: {args.label}")
    print(f"{'='*80}")
    print(f"{'Protocol':<20} {'Delivery%':>10} {'Mean(ms)':>10} {'P50(ms)':>10} {'P95(ms)':>10} {'Hdr(B)':>8}")
    print("-" * 80)
    for r in results:
        print(f"{r['protocol']:<20} {r['delivery_pct']:>10.1f} {r['mean_ms']:>10.2f} {r['p50_ms']:>10.2f} {r['p95_ms']:>10.2f} {r['header_bytes']:>8}")
    print(f"{'='*80}\n")
    
    return results


async def main():
    parser = argparse.ArgumentParser(description="Benchmark HTTP vs MQTT vs CoAP")
    parser.add_argument("--http-host", default="localhost", help="HTTP server host")
    parser.add_argument("--mqtt-host", default="localhost", help="MQTT broker host")
    parser.add_argument("--coap-host", default="localhost", help="CoAP server host")
    parser.add_argument("--samples", type=int, default=30, help="Number of samples per protocol")
    parser.add_argument("--label", default="test", help="Scenario label for CSV")
    
    args = parser.parse_args()
    
    await run_benchmark(args)


if __name__ == "__main__":
    asyncio.run(main())
