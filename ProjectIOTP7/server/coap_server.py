# coap_server.py — Server CoAP RFC 7252 + Observe RFC 7641 + Aktuator + Battery (C6)
# Lab-5 Teknologi IoT — Prodi S1 Informatika FT UNIB
# Mendukung: Resource Discovery (/.well-known/core), WaterLevel Observable,
#             Actuator Siren (PUT), Battery Resource (C6 — GET + PUT ambang)

import asyncio
import json
import random
import time

import aiocoap
import aiocoap.resource as resource


# ---------------------------------------------------------------------------
# Resource 1: /sensor/water  — Observable (RFC 7641)
# ---------------------------------------------------------------------------
class WaterLevelResource(resource.ObservableResource):
    """Sensor ketinggian air — mendukung Observe RFC 7641."""

    def __init__(self):
        super().__init__()
        self.seq = 0
        self.water_cm = 120.0

    def get_link_description(self):
        return {
            "title": "Water Level Sensor",
            "rt": "unib.sensor.water",
            "obs": "",
            "ct": "50",
        }

    async def periodic_notify(self):
        """Dorong notifikasi otomatis ke seluruh observer setiap 3 detik."""
        while True:
            await asyncio.sleep(3.0)
            self.seq += 1
            self.water_cm = round(115.0 + random.uniform(0.0, 55.0), 1)
            self.updated_state()  # Memicu push RFC 7641 ke semua subscriber

    async def render_get(self, request):
        body = json.dumps(
            {"seq": self.seq, "water_cm": self.water_cm, "ts": time.time()}
        ).encode()
        return aiocoap.Message(
            code=aiocoap.CONTENT, payload=body, content_format=50
        )

    async def render_post(self, request):
        return aiocoap.Message(
            code=aiocoap.CREATED,
            payload=b'{"ok":true}',
            content_format=50,
        )


# ---------------------------------------------------------------------------
# Resource 2: /actuator/siren  — PUT untuk kendali aktuator
# ---------------------------------------------------------------------------
class SirenActuatorResource(resource.Resource):
    """Aktuator sirine — menerima PUT ON/OFF."""

    def __init__(self):
        super().__init__()
        self.state = "OFF"

    def get_link_description(self):
        return {
            "title": "Siren Actuator",
            "rt": "unib.actuator.siren",
            "ct": "50",
        }

    async def render_get(self, request):
        body = json.dumps({"siren": self.state}).encode()
        return aiocoap.Message(
            code=aiocoap.CONTENT, payload=body, content_format=50
        )

    async def render_put(self, request):
        payload = request.payload.decode("utf-8", errors="replace").strip()
        # Terima payload teks "ON"/"OFF" atau JSON {"state":"ON"}
        if payload.upper() in ("ON", "OFF"):
            self.state = payload.upper()
        else:
            try:
                data = json.loads(payload)
                self.state = str(data.get("state", self.state)).upper()
            except (json.JSONDecodeError, KeyError):
                return aiocoap.Message(code=aiocoap.BAD_REQUEST)
        print(f"[Siren] State => {self.state}")
        body = json.dumps({"siren": self.state, "ok": True}).encode()
        return aiocoap.Message(
            code=aiocoap.CHANGED, payload=body, content_format=50
        )


# ---------------------------------------------------------------------------
# Resource 3: /sensor/battery  — C6: GET tegangan + PUT ambang low_batt_v
# ---------------------------------------------------------------------------
class BatteryResource(resource.Resource):
    """
    Soal C6 — Resource baterai baru:
      GET  → mengembalikan tegangan_v dan persen_daya (%)
      PUT  → mengubah ambang peringatan baterai lemah (low_batt_v)
    """

    def __init__(self):
        super().__init__()
        self.low_batt_v: float = 3.4   # ambang default (volt)

    def get_link_description(self):
        return {
            "title": "Battery Monitor",
            "rt": "unib.sensor.battery",
            "ct": "50",
        }

    def _read_battery(self) -> dict:
        """Simulasi pembacaan ADC baterai Li-Ion 3.0–4.2 V."""
        voltage = round(3.0 + random.uniform(0.0, 1.2), 3)
        pct = round(max(0.0, (voltage - 3.0) / 1.2 * 100), 1)
        warn = voltage <= self.low_batt_v
        return {
            "voltage_v": voltage,
            "pct": pct,
            "low_batt_v": self.low_batt_v,
            "low_warn": warn,
        }

    async def render_get(self, request):
        body = json.dumps(self._read_battery()).encode()
        return aiocoap.Message(
            code=aiocoap.CONTENT, payload=body, content_format=50
        )

    async def render_put(self, request):
        try:
            data = json.loads(request.payload.decode())
            new_threshold = float(data["low_batt_v"])
            if not (2.5 <= new_threshold <= 4.2):
                raise ValueError("Ambang batas di luar rentang 2.5–4.2 V")
            self.low_batt_v = new_threshold
            print(f"[Battery] Ambang low_batt_v diperbarui => {self.low_batt_v} V")
            body = json.dumps({"ok": True, "low_batt_v": self.low_batt_v}).encode()
            return aiocoap.Message(
                code=aiocoap.CHANGED, payload=body, content_format=50
            )
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            body = json.dumps({"error": str(exc)}).encode()
            return aiocoap.Message(
                code=aiocoap.BAD_REQUEST, payload=body, content_format=50
            )


# ---------------------------------------------------------------------------
# Main — bangun Site dan daftarkan semua resource
# ---------------------------------------------------------------------------
async def main():
    root = resource.Site()

    # /.well-known/core — Resource Discovery RFC 6690
    root.add_resource(
        [".well-known", "core"],
        resource.WKCResource(root.get_resources_as_linkheader),
    )

    # /sensor/water
    water = WaterLevelResource()
    root.add_resource(["sensor", "water"], water)

    # /actuator/siren
    root.add_resource(["actuator", "siren"], SirenActuatorResource())

    # /sensor/battery  (C6)
    root.add_resource(["sensor", "battery"], BatteryResource())

    await aiocoap.Context.create_server_context(root, bind=("0.0.0.0", 5683))
    print("[CoAP] Server aktif pada udp://0.0.0.0:5683")
    print("[CoAP] Resources: /.well-known/core | /sensor/water | /actuator/siren | /sensor/battery")

    # Jalankan periodic notify untuk Observe
    await water.periodic_notify()


if __name__ == "__main__":
    asyncio.run(main())
