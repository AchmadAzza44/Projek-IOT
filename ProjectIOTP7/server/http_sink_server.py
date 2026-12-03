# http_sink_server.py — Server HTTP/1.1 FastAPI untuk Benchmarking Lab-5
# Lab-5 Teknologi IoT — Prodi S1 Informatika FT UNIB
#
# Jalankan: uvicorn http_sink_server:app --host 0.0.0.0 --port 8000

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
import time

app = FastAPI(title="HTTP Sink Server — Lab-5 IoT UNIB")


@app.post("/sensor/water")
async def sink_water(request: Request):
    """Endpoint penerima telemetri — digunakan oleh benchmark_protocols.py."""
    body = await request.body()
    return JSONResponse(
        content={"ok": True, "bytes": len(body), "ts": time.time()},
        status_code=201,
    )


@app.get("/sensor/water")
async def get_water():
    return JSONResponse(
        content={"water_cm": 142.5, "ts": time.time()},
        status_code=200,
    )


@app.get("/health")
async def health():
    return {"status": "ok"}
