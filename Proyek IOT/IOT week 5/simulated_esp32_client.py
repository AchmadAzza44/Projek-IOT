#!/usr/bin/env python3
"""
Simulator Klien ESP32 Lokal untuk Praktikum Minggu Ke-5 (Lab-3).
- seq ganjil  -> HTTP POST /api/v1/telemetry
- seq genap   -> WebSocket /ws/device/{node_id}
- Menerima ACTUATOR_CMD secara real-time via WebSocket dan membalas ACK.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import time

import httpx
import websockets


async def run_simulator(
    host: str,
    port: int,
    node_id: str,
    interval: float,
    duration: float,
    test_flood: bool,
) -> None:
    http_url = f"http://{host}:{port}/api/v1/telemetry"
    ws_url = f"ws://{host}:{port}/ws/device/{node_id}"

    pump_state = "OFF"
    seq = 1
    start_time = time.monotonic()

    async with httpx.AsyncClient(timeout=3.0) as http_client:
        async with websockets.connect(ws_url, ping_interval=15, ping_timeout=5) as ws:
            print(f"[SIMULATOR] Terhubung ke {ws_url}")

            async def listen_commands() -> None:
                nonlocal pump_state
                try:
                    async for raw_msg in ws:
                        t_recv = time.perf_counter()
                        data = json.loads(raw_msg)
                        if data.get("type") == "ACTUATOR_CMD":
                            pump_state = data.get("pump_state", "OFF")
                            source = data.get("source", "UNKNOWN")
                            ack = {
                                "type": "ACK",
                                "node_id": node_id,
                                "pump_state": pump_state,
                            }
                            await ws.send(json.dumps(ack))
                            dt_ms = (time.perf_counter() - t_recv) * 1000.0
                            print(
                                f"[WS-PUSH] Diterima perintah pump={pump_state} "
                                f"source={source} -> ACK terkirim ({dt_ms:.2f} ms)"
                            )
                except websockets.ConnectionClosed:
                    print("[SIMULATOR] Koneksi WebSocket ditutup oleh server.")

            listener_task = asyncio.create_task(listen_commands())

            try:
                while (time.monotonic() - start_time) < duration:
                    water_level = (
                        round(random.uniform(152.0, 185.0), 2)
                        if test_flood
                        else round(random.uniform(45.0, 120.0), 2)
                    )
                    payload = {
                        "node_id": node_id,
                        "seq": seq,
                        "temp_c": round(random.uniform(26.0, 32.5), 2),
                        "hum_pct": round(random.uniform(65.0, 88.0), 2),
                        "water_level_cm": water_level,
                        "pump_state": pump_state,
                    }
                    body = json.dumps(payload)

                    if seq % 2 == 1:
                        # seq ganjil: kirim via HTTP POST
                        resp = await http_client.post(http_url, json=payload)
                        print(
                            f"[HTTP POST #{seq}] Kode={resp.status_code} "
                            f"Payload={len(body.encode('utf-8'))} B "
                            f"air={water_level}cm resp={resp.json()}"
                        )
                    else:
                        # seq genap: kirim via WebSocket
                        await ws.send(body)
                        print(
                            f"[WS SEND  #{seq}] Payload={len(body.encode('utf-8'))} B "
                            f"air={water_level}cm"
                        )

                    seq += 1
                    await asyncio.sleep(interval)
            finally:
                listener_task.cancel()
                try:
                    await listener_task
                except asyncio.CancelledError:
                    pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulator Klien ESP32 Lokal Lab-3")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--node-id", default="esp32-bengkulu-01")
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--duration", type=float, default=30.0)
    parser.add_argument(
        "--test-flood",
        action="store_true",
        help="Simulasikan water_level_cm >= 150.0 untuk menguji Auto-Flood Guard",
    )
    args = parser.parse_args()
    asyncio.run(
        run_simulator(
            args.host,
            args.port,
            args.node_id,
            args.interval,
            args.duration,
            args.test_flood,
        )
    )


if __name__ == "__main__":
    main()
