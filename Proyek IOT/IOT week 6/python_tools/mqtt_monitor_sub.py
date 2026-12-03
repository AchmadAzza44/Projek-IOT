#!/usr/bin/env python3
"""
mqtt_monitor_sub.py
===================
Subscriber monitor - Praktikum Minggu 6, Lab-4 IoT FT UNIB.

Menampilkan setiap pesan masuk lengkap dengan flag RETAINED,
SessionPresent untuk Persistent Session, QoS, dan timestamp.

Penggunaan:
  python mqtt_monitor_sub.py
  python mqtt_monitor_sub.py --topic "unib/rejang-lebong/kebun-kopi/#" --qos 2
  python mqtt_monitor_sub.py --persistent --client-id tim01-sub --qos 1
"""

import argparse
import datetime
import json
import sys

import paho.mqtt.client as mqtt


# ---------------------------------------------------------------------------
# Argumen CLI
# ---------------------------------------------------------------------------
def parse_args():
    p = argparse.ArgumentParser(
        description="MQTT Monitor Subscriber - Lab-4 IoT FT UNIB"
    )
    p.add_argument("--host",       default="127.0.0.1")
    p.add_argument("--port",       type=int, default=1883)
    p.add_argument("--topic",      default="unib/rejang-lebong/kebun-kopi/#")
    p.add_argument("--qos",        type=int, default=1, choices=[0, 1, 2])
    p.add_argument("--persistent", action="store_true",
                   help="clean_session=False (Persistent Session)")
    p.add_argument("--client-id",  default="monitor-sub-01")
    return p.parse_args()


# ---------------------------------------------------------------------------
# Callbacks  (paho-mqtt 2.x  CallbackAPIVersion.VERSION2)
# ---------------------------------------------------------------------------
def on_connect(client, userdata, flags, reason_code, properties):
    # flags adalah ConnectFlags object di paho 2.x
    session_present = bool(getattr(flags, "session_present", False))
    ts = now()
    if reason_code == 0 or str(reason_code) == "Success":
        print(f"\n[{ts}] [TERHUBUNG] ke broker {userdata['host']}:{userdata['port']}")
        print(f"           SessionPresent={session_present} "
              f"({'sesi lama dipulihkan' if session_present else 'sesi baru'})")
        client.subscribe(userdata["topic"], qos=userdata["qos"])
        print(f"           Subscribe -> {userdata['topic']}  QoS={userdata['qos']}\n")
    else:
        print(f"[{ts}] [GAGAL] koneksi ditolak: {reason_code}")
        sys.exit(1)


def on_subscribe(client, userdata, mid, reason_codes, properties):
    if isinstance(reason_codes, list):
        granted = reason_codes[0]
    else:
        granted = reason_codes
    print(f"[{now()}] [SUBSCRIBE OK]  mid={mid}  granted_QoS={granted}")


def on_message(client, userdata, msg):
    ts = now()
    retained = "[RETAINED] " if msg.retain else ""
    try:
        payload_str = json.dumps(
            json.loads(msg.payload.decode("utf-8")), ensure_ascii=False, indent=2
        )
    except Exception:
        payload_str = msg.payload.decode("utf-8", errors="replace")

    print(f"[{ts}] {retained}TOPIK={msg.topic}  QoS={msg.qos}")
    print(f"           PAYLOAD: {payload_str}\n")


def on_disconnect(client, userdata, disconnect_flags, reason_code, properties):
    print(f"[{now()}] [TERPUTUS] reason={reason_code}")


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
    print("   MQTT Monitor Subscriber  |  Lab-4 IoT FT UNIB")
    print("=" * 62)
    print(f"   Broker      : {args.host}:{args.port}")
    print(f"   Topik       : {args.topic}")
    print(f"   QoS         : {args.qos}")
    print(f"   Client ID   : {args.client_id}")
    print(f"   Persistent  : {args.persistent}  (clean_session={clean_session})")
    print("=" * 62)
    print("Tekan Ctrl+C untuk keluar.\n")

    userdata = {
        "topic": args.topic,
        "qos":   args.qos,
        "host":  args.host,
        "port":  args.port,
    }

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=args.client_id,
        clean_session=clean_session,
        protocol=mqtt.MQTTv311,
        userdata=userdata,
    )

    client.on_connect    = on_connect
    client.on_subscribe  = on_subscribe
    client.on_message    = on_message
    client.on_disconnect = on_disconnect

    try:
        client.connect(args.host, args.port, keepalive=60)
        client.loop_forever()
    except KeyboardInterrupt:
        print(f"\n[{now()}] [STOP] Ctrl+C -- DISCONNECT dikirim ke broker.")
        client.disconnect()
    except Exception as exc:
        print(f"[{now()}] [ERROR] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
