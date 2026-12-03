#!/usr/bin/env python3
"""
Minggu 4 — Eksperimen 2: Benchmark Serialisasi (JSON vs CBOR vs Protobuf v3)
"""
import json
import sys
import time
import cbor2

try:
    import telemetry_pb2
except ImportError:
    sys.exit("Modul telemetry_pb2 tidak ditemukan. Jalankan: protoc --python_out=. telemetry.proto")


def main():
    data = {
        "node_id": "ESP32_UNIB_01",
        "timestamp": 1794212500,
        "seq": 1024,
        "temp": 29.85,
        "hum": 78.4,
        "lux": 650,
        "battery": 3.95,
        "status": "ONLINE",
    }
    N = 10_000

    # 1. Benchmark JSON
    t0 = time.perf_counter()
    for _ in range(N):
        jb = json.dumps(data, separators=(",", ":")).encode("utf-8")
    t_json = ((time.perf_counter() - t0) / N) * 1e6

    # 2. Benchmark CBOR
    t0 = time.perf_counter()
    for _ in range(N):
        cb = cbor2.dumps(data)
    t_cbor = ((time.perf_counter() - t0) / N) * 1e6

    # 3. Benchmark Protocol Buffers v3
    t0 = time.perf_counter()
    for _ in range(N):
        pkt = telemetry_pb2.TelemetryPacket(**data)
        pb = pkt.SerializeToString()
    t_proto = ((time.perf_counter() - t0) / N) * 1e6

    print(f"JSON={len(jb)}B ({t_json:.2f}us) | CBOR={len(cb)}B ({t_cbor:.2f}us) | Proto={len(pb)}B ({t_proto:.2f}us)\n")
    print("=" * 72)
    print(f"{'Format':<22}{'Ukuran (B)':<14}{'Encode (us)':<16}{'Reduksi vs JSON':<18}")
    print("-" * 72)

    results = [
        ("JSON (RFC 8259)", len(jb), t_json),
        ("CBOR (RFC 8949)", len(cb), t_cbor),
        ("Protocol Buffers v3", len(pb), t_proto),
    ]
    base_size = len(jb)
    for name, size, us in results:
        red = (1 - (size / base_size)) * 100
        print(f"{name:<22}{size:<14}{us:<16.2f}{red:>6.1f}%")
    print("=" * 72)


if __name__ == "__main__":
    main()