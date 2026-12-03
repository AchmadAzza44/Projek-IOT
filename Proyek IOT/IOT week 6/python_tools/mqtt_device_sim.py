#!/usr/bin/env python3
"""
mqtt_device_sim.py
==================
Simulator perangkat IoT ESP32 kebun kopi - Praktikum Minggu 6, Lab-4 IoT FT UNIB.

Fitur:
  - Publish telemetri (suhu, kelembaban, lengas tanah) secara periodik
  - LWT (Last Will & Testament) terdaftar dengan retain=True
  - --crash-after N   : keluar paksa via os._exit(1) TANPA DISCONNECT -> memicu LWT
  - --persistent      : clean_session=False
  - QoS 0, 1, 2
  - C6: auto-alert jika soil_moisture_pct < 30

Penggunaan:
  python mqtt_device_sim.py --qos 1
  python mqtt_device_sim.py --qos 1 --keepalive 10 --crash-after 15
  python mqtt_device_sim.py --qos 2 --count 5
  python mqtt_device_sim.py --persistent --client-id esp32-sim-01 --qos 1
"""

import argparse
import datetime
import json
import math
import os
import random
import sys
import time

import paho.mqtt.client as mqtt


# ---------------------------------------------------------------------------
# Topik
# ---------------------------------------------------------------------------
GROUP_ID  = "rejang-lebong"
KEBUN_ID  = "kebun-kopi"
NODE_ID   = "node-01"

BASE          = f"unib/{GROUP_ID}/{KEBUN_ID}/{NODE_ID}"
T_TELEMETRY   = f"{BASE}/telemetry"
T_STATUS      = f"{BASE}/status"
T_CMD_PUMP    = f"{BASE}/cmd/pump"
T_ALERT       = f"{BASE}/alert"


# ---------------------------------------------------------------------------
# Argumen CLI
# ---------------------------------------------------------------------------
def parse_args():
    p = argparse.ArgumentParser(
        description="MQTT Device Simulator - Lab-4 IoT FT UNIB"
    )
    p.add_argument("--host",        default="127.0.0.1")
    p.add_argument("--port",        type=int, default=1883)
    p.add_argument("--qos",         type=int, default=1, choices=[0, 1, 2])
    p.add_argument("--keepalive",   type=int, default=60)
    p.add_argument("--interval",    type=float, default=3.0,
                   help="Interval kirim telemetri (detik)")
    p.add_argument("--count",       type=int, default=0,
                   help="Jumlah pesan, 0 = tak terbatas")
    p.add_argument("--crash-after", type=int, default=0,
                   help="os._exit(1) setelah N detik -- memicu LWT")
    p.add_argument("--persistent",  action="store_true",
                   help="clean_session=False")
    p.add_argument("--client-id",   default="esp32-sim-node01")
    p.add_argument("--node-id",     default=NODE_ID)
    return p.parse_args()


# ---------------------------------------------------------------------------
# Simulasi sensor
# ---------------------------------------------------------------------------
def sensor_data(node_id: str, seq: int) -> dict:
    t = time.time()
    suhu      = round(28.0 + 4.0 * math.sin(t / 60) + random.uniform(-0.5, 0.5), 2)
    lembab    = round(70.0 + 15.0 * math.cos(t / 90) + random.uniform(-2.0, 2.0), 1)
    soil      = round(max(10.0, min(90.0,
                    50.0 + 20.0 * math.sin(t / 120) + random.uniform(-3, 3))), 1)
    return {
        "node_id":           node_id,
        "seq":               seq,
        "timestamp":         datetime.datetime.now().isoformat(timespec="seconds"),
        "suhu_c":            suhu,
        "kelembaban_pct":    lembab,
        "soil_moisture_pct": soil,
        "pompa_aktif":       False,
    }


# ---------------------------------------------------------------------------
# Callbacks  (paho-mqtt 2.x)
# ---------------------------------------------------------------------------
def on_connect(client, userdata, flags, reason_code, properties):
    args = userdata["args"]
    if reason_code == 0 or str(reason_code) == "Success":
        # Publish status ONLINE retained
        online = json.dumps({
            "node_id":   args.node_id,
            "status":    "online",
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
        })
        client.publish(T_STATUS, payload=online, qos=1, retain=True)
        client.subscribe(T_CMD_PUMP, qos=1)
        print(f"[{now()}] [TERHUBUNG]  client_id={args.client_id}")
        print(f"           Status ONLINE (Retained) -> {T_STATUS}")
        print(f"           Subscribe -> {T_CMD_PUMP}\n")
        userdata["connected"] = True
    else:
        print(f"[{now()}] [GAGAL KONEKSI] {reason_code}")


def on_message(client, userdata, msg):
    payload = msg.payload.decode("utf-8", errors="replace").strip()
    print(f"[{now()}] [PERINTAH] topik={msg.topic}  payload={payload}")
    if payload.upper() == "ON":
        print("           Pompa DINYALAKAN")
    elif payload.upper() == "OFF":
        print("           Pompa DIMATIKAN")


def on_publish(client, userdata, mid, reason_codes=None, properties=None):
    # Hanya log untuk QoS > 0
    pass


def on_disconnect(client, userdata, disconnect_flags, reason_code, properties):
    print(f"[{now()}] [TERPUTUS]  reason={reason_code}")


# ---------------------------------------------------------------------------
# Utilitas
# ---------------------------------------------------------------------------
def now():
    return datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    args = parse_args()
    clean_session = not args.persistent

    print("=" * 62)
    print("   MQTT Device Simulator  |  Lab-4 IoT FT UNIB")
    print("=" * 62)
    print(f"   Broker       : {args.host}:{args.port}")
    print(f"   Client ID    : {args.client_id}")
    print(f"   QoS          : {args.qos}")
    print(f"   Keep-Alive   : {args.keepalive}s")
    print(f"   Interval     : {args.interval}s")
    print(f"   Count        : {'tak terbatas' if args.count == 0 else args.count}")
    print(f"   Persistent   : {args.persistent}")
    if args.crash_after > 0:
        print(f"   CRASH setelah: {args.crash_after}s  (LWT akan terpicu)")
    print(f"   Telemetri    : {T_TELEMETRY}")
    print(f"   Status       : {T_STATUS}")
    print("=" * 62)
    print("Ctrl+C = keluar normal (LWT TIDAK terpicu).\n")

    # LWT payload
    lwt_payload = json.dumps({
        "node_id":   args.node_id,
        "status":    "offline",
        "reason":    "lwt_unexpected_disconnect",
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
    })

    userdata = {"args": args, "connected": False}

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=args.client_id,
        clean_session=clean_session,
        protocol=mqtt.MQTTv311,
        userdata=userdata,
    )

    # Daftarkan LWT SEBELUM connect
    client.will_set(T_STATUS, payload=lwt_payload, qos=1, retain=True)

    client.on_connect    = on_connect
    client.on_message    = on_message
    client.on_publish    = on_publish
    client.on_disconnect = on_disconnect

    try:
        client.connect(args.host, args.port, keepalive=args.keepalive)
    except Exception as exc:
        print(f"[{now()}] [ERROR] Tidak dapat konek: {exc}", file=sys.stderr)
        sys.exit(1)

    client.loop_start()

    # Tunggu koneksi
    for _ in range(30):
        if userdata["connected"]:
            break
        time.sleep(0.2)
    else:
        print(f"[{now()}] [ERROR] Timeout menunggu koneksi.")
        sys.exit(1)

    t_start = time.time()
    seq     = 0

    try:
        while True:
            # --- crash-after ---
            if args.crash_after > 0 and (time.time() - t_start) >= args.crash_after:
                print(f"\n[{now()}] [CRASH] os._exit(1) -- DISCONNECT tidak dikirim!")
                print(f"           Broker memicu LWT setelah ~{1.5 * args.keepalive:.0f}s")
                os._exit(1)

            seq += 1
            data    = sensor_data(args.node_id, seq)
            payload = json.dumps(data, ensure_ascii=False)

            result = client.publish(T_TELEMETRY, payload=payload, qos=args.qos)
            print(f"[{now()}] [PUBLISH] QoS={args.qos}  seq={seq}  mid={result.mid}")
            print(f"           suhu={data['suhu_c']}C  "
                  f"lembab={data['kelembaban_pct']}%  "
                  f"tanah={data['soil_moisture_pct']}%")

            # --- C6: peringatan kering otomatis ---
            if data["soil_moisture_pct"] < 30.0:
                alert = json.dumps({
                    "node_id":           args.node_id,
                    "alert":             "TANAH_KERING",
                    "soil_moisture_pct": data["soil_moisture_pct"],
                    "timestamp":         data["timestamp"],
                })
                client.publish(T_ALERT, payload=alert, qos=1, retain=False)
                print(f"           [C6-ALERT] TANAH_KERING -> {T_ALERT}")

            if args.count > 0 and seq >= args.count:
                print(f"\n[{now()}] [SELESAI] {seq} pesan terkirim.")
                break

            time.sleep(args.interval)

    except KeyboardInterrupt:
        print(f"\n[{now()}] [STOP] Ctrl+C -- DISCONNECT normal, LWT tidak terpicu.")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
