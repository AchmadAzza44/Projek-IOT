from __future__ import annotations

import logging
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("lab05-backend")

app = FastAPI(
    title="Lab-3 IoT: HTTP/REST & WebSocket Full-Duplex",
    description="Server FastAPI + Uvicorn untuk Praktikum Minggu Ke-5 Teknologi IoT FT UNIB",
    version="1.0.0",
)


class TelemetryPayload(BaseModel):
    node_id: str = Field(..., min_length=3, max_length=40)
    seq: int = Field(..., ge=0)
    temp_c: float = Field(..., ge=-40.0, le=85.0)
    hum_pct: float = Field(..., ge=0.0, le=100.0)
    water_level_cm: float = Field(..., ge=0.0, le=500.0)
    pump_state: Literal["ON", "OFF"] = "OFF"


# Penyimpanan in-memory
telemetry_history: deque[dict[str, Any]] = deque(maxlen=500)
device_state: dict[str, Literal["ON", "OFF"]] = {}
device_sockets: dict[str, WebSocket] = {}
dashboard_sockets: set[WebSocket] = set()
pending_push_ts: dict[str, float] = {}


async def broadcast_dashboards(message: dict[str, Any]) -> None:
    """Mengirim pesan JSON real-time ke seluruh klien dashboard browser yang terhubung."""
    disconnected: list[WebSocket] = []
    for ws in list(dashboard_sockets):
        try:
            await ws.send_json(message)
        except Exception:
            disconnected.append(ws)
    for ws in disconnected:
        dashboard_sockets.discard(ws)


async def push_command_to_device(
    node_id: str,
    pump_state: Literal["ON", "OFF"],
    source: str = "DASHBOARD",
) -> dict[str, Any]:
    """Mengirim perintah aktuator secara instan ke perangkat melalui WebSocket."""
    device_state[node_id] = pump_state
    sent_ts = time.perf_counter()
    pending_push_ts[node_id] = sent_ts

    cmd_payload = {
        "type": "ACTUATOR_CMD",
        "node_id": node_id,
        "pump_state": pump_state,
        "source": source,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    ws = device_sockets.get(node_id)
    delivered = False
    if ws is not None:
        try:
            await ws.send_json(cmd_payload)
            delivered = True
            logger.info(
                "[WS-PUSH] node=%s pump_state=%s source=%s",
                node_id,
                pump_state,
                source,
            )
        except Exception as exc:
            logger.warning("Gagal mengirim WS-PUSH ke %s: %s", node_id, exc)
            device_sockets.pop(node_id, None)
    else:
        logger.info(
            "[WS-PUSH-QUEUED] node=%s belum terhubung WS, desired_pump_state=%s source=%s",
            node_id,
            pump_state,
            source,
        )

    event = {
        "type": "CMD_SENT",
        "data": {
            "node_id": node_id,
            "pump_state": pump_state,
            "source": source,
            "delivered_ws": delivered,
            "timestamp": cmd_payload["timestamp"],
        },
    }
    await broadcast_dashboards(event)
    return event["data"]


async def process_telemetry_record(
    payload: TelemetryPayload,
    transport: Literal["HTTP_POST", "WEBSOCKET"],
) -> dict[str, Any]:
    """Menyimpan telemetri, menyiarkan ke dashboard, dan menjalankan Auto-Flood Guard."""
    record = payload.model_dump() if hasattr(payload, "model_dump") else payload.dict()
    record["transport"] = transport
    record["alert"] = payload.water_level_cm >= 150.0
    record["received_at"] = datetime.now(timezone.utc).isoformat()
    telemetry_history.append(record)

    await broadcast_dashboards({"type": "TELEMETRY", "data": record})

    # Logika C6 (b): Auto-mitigasi banjir
    if payload.water_level_cm >= 150.0:
        await push_command_to_device(
            payload.node_id,
            "ON",
            source="AUTO_FLOOD_GUARD",
        )

    return record


@app.post("/api/v1/telemetry", status_code=201)
async def ingest_telemetry_http(payload: TelemetryPayload) -> dict[str, Any]:
    await process_telemetry_record(payload, transport="HTTP_POST")
    return {
        "status": "accepted",
        "desired_pump_state": device_state.get(payload.node_id, "OFF"),
    }


@app.get("/latest")
async def get_latest_telemetry() -> dict[str, Any]:
    if not telemetry_history:
        return {"count": 0, "latest": None}
    return {"count": len(telemetry_history), "latest": telemetry_history[-1]}


@app.get("/api/v1/stats")
async def get_water_level_stats() -> dict[str, Any]:
    """Endpoint C6 (a): statistik water_level_cm dari 50 rekaman terakhir."""
    recent = list(telemetry_history)[-50:]
    if not recent:
        return {
            "sample_size": 0,
            "avg_water_level_cm": None,
            "min_water_level_cm": None,
            "max_water_level_cm": None,
        }
    levels = [float(item["water_level_cm"]) for item in recent]
    return {
        "sample_size": len(levels),
        "avg_water_level_cm": round(sum(levels) / len(levels), 2),
        "min_water_level_cm": round(min(levels), 2),
        "max_water_level_cm": round(max(levels), 2),
    }


@app.websocket("/ws/device/{node_id}")
async def websocket_device(websocket: WebSocket, node_id: str) -> None:
    await websocket.accept()
    device_sockets[node_id] = websocket
    logger.info("[WS-DEVICE] Terhubung: %s", node_id)
    await broadcast_dashboards(
        {"type": "DEVICE_STATUS", "data": {"node_id": node_id, "online": True}}
    )
    try:
        while True:
            msg = await websocket.receive_json()
            msg_type = msg.get("type")

            if msg_type == "ACK":
                ack_node = msg.get("node_id", node_id)
                pump_state = msg.get("pump_state", device_state.get(ack_node, "OFF"))
                start_ts = pending_push_ts.pop(ack_node, None)
                latency_ms = (
                    round((time.perf_counter() - start_ts) * 1000.0, 2)
                    if start_ts is not None
                    else None
                )
                logger.info(
                    "[WS-ACK] node=%s pump_state=%s latency_ms=%s",
                    ack_node,
                    pump_state,
                    latency_ms,
                )
                await broadcast_dashboards(
                    {
                        "type": "ACK",
                        "data": {
                            "node_id": ack_node,
                            "pump_state": pump_state,
                            "latency_ms": latency_ms,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        },
                    }
                )
            else:
                # Paket telemetri via WebSocket
                msg.setdefault("node_id", node_id)
                payload = TelemetryPayload(**msg)
                await process_telemetry_record(payload, transport="WEBSOCKET")
    except WebSocketDisconnect:
        device_sockets.pop(node_id, None)
        logger.info("[WS-DEVICE] Terputus: %s", node_id)
        await broadcast_dashboards(
            {"type": "DEVICE_STATUS", "data": {"node_id": node_id, "online": False}}
        )


@app.websocket("/ws/dashboard")
async def websocket_dashboard(websocket: WebSocket) -> None:
    await websocket.accept()
    dashboard_sockets.add(websocket)
    await websocket.send_json(
        {
            "type": "INIT",
            "data": {
                "latest": telemetry_history[-1] if telemetry_history else None,
                "online_devices": list(device_sockets.keys()),
                "device_state": device_state,
            },
        }
    )
    try:
        while True:
            cmd = await websocket.receive_json()
            if cmd.get("type") == "PUMP_CMD":
                target_node = str(cmd.get("node_id", "esp32-bengkulu-01"))
                target_state = "ON" if cmd.get("pump_state") == "ON" else "OFF"
                await push_command_to_device(
                    target_node,
                    target_state,
                    source="DASHBOARD",
                )
    except WebSocketDisconnect:
        dashboard_sockets.discard(websocket)


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Dashboard IoT Lab-3 — HTTP/REST & WebSocket</title>
  <style>
    :root {
      --bg: #0f172a;
      --card: #1e293b;
      --border: #334155;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --ok: #22c55e;
      --warn: #ef4444;
    }
    * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
    body { margin: 0; padding: 24px; background: var(--bg); color: var(--text); }
    .wrap { max-width: 1080px; margin: 0 auto; }
    h1 { margin: 0 0 6px; font-size: 1.5rem; }
    .sub { color: var(--muted); margin-bottom: 20px; font-size: 0.92rem; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-bottom: 18px; }
    .card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
    .label { color: var(--muted); font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.04em; }
    .val { font-size: 1.7rem; font-weight: 700; margin-top: 6px; }
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 18px; }
    @media (max-width: 760px) { .row { grid-template-columns: 1fr; } }
    .controls { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-top: 10px; }
    input { background: #0f172a; color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; }
    button { border: 0; border-radius: 8px; padding: 10px 16px; font-weight: 600; cursor: pointer; }
    .btn-on { background: var(--ok); color: #052e16; }
    .btn-off { background: var(--warn); color: #fff; }
    .btn-refresh { background: var(--accent); color: #082f49; }
    .badge { display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 0.78rem; font-weight: 600; }
    .badge-ok { background: rgba(34,197,94,0.2); color: #4ade80; }
    .badge-warn { background: rgba(239,68,68,0.2); color: #f87171; }
    .badge-info { background: rgba(56,189,248,0.2); color: #7dd3fc; }
    pre { background: #020617; border: 1px solid var(--border); border-radius: 8px; padding: 12px; height: 220px; overflow-y: auto; font-size: 0.82rem; line-height: 1.45; margin: 10px 0 0; }
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Dashboard Monitoring &amp; Kendali Pompa (Lab-3 IoT)</h1>
    <div class="sub">
      Status WS Dashboard: <span id="wsStatus" class="badge badge-warn">Terputus</span>
      &nbsp;|&nbsp; <a href="/docs" style="color:#38bdf8">Swagger UI (/docs)</a>
      &nbsp;|&nbsp; <a href="/latest" style="color:#38bdf8">GET /latest</a>
      &nbsp;|&nbsp; <a href="/api/v1/stats" style="color:#38bdf8">GET /api/v1/stats</a>
    </div>

    <div class="grid">
      <div class="card"><div class="label">Suhu (temp_c)</div><div class="val" id="tempVal">-- °C</div></div>
      <div class="card"><div class="label">Kelembapan (hum_pct)</div><div class="val" id="humVal">-- %</div></div>
      <div class="card"><div class="label">Tinggi Air (water_level_cm)</div><div class="val" id="waterVal">-- cm</div></div>
      <div class="card"><div class="label">Status Pompa &amp; Transpor</div><div class="val" id="pumpVal">OFF</div><div id="transportBadge" style="margin-top:6px;"></div></div>
    </div>

    <div class="row">
      <div class="card">
        <div class="label">Kendali Aktuator Pompa (WS Push)</div>
        <div class="controls">
          <input id="nodeIdInput" value="esp32-bengkulu-01" aria-label="Node ID" />
          <button class="btn-on" onclick="sendPump('ON')">Nyalakan Pompa</button>
          <button class="btn-off" onclick="sendPump('OFF')">Matikan Pompa</button>
        </div>
        <div style="margin-top:12px; color:var(--muted); font-size:0.85rem;">
          Auto-Flood Guard aktif otomatis saat <code>water_level_cm &gt;= 150.0</code>.
        </div>
      </div>

      <div class="card">
        <div class="label">Statistik 50 Rekaman Terakhir (/api/v1/stats)</div>
        <div style="margin-top:10px; display:flex; justify-content:space-between; align-items:center;">
          <div id="statsText" style="font-size:0.95rem;">Belum ada data.</div>
          <button class="btn-refresh" onclick="loadStats()">Muat Ulang</button>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="label">Log Real-Time Telemetri, [WS-PUSH], &amp; ACK</div>
      <pre id="logBox"></pre>
    </div>
  </div>

  <script>
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${location.host}/ws/dashboard`);
    const logBox = document.getElementById("logBox");

    function appendLog(line) {
      const now = new Date().toLocaleTimeString();
      logBox.textContent = `[${now}] ${line}\n` + logBox.textContent;
    }

    function renderTelemetry(d) {
      if (!d) return;
      document.getElementById("tempVal").textContent = `${d.temp_c} °C`;
      document.getElementById("humVal").textContent = `${d.hum_pct} %`;
      document.getElementById("waterVal").textContent = `${d.water_level_cm} cm`;
      document.getElementById("pumpVal").textContent = d.pump_state || "OFF";
      const alertHtml = d.alert ? '<span class="badge badge-warn">BANJIR &ge;150cm</span> ' : '';
      document.getElementById("transportBadge").innerHTML =
        `${alertHtml}<span class="badge badge-info">${d.transport || "WS"} #${d.seq}</span>`;
    }

    ws.onopen = () => {
      const el = document.getElementById("wsStatus");
      el.textContent = "Terhubung";
      el.className = "badge badge-ok";
      appendLog("Terhubung ke /ws/dashboard");
      loadStats();
    };

    ws.onclose = () => {
      const el = document.getElementById("wsStatus");
      el.textContent = "Terputus";
      el.className = "badge badge-warn";
      appendLog("Koneksi /ws/dashboard terputus");
    };

    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.type === "INIT" && msg.data.latest) {
        renderTelemetry(msg.data.latest);
      } else if (msg.type === "TELEMETRY") {
        renderTelemetry(msg.data);
        appendLog(`TELEMETRY [${msg.data.transport}] seq=${msg.data.seq} air=${msg.data.water_level_cm}cm pompa=${msg.data.pump_state}`);
        loadStats();
      } else if (msg.type === "CMD_SENT") {
        appendLog(`[WS-PUSH] -> ${msg.data.node_id} pump=${msg.data.pump_state} source=${msg.data.source}`);
      } else if (msg.type === "ACK") {
        const lat = msg.data.latency_ms !== null ? `${msg.data.latency_ms} ms` : "-";
        appendLog(`[WS-ACK] <- ${msg.data.node_id} pump=${msg.data.pump_state} latensi=${lat}`);
        document.getElementById("pumpVal").textContent = msg.data.pump_state;
      }
    };

    function sendPump(state) {
      const nodeId = document.getElementById("nodeIdInput").value.trim() || "esp32-bengkulu-01";
      ws.send(JSON.stringify({ type: "PUMP_CMD", node_id: nodeId, pump_state: state }));
    }

    async function loadStats() {
      try {
        const res = await fetch("/api/v1/stats");
        const s = await res.json();
        if (!s.sample_size) {
          document.getElementById("statsText").textContent = "Belum ada rekaman telemetri.";
          return;
        }
        document.getElementById("statsText").textContent =
          `Sampel: ${s.sample_size} | Rata-rata: ${s.avg_water_level_cm} cm | Min: ${s.min_water_level_cm} cm | Maks: ${s.max_water_level_cm} cm`;
      } catch (e) {
        appendLog("Gagal memuat /api/v1/stats");
      }
    }
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def dashboard() -> str:
    return DASHBOARD_HTML
