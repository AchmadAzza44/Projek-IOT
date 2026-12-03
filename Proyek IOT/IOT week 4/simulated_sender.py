#!/usr/bin/env python3
"""
Minggu 4 — Simulator Pengirim Serial ESP32
Mendukung mode TCP Loopback (Windows/Linux/Docker) dan PTY (Linux/macOS).
"""
import argparse
import json
import os
import random
import socket
import sys
import time


def generate_payload(seq: int) -> str:
    data = {
        "node_id": "ESP32_UNIB_01",
        "timestamp": int(time.time()),
        "seq": seq,
        "temp": round(random.uniform(26.5, 32.5), 2),
        "hum": round(random.uniform(65.0, 88.0), 1),
        "lux": random.randint(250, 950),
        "battery": round(random.uniform(3.75, 4.18), 2),
        "status": "ONLINE",
    }
    return json.dumps(data, separators=(",", ":")) + "\n"


def run_tcp_simulator(host: str = "0.0.0.0", port: int = 5555):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen(1)
    print(f"[Simulator TCP] Aktif di socket://127.0.0.1:{port} (menunggu gateway)...")

    seq = 1
    try:
        while True:
            conn, addr = srv.accept()
            print(f"[Simulator TCP] Gateway terhubung dari {addr}")
            with conn:
                try:
                    while True:
                        line = generate_payload(seq)
                        conn.sendall(line.encode("utf-8"))
                        print(f"[TX #{seq}] {line.strip()}")
                        seq += 1
                        time.sleep(2)
                except (BrokenPipeError, ConnectionResetError):
                    print("[Simulator TCP] Koneksi gateway terputus, menunggu reconnect...")
    except KeyboardInterrupt:
        print("\n[Simulator] Dihentikan.")
    finally:
        srv.close()


def run_pty_simulator():
    if os.name == "nt":
        sys.exit("Mode PTY hanya tersedia di Linux/macOS. Gunakan --mode tcp di Windows.")
    import pty

    master_fd, slave_fd = pty.openpty()
    slave_name = os.ttyname(slave_fd)
    print(f"[Simulator PTY] Port serial virtual aktif di: {slave_name}")

    seq = 1
    try:
        while True:
            line = generate_payload(seq)
            os.write(master_fd, line.encode("utf-8"))
            print(f"[TX #{seq}] {line.strip()}")
            seq += 1
            time.sleep(2)
    except KeyboardInterrupt:
        print("\n[Simulator] Dihentikan.")
    finally:
        os.close(master_fd)
        os.close(slave_fd)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["tcp", "pty"], default="tcp", help="Mode virtual serial")
    ap.add_argument("--port", type=int, default=5555, help="Port TCP (mode tcp)")
    args = ap.parse_args()

    if args.mode == "pty":
        run_pty_simulator()
    else:
        run_tcp_simulator(port=args.port)