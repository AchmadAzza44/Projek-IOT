"""
HTTP Server (FastAPI) untuk Lab-5 Minggu 7
- Endpoint sensor water level
- Endpoint actuator siren
- Endpoint battery
"""

from fastapi import FastAPI
from fastapi.responses import JSONResponse
import random
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("HTTP-Server")

app = FastAPI(title="Lab-5 HTTP Server")

# Global state
sensor_data = {
    "water_cm": 120.0,
    "battery_v": 3.7,
    "battery_pct": 85
}

siren_state = "OFF"
low_batt_threshold = 3.3


@app.get("/")
async def root():
    return {"message": "Lab-5 HTTP Server Active", "timestamp": time.time()}


@app.get("/sensor/water")
async def get_water_level():
    """GET water level sensor"""
    sensor_data["water_cm"] = round(115.0 + random.uniform(0.0, 55.0), 1)
    logger.info(f"GET /sensor/water: {sensor_data['water_cm']} cm")
    return JSONResponse(content={
        "water_cm": sensor_data["water_cm"],
        "unit": "cm",
        "timestamp": time.time()
    })


@app.post("/sensor/water")
async def post_water_level(data: dict):
    """POST water level data"""
    logger.info(f"POST /sensor/water: {data}")
    return JSONResponse(content={"ok": True, "received": data})


@app.get("/actuator/siren")
async def get_siren():
    """GET siren state"""
    return JSONResponse(content={"siren": siren_state})


@app.put("/actuator/siren")
async def put_siren(data: dict):
    """PUT siren state (ON/OFF)"""
    global siren_state
    new_state = data.get("siren", data.get("state", "")).upper()
    if new_state in ["ON", "OFF"]:
        siren_state = new_state
        logger.info(f"PUT /actuator/siren: {siren_state}")
        return JSONResponse(content={"siren": siren_state, "ok": True})
    return JSONResponse(content={"error": "Invalid state. Use ON or OFF"}, status_code=400)


@app.get("/sensor/battery")
async def get_battery():
    """GET battery status"""
    voltage = round(3.0 + random.uniform(0.0, 1.2), 2)
    percentage = int((voltage - 2.8) / 1.4 * 100)
    percentage = max(0, min(100, percentage))
    warning = voltage < low_batt_threshold
    
    return JSONResponse(content={
        "voltage_v": voltage,
        "percentage": percentage,
        "low_batt_threshold_v": low_batt_threshold,
        "warning": warning
    })


@app.put("/sensor/battery")
async def put_battery_threshold(data: dict):
    """PUT battery threshold"""
    global low_batt_threshold
    if "low_batt_v" in data:
        new_threshold = float(data["low_batt_v"])
        if 2.5 <= new_threshold <= 4.0:
            low_batt_threshold = new_threshold
            logger.info(f"PUT /sensor/battery: threshold={low_batt_threshold}V")
            return JSONResponse(content={"low_batt_threshold_v": low_batt_threshold, "ok": True})
    return JSONResponse(content={"error": "Invalid threshold"}, status_code=400)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "http-server"}
