#!/usr/bin/env python3
"""
Minggu 4 — Edge Gateway Service (Final)
Mendukung:
1. Pembacaan Serial fisik (/dev/ttyUSB0, COMx), TCP/RFC2217 (--port), atau File Log Wokwi (--file)
2. Auto-reconnect loop saat koneksi serial/TCP terputus
3. Arsip biner lokal telemetry_archive.cbor (Tugas C3)
4. Offline Store-and-Forward berbasis SQLite pending_telemetry (Tugas C6)
5. Publikasi payload Protobuf v3 ke Local MQTT Broker (Mosquitto)
"""
import argparse
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone

import cbor2
import paho.mqtt.client as mqtt
import serial

try:
    import telemetry_pb2
except ImportError:
    sys.exit("Modul telemetry_pb2 tidak ditemukan. Jalankan: protoc --python_out=. telemetry.proto")


class OfflineStoreAndForward:
    def __init__(self, db_path: str = "gateway_buffer.db"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pending_telemetry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                payload_proto BLOB NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.conn.commit()

    def enqueue(self, payload_proto: bytes):
        now_iso = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            "INSERT INTO pending_telemetry (payload_proto, created_at) VALUES (?, ?)",
            (payload_proto, now_iso),
        )
        self.conn.commit()

    def flush_fifo(self, mqtt_client: mqtt.Client, topic: str) -> int:
        cursor = self.conn.execute(
            "SELECT id, payload_proto FROM pending_telemetry ORDER BY id ASC"
        )
        rows = cursor.fetchall()
        sent_count = 0

        for row_id, blob in rows:
            info = mqtt_client.publish(topic, payload=blob, qos=1)
            if info.rc == mqtt.MQTT_ERR_SUCCESS:
                self.conn.execute("DELETE FROM pending_telemetry WHERE id = ?", (row_id,))
                self.conn.commit()
                sent_count += 1
            else:
                break
        return sent_count

    def pending_count(self) -> int:
        cur = self.conn.execute("SELECT COUNT(*) FROM pending_telemetry")
        return cur.fetchone()[0]


def append_cbor_archive(record: dict, archive_path: str = "telemetry_archive.cbor"):
    with open(archive_path, "ab") as f:
        cbor2.dump(record, f)


def to_protobuf_bytes(d: dict) -> bytes:
    pkt = telemetry_pb2.TelemetryPacket(
        node_id=str(d.get("node_id", "ESP32_UNIB_01")),
        timestamp=int(d.get("timestamp", int(time.time()))),
        seq=int(d.get("seq", 0)),
        temp=float(d.get("temp", 0.0)),
        hum=float(d.get("hum", 0.0)),
        lux=int(d.get("lux", 0)),
        battery=float(d.get("battery", 0.0)),
        status=str(d.get("status", "ONLINE")),
    )
    return pkt.SerializeToString()


def process_record(
    data: dict,
    archive_path: str,
    store: OfflineStoreAndForward,
    client: mqtt.Client,
    topic: str,
    mqtt_connected: dict,
):
    # 1. Simpan rekaman ke arsip biner CBOR lokal (Tugas C3)
    append_cbor_archive(data, archive_path)

    # 2. Konversi ke biner Protocol Buffers v3
    pb_bytes = to_protobuf_bytes(data)

    # 3. Kirim ke broker MQTT atau antrekan ke SQLite jika broker offline (Tugas C6)
    if mqtt_connected["state"]:
        if store.pending_count() > 0:
            store.flush_fifo(client, topic)
        res = client.publish(topic, payload=pb_bytes, qos=1)
        if res.rc != mqtt.MQTT_ERR_SUCCESS:
            store.enqueue(pb_bytes)
    else:
        store.enqueue(pb_bytes)

    archive_size = os.path.getsize(archive_path)
    print(
        f"[RX] node={data.get('node_id')} seq={data.get('seq')} "
        f"T={data.get('temp')}C H={data.get('hum')}% | "
        f"Proto={len(pb_bytes)}B | ArsipCBOR={archive_size}B | QueueSQLite={store.pending_count()}"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=os.getenv("SERIAL_PORT", "socket://127.0.0.1:5555"))
    ap.add_argument("--file", default=os.getenv("WOKWI_FILE", None), help="Path file log Wokwi (opsional)")
    ap.add_argument("--baud", type=int, default=int(os.getenv("SERIAL_BAUD", "115200")))
    ap.add_argument("--mqtt-host", default=os.getenv("MQTT_HOST", "127.0.0.1"))
    ap.add_argument("--mqtt-port", type=int, default=int(os.getenv("MQTT_PORT", "1883")))
    ap.add_argument("--topic", default=os.getenv("MQTT_TOPIC", "unib/iot/telemetry"))
    ap.add_argument("--archive", default=os.getenv("ARCHIVE_CBOR", "telemetry_archive.cbor"))
    ap.add_argument("--db", default=os.getenv("SQLITE_DB", "gateway_buffer.db"))
    args = ap.parse_args()

    store = OfflineStoreAndForward(args.db)
    mqtt_connected = {"state": False}

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="unib-edge-gateway")

    def on_connect(c, userdata, flags, reason_code, properties):
        if reason_code == 0:
            mqtt_connected["state"] = True
            print(f"[MQTT] Terhubung ke broker {args.mqtt_host}:{args.mqtt_port}")
            flushed = store.flush_fifo(c, args.topic)
            if flushed > 0:
                print(f"[Store-and-Forward] {flushed} pesan tertunda terkirim ulang (FIFO).")

    def on_disconnect(c, userdata, flags, reason_code, properties):
        mqtt_connected["state"] = False
        print("[MQTT] Broker terputus. Pesan dialihkan ke buffer SQLite...")

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.reconnect_delay_set(min_delay=1, max_delay=10)
    client.connect_async(args.mqtt_host, args.mqtt_port, keepalive=30)
    client.loop_start()
    time.sleep(0.5)

    try:
        # Mode 1: Pembacaan dari file log Wokwi (--file)
        if args.file:
            print(f"[Gateway] Membaca simulasi log dari file: {args.file}")
            with open(args.file, encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not (line.startswith("{") and line.endswith("}")):
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        print("[File] Baris JSON tidak valid dilewati.")
                        continue
                    process_record(data, args.archive, store, client, args.topic, mqtt_connected)
                    time.sleep(2)
            print("[Gateway] Seluruh baris file log selesai diproses.")

        # Mode 2: Pembacaan aliran serial / TCP / RFC2217 dengan auto-reconnect (--port)
        else:
            print(f"[Gateway] Target serial: {args.port} @ {args.baud} baud")
            while True:
                ser = None
                try:
                    ser = serial.serial_for_url(args.port, baudrate=args.baud, timeout=3)
                    print(f"[Serial] Terhubung ke {args.port}")

                    while True:
                        raw_line = ser.readline()
                        if not raw_line:
                            continue

                        line = raw_line.decode("utf-8", errors="ignore").strip()
                        if not (line.startswith("{") and line.endswith("}")):
                            continue

                        try:
                            data = json.loads(line)
                        except json.JSONDecodeError:
                            print("[Serial] Potongan frame JSON tidak valid dibuang.")
                            continue

                        process_record(data, args.archive, store, client, args.topic, mqtt_connected)

                except (serial.SerialException, OSError) as e:
                    print(f"[Serial WARN] Koneksi terputus ({e}). Mencoba ulang dalam 3 detik...")
                    time.sleep(3)
                finally:
                    if ser and ser.is_open:
                        ser.close()

    except KeyboardInterrupt:
        print("\n[Gateway] Dimatikan oleh pengguna.")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()