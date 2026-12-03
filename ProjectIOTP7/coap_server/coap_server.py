#!/usr/bin/env python3
"""
CoAP Server untuk Lab-5 Minggu 7
- Resource Discovery (/.well-known/core)
- Water Level Sensor dengan Observe (RFC 7641)
- Actuator Siren (PUT)
- Battery Sensor (C6)
"""

import asyncio
import random
import logging
import json
import aiocoap
import aiocoap.resource as resource

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CoAP-Server")


class WaterLevelResource(resource.ObservableResource):
    """Resource sensor level air dengan Observe (RFC 7641)"""
    
    def __init__(self):
        super().__init__()
        self.water_cm = 120.0
        self.seq = 0
        self.notify_task = None
    
    async def render_get(self, request):
        """Handler GET request"""
        return aiocoap.Message(
            code=aiocoap.CONTENT,
            payload=self._build_payload(),
            content_format=50
        )
    
    async def render_post(self, request):
        """Handler POST request"""
        return aiocoap.Message(
            code=aiocoap.CREATED,
            payload=b'{"ok":true}',
            content_format=50
        )
    
    def get_link_description(self):
        """Deskripsi untuk Resource Discovery (RFC 6690)"""
        return {
            "title": "Water Level Sensor",
            "rt": "unib.sensor.water",
            "obs": "",
            "ct": "50",
            "if": "sensor"
        }
    
    def _build_payload(self):
        """Bangun payload JSON"""
        data = {
            "water_cm": self.water_cm,
            "seq": self.seq,
            "unit": "cm"
        }
        return json.dumps(data).encode('utf-8')
    
    async def start_periodic_notify(self):
        """Kirim notifikasi otomatis setiap 3 detik"""
        while True:
            await asyncio.sleep(3.0)
            self.seq += 1
            self.water_cm = round(115.0 + random.uniform(0.0, 55.0), 1)
            logger.info(f"[OBSERVE] Notifikasi #{self.seq}: water_cm = {self.water_cm}")
            self.updated_state()


class ActuatorSirenResource(resource.Resource):
    """Resource aktuator siren dengan PUT"""
    
    def __init__(self):
        super().__init__()
        self.state = "OFF"
    
    def get_link_description(self):
        return {
            "title": "Siren Actuator",
            "rt": "unib.actuator.siren",
            "ct": "50",
            "if": "actuator"
        }
    
    async def render_get(self, request):
        return aiocoap.Message(
            code=aiocoap.CONTENT,
            payload=json.dumps({"siren": self.state}).encode('utf-8'),
            content_format=50
        )
    
    async def render_put(self, request):
        """Handler PUT untuk mengubah state siren"""
        try:
            payload = request.payload.decode('utf-8').strip().upper()
            # Handle JSON format
            if payload.startswith('{'):
                data = json.loads(request.payload.decode('utf-8'))
                payload = data.get("siren", data.get("state", "")).upper()
            
            if payload in ["ON", "OFF"]:
                self.state = payload
                logger.info(f"[ACTUATOR] Siren diubah ke: {self.state}")
                return aiocoap.Message(
                    code=aiocoap.CHANGED,
                    payload=json.dumps({"siren": self.state}).encode('utf-8'),
                    content_format=50
                )
            else:
                return aiocoap.Message(
                    code=aiocoap.BAD_REQUEST,
                    payload=b'{"error":"Invalid state. Use ON or OFF"}',
                    content_format=50
                )
        except Exception as e:
            return aiocoap.Message(
                code=aiocoap.BAD_REQUEST,
                payload=json.dumps({"error": str(e)}).encode(),
                content_format=50
            )


class BatteryResource(resource.Resource):
    """
    Resource sensor baterai (C6)
    - GET: mengembalikan tegangan dan persentase
    - PUT: mengubah ambang batas low_batt_v
    """
    
    def __init__(self):
        super().__init__()
        self.voltage = 3.7
        self.percentage = 85
        self.low_batt_v = 3.3
    
    def get_link_description(self):
        return {
            "title": "Battery Sensor",
            "rt": "unib.sensor.battery",
            "ct": "50",
            "if": "sensor"
        }
    
    def _build_payload(self):
        data = {
            "voltage_v": round(self.voltage, 2),
            "percentage": self.percentage,
            "low_batt_threshold_v": self.low_batt_v,
            "warning": self.voltage < self.low_batt_v
        }
        return json.dumps(data).encode('utf-8')
    
    async def render_get(self, request):
        # Simulasi perubahan tegangan
        self.voltage = round(3.0 + random.uniform(0.0, 1.2), 2)
        self.percentage = int((self.voltage - 2.8) / 1.4 * 100)
        self.percentage = max(0, min(100, self.percentage))
        logger.info(f"[BATTERY] GET: voltage={self.voltage}V, pct={self.percentage}%")
        return aiocoap.Message(
            code=aiocoap.CONTENT,
            payload=self._build_payload(),
            content_format=50
        )
    
    async def render_put(self, request):
        """PUT untuk mengubah ambang batas low_batt_v"""
        try:
            data = json.loads(request.payload.decode('utf-8'))
            if "low_batt_v" in data:
                new_threshold = float(data["low_batt_v"])
                if 2.5 <= new_threshold <= 4.0:
                    self.low_batt_v = new_threshold
                    logger.info(f"[BATTERY] Threshold diubah ke: {self.low_batt_v}V")
                    return aiocoap.Message(
                        code=aiocoap.CHANGED,
                        payload=self._build_payload(),
                        content_format=50
                    )
                else:
                    return aiocoap.Message(
                        code=aiocoap.BAD_REQUEST,
                        payload=b'{"error":"threshold must be 2.5-4.0 V"}',
                        content_format=50
                    )
            else:
                return aiocoap.Message(
                    code=aiocoap.BAD_REQUEST,
                    payload=b'{"error":"missing low_batt_v"}',
                    content_format=50
                )
        except Exception as e:
            return aiocoap.Message(
                code=aiocoap.BAD_REQUEST,
                payload=json.dumps({"error": str(e)}).encode(),
                content_format=50
            )


async def main():
    # Setup CoAP server
    root = resource.Site()
    
    # Tambahkan resources
    water_resource = WaterLevelResource()
    root.add_resource(['.well-known', 'core'],
        resource.WKCResource(root.get_resources_as_linkheader))
    root.add_resource(['sensor', 'water'], water_resource)
    root.add_resource(['actuator', 'siren'], ActuatorSirenResource())
    root.add_resource(['sensor', 'battery'], BatteryResource())
    
    # Start periodic notification
    asyncio.create_task(water_resource.start_periodic_notify())
    
    # Jalankan server
    logger.info("CoAP Server berjalan di UDP port 5683...")
    await aiocoap.Context.create_server_context(root, bind=("0.0.0.0", 5683))
    
    # Run forever
    await asyncio.get_running_loop().create_future()


if __name__ == "__main__":
    asyncio.run(main())
