import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from app.analytics_alerts import compute_analytics, evaluate_telemetry_alerts
from app.auth import (
    AdminDep,
    Esp32AuthDep,
    create_access_token,
    verify_admin_credentials,
)
from app.config import settings
from app.mqtt_service import mqtt_bridge
from app.schemas import (
    ActivityLog,
    ActivityPageResponse,
    AnalyticsSummary,
    AuthUser,
    AutomationSchedule,
    ControlCommandRequest,
    DeviceHealthChecks,
    DeviceInfo,
    Esp32ScheduleWindow,
    Esp32SyncRequest,
    Esp32SyncResponse,
    LatestSensorReading,
    LoginCredentials,
    LoginResponse,
    ModeCommandRequest,
    SchedulePayload,
    SensorHistoryPoint,
    SensorHistoryResponse,
    SensorRange,
    SystemAlert,
    SystemStatus,
)
from app.storage import parse_iso, storage, utc_now_iso


class WebSocketManager:
    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._connections.discard(ws)

    async def broadcast_json(self, payload: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.discard(ws)

    def broadcast_threadsafe(self, payload: dict[str, Any]) -> None:
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self.broadcast_json(payload), self._loop)


ws_manager = WebSocketManager()


def _evaluate_esp32_online(state: dict[str, Any]) -> bool:
    last_dt = parse_iso(state.get("last_data_received_at"))
    if last_dt is None:
        return False

    elapsed = (datetime.now(timezone.utc) - last_dt).total_seconds()
    is_online = elapsed <= settings.esp32_offline_timeout_sec

    if not is_online and state.get("was_online"):
        storage.update_device_state({"was_online": False})
        storage.insert_activity(
            activity="Device Disconnected",
            device_mode=state["operating_mode"],
            repellent_status=state["repellent_state"],
            pir_detected=bool(state["motion_detected"]),
            description=f"ESP32 heartbeat timed out after {int(elapsed)}s without telemetry.",
        )
        storage.upsert_alert(
            category="CONNECTIVITY",
            severity="critical",
            title="ESP32 Device Offline",
            message=f"{state['device_id']} stopped sending telemetry ({int(elapsed)}s ago).",
        )

    return is_online


def _build_system_status(state: dict[str, Any]) -> SystemStatus:
    esp_online = _evaluate_esp32_online(state)
    has_sensor = (
        state.get("temperature_c") is not None and state.get("humidity_percent") is not None
    )

    if not esp_online:
        health = "offline"
        err_msg = (
            "ESP32 has not reported telemetry yet."
            if state.get("last_data_received_at") is None
            else "ESP32 heartbeat timeout."
        )
    elif not has_sensor:
        health = "degraded"
        err_msg = "Waiting for valid DHT11 reading."
    else:
        health = "healthy"
        err_msg = None

    protocol_label = (
        "MQTT(mTLS)+WebSocket+REST" if mqtt_bridge.connected else "WebSocket+REST"
    )

    return SystemStatus(
        deviceId=state["device_id"],
        esp32Online=esp_online,
        backendConnected=True,
        operatingMode=state["operating_mode"],
        repellentState=state["repellent_state"],
        motionDetected=bool(state["motion_detected"]),
        temperatureC=state.get("temperature_c"),
        humidityPercent=state.get("humidity_percent"),
        lastDataReceivedAt=state.get("last_data_received_at") or utc_now_iso(),
        healthStatus=health,
        errorMessage=err_msg,
        protocolActive=protocol_label,
    )


def _format_alert(raw: dict[str, Any]) -> SystemAlert:
    return SystemAlert(
        id=raw["id"],
        severity=raw["severity"],
        category=raw["category"],
        title=raw["title"],
        message=raw["message"],
        triggeredAt=raw["triggered_at"],
        acknowledged=raw["acknowledged"],
        acknowledgedAt=raw.get("acknowledged_at"),
        acknowledgedBy=raw.get("acknowledged_by"),
    )


def _format_schedule(raw: dict[str, Any]) -> AutomationSchedule:
    return AutomationSchedule(
        id=raw["id"],
        label=raw["label"],
        startTime=raw["start_time"],
        endTime=raw["end_time"],
        enabled=raw["enabled"],
        syncedWithEsp32=raw["synced_with_esp32"],
        updatedAt=raw["updated_at"],
    )


def _snapshot_payload() -> dict[str, Any]:
    state = storage.get_device_state()
    status_obj = _build_system_status(state)
    alerts = [_format_alert(a).model_dump() for a in storage.list_alerts(limit=15)]
    return {
        "type": "snapshot",
        "status": status_obj.model_dump(),
        "alerts": alerts,
    }


def _hhmm_to_minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _process_esp32_telemetry(payload: Esp32SyncRequest) -> Esp32SyncResponse:
    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.isoformat()

    prev = storage.get_device_state()
    was_online = bool(prev.get("was_online"))
    prev_pir = bool(prev.get("motion_detected"))
    prev_repellent = prev.get("repellent_state", "OFF")

    effective_mode = prev["operating_mode"]
    command_seq = int(prev["command_seq"])
    if payload.buttonChanged:
        effective_mode = payload.localMode
        command_seq += 1
        storage.insert_activity(
            activity="Operating Mode Changed",
            device_mode=effective_mode,
            repellent_status=payload.repellentState,
            pir_detected=payload.pirMotion,
            description=f"Physical push-button pressed on ESP32: mode set to {effective_mode}.",
            timestamp=now_iso,
        )

    if not was_online:
        storage.insert_activity(
            activity="Device Connected",
            device_mode=effective_mode,
            repellent_status=payload.repellentState,
            pir_detected=payload.pirMotion,
            description=f"{payload.deviceId} connected via {payload.ipAddress} (RSSI {payload.wifiSignalRssi} dBm).",
            timestamp=now_iso,
        )

    if payload.pirMotion and not prev_pir:
        storage.insert_activity(
            activity="Motion Detected",
            device_mode=effective_mode,
            repellent_status=payload.repellentState,
            pir_detected=True,
            description="PIR sensor detected movement.",
            timestamp=now_iso,
        )

    if payload.repellentState != prev_repellent and was_online:
        if effective_mode == "AUTO" and payload.repellentState == "ON":
            storage.insert_activity(
                activity="Schedule Triggered",
                device_mode=effective_mode,
                repellent_status="ON",
                pir_detected=payload.pirMotion,
                description="ESP32 activated repellent according to active AUTO schedule.",
                timestamp=now_iso,
            )
        else:
            storage.insert_activity(
                activity=(
                    "Repellent Turned ON"
                    if payload.repellentState == "ON"
                    else "Repellent Turned OFF"
                ),
                device_mode=effective_mode,
                repellent_status=payload.repellentState,
                pir_detected=payload.pirMotion,
                description=f"ESP32 relay state changed to {payload.repellentState} ({effective_mode}).",
                timestamp=now_iso,
            )

    storage.update_device_state(
        {
            "device_id": payload.deviceId,
            "firmware_version": payload.firmwareVersion,
            "operating_mode": effective_mode,
            "repellent_state": payload.repellentState,
            "motion_detected": payload.pirMotion,
            "temperature_c": payload.temperatureC,
            "humidity_percent": payload.humidityPercent,
            "wifi_ssid": payload.wifiSsid,
            "wifi_signal_rssi": payload.wifiSignalRssi,
            "wifi_connected": True,
            "ip_address": payload.ipAddress,
            "mac_address": payload.macAddress,
            "uptime_seconds": payload.uptimeSeconds,
            "free_heap_bytes": payload.freeHeapBytes,
            "ntp_synced": payload.ntpSynced,
            "command_seq": command_seq,
            "was_online": True,
            "last_data_received_at": now_iso,
        }
    )

    if payload.temperatureC is not None and payload.humidityPercent is not None:
        last_sample = storage.get_last_sensor_timestamp()
        should_insert = (
            last_sample is None
            or (payload.pirMotion and not prev_pir)
            or (now_dt - last_sample).total_seconds() >= 10
        )
        if should_insert:
            storage.insert_sensor_reading(
                now_dt,
                payload.deviceId,
                payload.temperatureC,
                payload.humidityPercent,
                payload.pirMotion,
            )

    recent_motion = storage.count_motion_since(now_dt - timedelta(hours=1))
    evaluate_telemetry_alerts(
        storage,
        temperature_c=payload.temperatureC,
        humidity_percent=payload.humidityPercent,
        pir_motion=payload.pirMotion,
        recent_motion_count=recent_motion,
    )

    storage.mark_all_schedules_synced()
    enabled_scheds = storage.list_schedules(enabled_only=True)
    schedules = [
        Esp32ScheduleWindow(startTime=s["start_time"], endTime=s["end_time"])
        for s in enabled_scheds
    ]

    return Esp32SyncResponse(
        operatingMode=effective_mode,
        repellentState=payload.repellentState,
        commandSeq=command_seq,
        schedules=schedules,
        serverTimeIso=now_iso,
    )


def _handle_mqtt_telemetry(raw_dict: dict[str, Any]) -> None:
    try:
        req = Esp32SyncRequest.model_validate(raw_dict)
        sync_res = _process_esp32_telemetry(req)
        if req.buttonChanged:
            mqtt_bridge.publish_command(
                req.deviceId,
                operating_mode=sync_res.operatingMode,
                repellent_state=sync_res.repellentState,
                command_seq=sync_res.commandSeq,
            )
        ws_manager.broadcast_threadsafe(_snapshot_payload())
    except Exception:
        pass


def _handle_mqtt_lwt(device_id: str) -> None:
    state = storage.get_device_state()
    if state.get("was_online"):
        storage.update_device_state({"was_online": False, "wifi_connected": False})
        storage.insert_activity(
            activity="Device Disconnected",
            device_mode=state["operating_mode"],
            repellent_status=state["repellent_state"],
            pir_detected=bool(state["motion_detected"]),
            description=f"{device_id} disconnected unexpectedly (MQTT LWT OFFLINE).",
        )
        storage.upsert_alert(
            category="CONNECTIVITY",
            severity="critical",
            title="ESP32 MQTT LWT Offline",
            message=f"{device_id} lost connection to MQTT broker.",
        )
        ws_manager.broadcast_threadsafe(_snapshot_payload())


@asynccontextmanager
async def lifespan(_app: FastAPI):
    storage.init_db()
    ws_manager.set_loop(asyncio.get_running_loop())
    mqtt_bridge.start(on_telemetry=_handle_mqtt_telemetry, on_lwt=_handle_mqtt_lwt)
    yield
    mqtt_bridge.stop()


OPENAPI_TAGS = [
    {"name": "Auth", "description": "Admin authentication and bearer session endpoints."},
    {"name": "Telemetry", "description": "Real-time system status and DHT11/PIR time-series data."},
    {"name": "Device Control", "description": "ESP32 hardware diagnostics, mode switching, and relay control."},
    {"name": "Schedules", "description": "Automated repellent time windows synchronized to ESP32."},
    {"name": "Analytics & Alerts", "description": "Mosquito Risk Index analytics and real-time alerting."},
    {"name": "Activity", "description": "Auditable system and sensor event history."},
    {"name": "ESP32 Sync", "description": "HTTP fallback telemetry & command sync endpoint for ESP32."},
]

app = FastAPI(
    title="Smart Mosquito Repellent IoT API",
    summary="RESTful + WebSocket + MQTT(mTLS) IoT Control Plane for ESP32 Mosquito Repellent",
    description=(
        "Commercial IoT backend implementing OpenAPI 3.1.0, MongoDB Time-Series/NoSQL storage, "
        "MQTT over TLS/mTLS, WebSocket real-time updates, alerting engine, and environmental analytics."
    ),
    version="2.0.0",
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
)


def custom_openapi() -> dict[str, Any]:
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=app.title,
        version=app.version,
        openapi_version="3.1.0",
        summary=app.summary,
        description=app.description,
        routes=app.routes,
        tags=OPENAPI_TAGS,
    )
    schema.setdefault("components", {}).setdefault("securitySchemes", {})["BearerAuth"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "HMAC-Token",
    }
    app.openapi_schema = schema
    return app.openapi_schema


app.openapi = custom_openapi

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================================================
# WEBSOCKET REAL-TIME STREAM
# =========================================================
@app.websocket("/ws/status")
async def websocket_status_stream(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        await ws.send_json(_snapshot_payload())
        while True:
            # Keep connection alive and push periodic heartbeat every 3s
            try:
                await asyncio.wait_for(ws.receive_text(), timeout=3.0)
            except asyncio.TimeoutError:
                await ws.send_json(_snapshot_payload())
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
    except Exception:
        ws_manager.disconnect(ws)


# =========================================================
# AUTHENTICATION
# =========================================================
@app.post("/api/auth/login", response_model=LoginResponse, tags=["Auth"])
def login(credentials: LoginCredentials):
    if not verify_admin_credentials(credentials.username, credentials.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin username or password",
        )
    token = create_access_token(credentials.username.strip())
    return LoginResponse(
        accessToken=token,
        tokenType="bearer",
        user=AuthUser(username=credentials.username.strip(), role="admin"),
    )


@app.get("/api/auth/me", response_model=AuthUser, tags=["Auth"])
def get_current_user(user: AuthUser = AdminDep):
    return user


@app.post("/api/auth/logout", tags=["Auth"])
def logout():
    return {"ok": True}


# =========================================================
# STATUS & TELEMETRY
# =========================================================
@app.get("/api/status", response_model=SystemStatus, tags=["Telemetry"])
def get_status():
    state = storage.get_device_state()
    return _build_system_status(state)


@app.get("/api/sensors/latest", response_model=LatestSensorReading, tags=["Telemetry"])
def get_latest_sensors():
    state = storage.get_device_state()
    one_hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
    motion_count = storage.count_motion_since(one_hour_ago)
    return LatestSensorReading(
        temperatureC=state["temperature_c"] if state["temperature_c"] is not None else 0.0,
        humidityPercent=(
            state["humidity_percent"] if state["humidity_percent"] is not None else 0.0
        ),
        motionDetected=bool(state["motion_detected"]),
        motionEventsLastHour=motion_count,
        recordedAt=state.get("last_data_received_at") or utc_now_iso(),
    )


@app.get("/api/sensors/history", response_model=SensorHistoryResponse, tags=["Telemetry"])
def get_sensor_history(range: SensorRange = Query(default="day")):
    now = datetime.now(timezone.utc)
    if range == "day":
        since = now - timedelta(hours=24)
        bucket_seconds = 3600
    elif range == "week":
        since = now - timedelta(days=7)
        bucket_seconds = 6 * 3600
    else:
        since = now - timedelta(days=30)
        bucket_seconds = 24 * 3600

    rows = storage.query_sensor_readings(since)
    if not rows:
        return SensorHistoryResponse(
            range=range,
            points=[],
            latestTemperatureC=0.0,
            latestHumidityPercent=0.0,
            avgTemperatureC=0.0,
            avgHumidityPercent=0.0,
            totalMotionEvents=0,
            isDemo=False,
        )

    buckets: dict[int, dict[str, Any]] = {}
    for row in rows:
        dt = row["recorded_at"]
        bucket_key = int(dt.timestamp() // bucket_seconds) * bucket_seconds
        if bucket_key not in buckets:
            buckets[bucket_key] = {"temps": [], "hums": [], "motions": 0}
        buckets[bucket_key]["temps"].append(row["temperature_c"])
        buckets[bucket_key]["hums"].append(row["humidity_percent"])
        if row["pir_motion"]:
            buckets[bucket_key]["motions"] += 1

    points: list[SensorHistoryPoint] = []
    for bucket_ts in sorted(buckets.keys()):
        bucket_dt = datetime.fromtimestamp(bucket_ts, tz=timezone.utc).astimezone()
        temps = buckets[bucket_ts]["temps"]
        hums = buckets[bucket_ts]["hums"]
        motions = int(buckets[bucket_ts]["motions"])
        label = (
            bucket_dt.strftime("%H:%M") if range == "day" else bucket_dt.strftime("%d %b")
        )
        points.append(
            SensorHistoryPoint(
                timestamp=bucket_dt.isoformat(),
                label=label,
                temperatureC=round(sum(temps) / len(temps), 1),
                humidityPercent=round(sum(hums) / len(hums), 1),
                motionCount=motions,
            )
        )

    all_temps = [r["temperature_c"] for r in rows]
    all_hums = [r["humidity_percent"] for r in rows]
    total_motion = sum(1 for r in rows if r["pir_motion"])

    return SensorHistoryResponse(
        range=range,
        points=points,
        latestTemperatureC=round(all_temps[-1], 1),
        latestHumidityPercent=round(all_hums[-1], 1),
        avgTemperatureC=round(sum(all_temps) / len(all_temps), 1),
        avgHumidityPercent=round(sum(all_hums) / len(all_hums), 1),
        totalMotionEvents=total_motion,
        isDemo=False,
    )


# =========================================================
# ANALYTICS & ALERTING
# =========================================================
@app.get("/api/analytics", response_model=AnalyticsSummary, tags=["Analytics & Alerts"])
def get_analytics(range: SensorRange = Query(default="day")):
    return compute_analytics(storage, range)


@app.get("/api/alerts", response_model=list[SystemAlert], tags=["Analytics & Alerts"])
def list_alerts():
    return [_format_alert(a) for a in storage.list_alerts(limit=25)]


@app.post("/api/alerts/{alert_id}/ack", response_model=SystemAlert, tags=["Analytics & Alerts"])
async def acknowledge_alert(alert_id: str, user: AuthUser = AdminDep):
    updated = storage.ack_alert(alert_id, user.username)
    if not updated:
        raise HTTPException(status_code=404, detail="Alert not found")
    await ws_manager.broadcast_json(_snapshot_payload())
    return _format_alert(updated)


# =========================================================
# DEVICE MONITORING & CONTROL
# =========================================================
@app.get("/api/device", response_model=DeviceInfo, tags=["Device Control"])
def get_device_info():
    state = storage.get_device_state()
    esp_online = _evaluate_esp32_online(state)
    dht_ok = (
        "ok"
        if esp_online and state.get("temperature_c") is not None
        else ("warning" if esp_online else "error")
    )
    pir_ok = "ok" if esp_online else "error"
    relay_ok = "ok" if esp_online else "error"
    ntp_ok = (
        "ok"
        if (esp_online and state.get("ntp_synced"))
        else ("warning" if esp_online else "error")
    )

    last_dt = parse_iso(state.get("last_data_received_at"))
    latency_ms = (
        max(1, int((datetime.now(timezone.utc) - last_dt).total_seconds() * 1000))
        if (esp_online and last_dt)
        else 0
    )

    return DeviceInfo(
        deviceName=state["device_name"],
        deviceId=state["device_id"],
        board=state["board"],
        firmwareVersion=state["firmware_version"],
        wifiSsid=state["wifi_ssid"] or "Not Connected",
        wifiSignalRssi=int(state["wifi_signal_rssi"]),
        wifiConnected=bool(esp_online and state["wifi_connected"]),
        ipAddress=state["ip_address"],
        macAddress=state["mac_address"],
        uptimeSeconds=int(state["uptime_seconds"]),
        lastCommunicationAt=state.get("last_data_received_at") or utc_now_iso(),
        communicationLatencyMs=min(latency_ms, 9999),
        freeHeapBytes=int(state["free_heap_bytes"]),
        healthChecks=DeviceHealthChecks(
            dht11Sensor=dht_ok,
            pirSensor=pir_ok,
            relayModule=relay_ok,
            ntpSync=ntp_ok,
        ),
    )


@app.post("/api/device/mode", response_model=SystemStatus, tags=["Device Control"])
async def set_operating_mode(payload: ModeCommandRequest, user: AuthUser = AdminDep):
    prev = storage.get_device_state()
    prev_mode = prev["operating_mode"]
    next_repellent = prev["repellent_state"]
    if payload.mode == "MANUAL_ON":
        next_repellent = "ON"
    elif payload.mode == "MANUAL_OFF":
        next_repellent = "OFF"

    updated = storage.increment_command_seq(
        {"operating_mode": payload.mode, "repellent_state": next_repellent}
    )
    storage.insert_activity(
        activity="Operating Mode Changed",
        device_mode=payload.mode,
        repellent_status=next_repellent,
        pir_detected=bool(prev["motion_detected"]),
        description=f"Mode changed from {prev_mode} to {payload.mode} by {user.username}.",
    )
    mqtt_bridge.publish_command(
        updated["device_id"],
        operating_mode=updated["operating_mode"],
        repellent_state=updated["repellent_state"],
        command_seq=int(updated["command_seq"]),
    )
    await ws_manager.broadcast_json(_snapshot_payload())
    return _build_system_status(updated)


@app.post("/api/device/control", response_model=SystemStatus, tags=["Device Control"])
async def control_repellent(payload: ControlCommandRequest, user: AuthUser = AdminDep):
    prev = storage.get_device_state()
    next_mode = "MANUAL_ON" if payload.state == "ON" else "MANUAL_OFF"
    updated = storage.increment_command_seq(
        {"operating_mode": next_mode, "repellent_state": payload.state}
    )
    storage.insert_activity(
        activity="Repellent Turned ON" if payload.state == "ON" else "Repellent Turned OFF",
        device_mode=next_mode,
        repellent_status=payload.state,
        pir_detected=bool(prev["motion_detected"]),
        description=f"Repellent relay manually switched {payload.state} by {user.username}.",
    )
    mqtt_bridge.publish_command(
        updated["device_id"],
        operating_mode=updated["operating_mode"],
        repellent_state=updated["repellent_state"],
        command_seq=int(updated["command_seq"]),
    )
    await ws_manager.broadcast_json(_snapshot_payload())
    return _build_system_status(updated)


# =========================================================
# AUTOMATION SCHEDULES
# =========================================================
def _push_schedules_mqtt() -> None:
    state = storage.get_device_state()
    enabled = storage.list_schedules(enabled_only=True)
    mqtt_bridge.publish_schedules(
        state["device_id"],
        [{"startTime": s["start_time"], "endTime": s["end_time"]} for s in enabled],
    )


@app.get("/api/schedules", response_model=list[AutomationSchedule], tags=["Schedules"])
def list_schedules():
    return [_format_schedule(s) for s in storage.list_schedules()]


@app.post(
    "/api/schedules",
    response_model=AutomationSchedule,
    status_code=status.HTTP_201_CREATED,
    tags=["Schedules"],
)
def create_schedule(payload: SchedulePayload, user: AuthUser = AdminDep):
    if _hhmm_to_minutes(payload.endTime) <= _hhmm_to_minutes(payload.startTime):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End time must be later than start time",
        )
    created = storage.create_schedule(
        payload.label.strip(), payload.startTime, payload.endTime, payload.enabled
    )
    state = storage.get_device_state()
    storage.insert_activity(
        activity="Schedule Updated",
        device_mode=state["operating_mode"],
        repellent_status=state["repellent_state"],
        pir_detected=bool(state["motion_detected"]),
        description=f"Created schedule '{created['label']}' ({created['start_time']}-{created['end_time']}) by {user.username}.",
    )
    _push_schedules_mqtt()
    return _format_schedule(created)


@app.put("/api/schedules/{schedule_id}", response_model=AutomationSchedule, tags=["Schedules"])
def update_schedule(schedule_id: str, payload: SchedulePayload, user: AuthUser = AdminDep):
    if _hhmm_to_minutes(payload.endTime) <= _hhmm_to_minutes(payload.startTime):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End time must be later than start time",
        )
    updated = storage.update_schedule(
        schedule_id, payload.label.strip(), payload.startTime, payload.endTime, payload.enabled
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Schedule not found")

    state = storage.get_device_state()
    storage.insert_activity(
        activity="Schedule Updated",
        device_mode=state["operating_mode"],
        repellent_status=state["repellent_state"],
        pir_detected=bool(state["motion_detected"]),
        description=f"Updated schedule '{updated['label']}' ({updated['start_time']}-{updated['end_time']}) by {user.username}.",
    )
    _push_schedules_mqtt()
    return _format_schedule(updated)


@app.delete("/api/schedules/{schedule_id}", tags=["Schedules"])
def delete_schedule(schedule_id: str, user: AuthUser = AdminDep):
    deleted = storage.delete_schedule(schedule_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Schedule not found")
    state = storage.get_device_state()
    storage.insert_activity(
        activity="Schedule Updated",
        device_mode=state["operating_mode"],
        repellent_status=state["repellent_state"],
        pir_detected=bool(state["motion_detected"]),
        description=f"Deleted schedule '{deleted['label']}' by {user.username}.",
    )
    _push_schedules_mqtt()
    return {"ok": True}


# =========================================================
# ACTIVITY HISTORY
# =========================================================
@app.get("/api/activity", response_model=ActivityPageResponse, tags=["Activity"])
def list_activity(
    search: str | None = None,
    type: str | None = None,
    startDate: str | None = None,
    endDate: str | None = None,
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=10, ge=1, le=100),
):
    rows, total, safe_page, total_pages = storage.query_activities(
        search=search,
        activity_type=type,
        start_date=startDate,
        end_date=endDate,
        page=page,
        page_size=pageSize,
    )
    items = [
        ActivityLog(
            id=r["id"],
            timestamp=r["timestamp"],
            activity=r["activity"],
            deviceMode=r["device_mode"],
            repellentStatus=r["repellent_status"],
            pirDetected=r["pir_detected"],
            description=r["description"],
        )
        for r in rows
    ]
    return ActivityPageResponse(
        items=items,
        total=total,
        page=safe_page,
        pageSize=pageSize,
        totalPages=total_pages,
    )


# =========================================================
# ESP32 HTTP FALLBACK TELEMETRY & SYNC
# =========================================================
@app.post("/api/esp32/sync", response_model=Esp32SyncResponse, tags=["ESP32 Sync"])
async def sync_esp32(payload: Esp32SyncRequest, _auth: None = Esp32AuthDep):
    res = _process_esp32_telemetry(payload)
    await ws_manager.broadcast_json(_snapshot_payload())
    return res
