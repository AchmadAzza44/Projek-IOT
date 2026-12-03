import math
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator
from app.config import settings


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


DEFAULT_DEVICE_STATE: dict[str, Any] = {
    "device_id": "ESP32-SMR-001",
    "device_name": "Smart Mosquito Repellent",
    "board": "ESP32 DevKit V1",
    "firmware_version": "v2.5.0-esp32-mqtt-tls",
    "operating_mode": "AUTO",
    "repellent_state": "OFF",
    "motion_detected": False,
    "temperature_c": None,
    "humidity_percent": None,
    "wifi_ssid": "Not Connected",
    "wifi_signal_rssi": -100,
    "wifi_connected": False,
    "ip_address": "0.0.0.0",
    "mac_address": "00:00:00:00:00:00",
    "uptime_seconds": 0,
    "free_heap_bytes": 0,
    "ntp_synced": False,
    "command_seq": 1,
    "was_online": False,
    "last_data_received_at": None,
}


class StorageBackend:
    def init_db(self) -> None: ...
    def get_device_state(self) -> dict[str, Any]: ...
    def update_device_state(self, fields: dict[str, Any]) -> dict[str, Any]: ...
    def increment_command_seq(self, fields: dict[str, Any]) -> dict[str, Any]: ...
    def get_last_sensor_timestamp(self) -> datetime | None: ...
    def insert_sensor_reading(
        self, recorded_at: datetime, device_id: str, temp_c: float, hum_pct: float, pir: bool
    ) -> None: ...
    def query_sensor_readings(self, since: datetime) -> list[dict[str, Any]]: ...
    def count_motion_since(self, since: datetime) -> int: ...
    def list_schedules(self, enabled_only: bool = False) -> list[dict[str, Any]]: ...
    def get_schedule(self, schedule_id: str) -> dict[str, Any] | None: ...
    def create_schedule(self, label: str, start: str, end: str, enabled: bool) -> dict[str, Any]: ...
    def update_schedule(
        self, schedule_id: str, label: str, start: str, end: str, enabled: bool
    ) -> dict[str, Any] | None: ...
    def delete_schedule(self, schedule_id: str) -> dict[str, Any] | None: ...
    def mark_all_schedules_synced(self) -> None: ...
    def insert_activity(
        self,
        *,
        activity: str,
        device_mode: str,
        repellent_status: str,
        pir_detected: bool,
        description: str,
        timestamp: str | None = None,
    ) -> None: ...
    def query_activities(
        self,
        *,
        search: str | None,
        activity_type: str | None,
        start_date: str | None,
        end_date: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[dict[str, Any]], int, int, int]: ...
    def upsert_alert(
        self, *, category: str, severity: str, title: str, message: str
    ) -> dict[str, Any]: ...
    def list_alerts(self, limit: int = 25) -> list[dict[str, Any]]: ...
    def ack_alert(self, alert_id: str, username: str) -> dict[str, Any] | None: ...


class SqliteStorage(StorageBackend):
    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(settings.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_db(self) -> None:
        now = utc_now_iso()
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS device_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    device_id TEXT NOT NULL,
                    device_name TEXT NOT NULL,
                    board TEXT NOT NULL,
                    firmware_version TEXT NOT NULL,
                    operating_mode TEXT NOT NULL,
                    repellent_state TEXT NOT NULL,
                    motion_detected INTEGER NOT NULL DEFAULT 0,
                    temperature_c REAL,
                    humidity_percent REAL,
                    wifi_ssid TEXT NOT NULL DEFAULT '',
                    wifi_signal_rssi INTEGER NOT NULL DEFAULT -100,
                    wifi_connected INTEGER NOT NULL DEFAULT 0,
                    ip_address TEXT NOT NULL DEFAULT '0.0.0.0',
                    mac_address TEXT NOT NULL DEFAULT '00:00:00:00:00:00',
                    uptime_seconds INTEGER NOT NULL DEFAULT 0,
                    free_heap_bytes INTEGER NOT NULL DEFAULT 0,
                    ntp_synced INTEGER NOT NULL DEFAULT 0,
                    command_seq INTEGER NOT NULL DEFAULT 1,
                    was_online INTEGER NOT NULL DEFAULT 0,
                    last_data_received_at TEXT
                );

                CREATE TABLE IF NOT EXISTS sensor_readings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_at TEXT NOT NULL,
                    device_id TEXT NOT NULL DEFAULT 'ESP32-SMR-001',
                    temperature_c REAL NOT NULL,
                    humidity_percent REAL NOT NULL,
                    pir_motion INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_sensor_readings_recorded_at
                    ON sensor_readings(recorded_at);

                CREATE TABLE IF NOT EXISTS schedules (
                    id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    synced_with_esp32 INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS activity_logs (
                    id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    activity TEXT NOT NULL,
                    device_mode TEXT NOT NULL,
                    repellent_status TEXT NOT NULL,
                    pir_detected INTEGER NOT NULL,
                    description TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_activity_logs_timestamp
                    ON activity_logs(timestamp DESC);

                CREATE TABLE IF NOT EXISTS alerts (
                    id TEXT PRIMARY KEY,
                    severity TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    triggered_at TEXT NOT NULL,
                    acknowledged INTEGER NOT NULL DEFAULT 0,
                    acknowledged_at TEXT,
                    acknowledged_by TEXT
                );
                """
            )
            if not conn.execute("SELECT id FROM device_state WHERE id = 1").fetchone():
                d = DEFAULT_DEVICE_STATE
                conn.execute(
                    """
                    INSERT INTO device_state (
                        id, device_id, device_name, board, firmware_version,
                        operating_mode, repellent_state, motion_detected,
                        temperature_c, humidity_percent, wifi_ssid, wifi_signal_rssi,
                        wifi_connected, ip_address, mac_address, uptime_seconds,
                        free_heap_bytes, ntp_synced, command_seq, was_online,
                        last_data_received_at
                    ) VALUES (1, ?, ?, ?, ?, ?, ?, 0, NULL, NULL, ?, ?, 0, ?, ?, 0, 0, 0, 1, 0, NULL)
                    """,
                    (
                        d["device_id"],
                        d["device_name"],
                        d["board"],
                        d["firmware_version"],
                        d["operating_mode"],
                        d["repellent_state"],
                        d["wifi_ssid"],
                        d["wifi_signal_rssi"],
                        d["ip_address"],
                        d["mac_address"],
                    ),
                )
            if conn.execute("SELECT COUNT(*) FROM schedules").fetchone()[0] == 0:
                conn.executemany(
                    """
                    INSERT INTO schedules (
                        id, label, start_time, end_time, enabled, synced_with_esp32, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        ("sched-evening-1", "Evening Dusk Cycle", "18:00", "18:30", 1, 0, now),
                        ("sched-evening-2", "Night Protection Cycle", "20:00", "20:30", 1, 0, now),
                    ],
                )

    @staticmethod
    def _state_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "device_id": row["device_id"],
            "device_name": row["device_name"],
            "board": row["board"],
            "firmware_version": row["firmware_version"],
            "operating_mode": row["operating_mode"],
            "repellent_state": row["repellent_state"],
            "motion_detected": bool(row["motion_detected"]),
            "temperature_c": row["temperature_c"],
            "humidity_percent": row["humidity_percent"],
            "wifi_ssid": row["wifi_ssid"],
            "wifi_signal_rssi": int(row["wifi_signal_rssi"]),
            "wifi_connected": bool(row["wifi_connected"]),
            "ip_address": row["ip_address"],
            "mac_address": row["mac_address"],
            "uptime_seconds": int(row["uptime_seconds"]),
            "free_heap_bytes": int(row["free_heap_bytes"]),
            "ntp_synced": bool(row["ntp_synced"]),
            "command_seq": int(row["command_seq"]),
            "was_online": bool(row["was_online"]),
            "last_data_received_at": row["last_data_received_at"],
        }

    def get_device_state(self) -> dict[str, Any]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM device_state WHERE id = 1").fetchone()
            return self._state_dict(row)

    def update_device_state(self, fields: dict[str, Any]) -> dict[str, Any]:
        if not fields:
            return self.get_device_state()
        cols = []
        vals = []
        for k, v in fields.items():
            cols.append(f"{k} = ?")
            vals.append(1 if isinstance(v, bool) and v else (0 if isinstance(v, bool) else v))
        with self._conn() as conn:
            conn.execute(f"UPDATE device_state SET {', '.join(cols)} WHERE id = 1", vals)
            row = conn.execute("SELECT * FROM device_state WHERE id = 1").fetchone()
            return self._state_dict(row)

    def increment_command_seq(self, fields: dict[str, Any]) -> dict[str, Any]:
        cols = ["command_seq = command_seq + 1"]
        vals = []
        for k, v in fields.items():
            cols.append(f"{k} = ?")
            vals.append(1 if isinstance(v, bool) and v else (0 if isinstance(v, bool) else v))
        with self._conn() as conn:
            conn.execute(f"UPDATE device_state SET {', '.join(cols)} WHERE id = 1", vals)
            row = conn.execute("SELECT * FROM device_state WHERE id = 1").fetchone()
            return self._state_dict(row)

    def get_last_sensor_timestamp(self) -> datetime | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT recorded_at FROM sensor_readings ORDER BY id DESC LIMIT 1"
            ).fetchone()
            return parse_iso(row["recorded_at"]) if row else None

    def insert_sensor_reading(
        self, recorded_at: datetime, device_id: str, temp_c: float, hum_pct: float, pir: bool
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO sensor_readings (recorded_at, device_id, temperature_c, humidity_percent, pir_motion)
                VALUES (?, ?, ?, ?, ?)
                """,
                (recorded_at.isoformat(), device_id, temp_c, hum_pct, 1 if pir else 0),
            )

    def query_sensor_readings(self, since: datetime) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT recorded_at, temperature_c, humidity_percent, pir_motion
                FROM sensor_readings WHERE recorded_at >= ? ORDER BY recorded_at ASC
                """,
                (since.isoformat(),),
            ).fetchall()
            return [
                {
                    "recorded_at": parse_iso(r["recorded_at"]) or since,
                    "temperature_c": float(r["temperature_c"]),
                    "humidity_percent": float(r["humidity_percent"]),
                    "pir_motion": bool(r["pir_motion"]),
                }
                for r in rows
            ]

    def count_motion_since(self, since: datetime) -> int:
        with self._conn() as conn:
            return int(
                conn.execute(
                    "SELECT COUNT(*) FROM sensor_readings WHERE recorded_at >= ? AND pir_motion = 1",
                    (since.isoformat(),),
                ).fetchone()[0]
            )

    @staticmethod
    def _sched_dict(r: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": r["id"],
            "label": r["label"],
            "start_time": r["start_time"],
            "end_time": r["end_time"],
            "enabled": bool(r["enabled"]),
            "synced_with_esp32": bool(r["synced_with_esp32"]),
            "updated_at": r["updated_at"],
        }

    def list_schedules(self, enabled_only: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM schedules"
        if enabled_only:
            sql += " WHERE enabled = 1"
        sql += " ORDER BY start_time ASC"
        with self._conn() as conn:
            return [self._sched_dict(r) for r in conn.execute(sql).fetchall()]

    def get_schedule(self, schedule_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM schedules WHERE id = ?", (schedule_id,)).fetchone()
            return self._sched_dict(row) if row else None

    def create_schedule(self, label: str, start: str, end: str, enabled: bool) -> dict[str, Any]:
        sid = f"sched-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO schedules (id, label, start_time, end_time, enabled, synced_with_esp32, updated_at)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (sid, label, start, end, 1 if enabled else 0, now),
            )
            row = conn.execute("SELECT * FROM schedules WHERE id = ?", (sid,)).fetchone()
            return self._sched_dict(row)

    def update_schedule(
        self, schedule_id: str, label: str, start: str, end: str, enabled: bool
    ) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._conn() as conn:
            if not conn.execute("SELECT id FROM schedules WHERE id = ?", (schedule_id,)).fetchone():
                return None
            conn.execute(
                """
                UPDATE schedules
                SET label = ?, start_time = ?, end_time = ?, enabled = ?, synced_with_esp32 = 0, updated_at = ?
                WHERE id = ?
                """,
                (label, start, end, 1 if enabled else 0, now, schedule_id),
            )
            row = conn.execute("SELECT * FROM schedules WHERE id = ?", (schedule_id,)).fetchone()
            return self._sched_dict(row)

    def delete_schedule(self, schedule_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM schedules WHERE id = ?", (schedule_id,)).fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM schedules WHERE id = ?", (schedule_id,))
            return self._sched_dict(row)

    def mark_all_schedules_synced(self) -> None:
        with self._conn() as conn:
            conn.execute("UPDATE schedules SET synced_with_esp32 = 1")

    def insert_activity(
        self,
        *,
        activity: str,
        device_mode: str,
        repellent_status: str,
        pir_detected: bool,
        description: str,
        timestamp: str | None = None,
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO activity_logs (
                    id, timestamp, activity, device_mode, repellent_status, pir_detected, description
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"act-{uuid.uuid4().hex[:12]}",
                    timestamp or utc_now_iso(),
                    activity,
                    device_mode,
                    repellent_status,
                    1 if pir_detected else 0,
                    description,
                ),
            )

    def query_activities(
        self,
        *,
        search: str | None,
        activity_type: str | None,
        start_date: str | None,
        end_date: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[dict[str, Any]], int, int, int]:
        clauses: list[str] = []
        params: list[str | int] = []
        if activity_type and activity_type != "ALL":
            clauses.append("activity = ?")
            params.append(activity_type)
        if search and search.strip():
            like = f"%{search.strip()}%"
            clauses.append("(activity LIKE ? OR description LIKE ? OR device_mode LIKE ?)")
            params.extend([like, like, like])
        if start_date:
            clauses.append("timestamp >= ?")
            params.append(f"{start_date}T00:00:00")
        if end_date:
            clauses.append("timestamp <= ?")
            params.append(f"{end_date}T23:59:59.999999+00:00")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._conn() as conn:
            total = int(
                conn.execute(f"SELECT COUNT(*) FROM activity_logs {where_sql}", params).fetchone()[0]
            )
            total_pages = max(1, math.ceil(total / page_size))
            safe_page = min(page, total_pages)
            offset = (safe_page - 1) * page_size
            rows = conn.execute(
                f"SELECT * FROM activity_logs {where_sql} ORDER BY timestamp DESC LIMIT ? OFFSET ?",
                [*params, page_size, offset],
            ).fetchall()
            items = [
                {
                    "id": r["id"],
                    "timestamp": r["timestamp"],
                    "activity": r["activity"],
                    "device_mode": r["device_mode"],
                    "repellent_status": r["repellent_status"],
                    "pir_detected": bool(r["pir_detected"]),
                    "description": r["description"],
                }
                for r in rows
            ]
            return items, total, safe_page, total_pages

    @staticmethod
    def _alert_dict(r: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": r["id"],
            "severity": r["severity"],
            "category": r["category"],
            "title": r["title"],
            "message": r["message"],
            "triggered_at": r["triggered_at"],
            "acknowledged": bool(r["acknowledged"]),
            "acknowledged_at": r["acknowledged_at"],
            "acknowledged_by": r["acknowledged_by"],
        }

    def upsert_alert(
        self, *, category: str, severity: str, title: str, message: str
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self._conn() as conn:
            existing = conn.execute(
                "SELECT * FROM alerts WHERE category = ? AND acknowledged = 0 LIMIT 1",
                (category,),
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE alerts SET severity = ?, title = ?, message = ?, triggered_at = ? WHERE id = ?",
                    (severity, title, message, now, existing["id"]),
                )
                row = conn.execute("SELECT * FROM alerts WHERE id = ?", (existing["id"],)).fetchone()
                return self._alert_dict(row)
            aid = f"alt-{uuid.uuid4().hex[:10]}"
            conn.execute(
                """
                INSERT INTO alerts (id, severity, category, title, message, triggered_at, acknowledged)
                VALUES (?, ?, ?, ?, ?, ?, 0)
                """,
                (aid, severity, category, title, message, now),
            )
            row = conn.execute("SELECT * FROM alerts WHERE id = ?", (aid,)).fetchone()
            return self._alert_dict(row)

    def list_alerts(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM alerts ORDER BY acknowledged ASC, triggered_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [self._alert_dict(r) for r in rows]

    def ack_alert(self, alert_id: str, username: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._conn() as conn:
            if not conn.execute("SELECT id FROM alerts WHERE id = ?", (alert_id,)).fetchone():
                return None
            conn.execute(
                "UPDATE alerts SET acknowledged = 1, acknowledged_at = ?, acknowledged_by = ? WHERE id = ?",
                (now, username, alert_id),
            )
            row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
            return self._alert_dict(row)


class MongoStorage(StorageBackend):
    def __init__(self) -> None:
        from pymongo import MongoClient

        self.client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=5000)
        self.db = self.client[settings.mongo_db]

    def init_db(self) -> None:
        existing_cols = self.db.list_collection_names()
        if "sensor_readings" not in existing_cols:
            # Native MongoDB Time-Series Collection
            self.db.create_collection(
                "sensor_readings",
                timeseries={
                    "timeField": "recorded_at",
                    "metaField": "device_id",
                    "granularity": "seconds",
                },
            )
        self.db.activity_logs.create_index([("timestamp", -1)])
        self.db.schedules.create_index([("start_time", 1)])
        self.db.alerts.create_index([("acknowledged", 1), ("triggered_at", -1)])

        if self.db.device_state.find_one({"_id": "singleton"}) is None:
            self.db.device_state.insert_one({"_id": "singleton", **DEFAULT_DEVICE_STATE})

        if self.db.schedules.count_documents({}) == 0:
            now = utc_now_iso()
            self.db.schedules.insert_many(
                [
                    {
                        "_id": "sched-evening-1",
                        "label": "Evening Dusk Cycle",
                        "start_time": "18:00",
                        "end_time": "18:30",
                        "enabled": True,
                        "synced_with_esp32": False,
                        "updated_at": now,
                    },
                    {
                        "_id": "sched-evening-2",
                        "label": "Night Protection Cycle",
                        "start_time": "20:00",
                        "end_time": "20:30",
                        "enabled": True,
                        "synced_with_esp32": False,
                        "updated_at": now,
                    },
                ]
            )

    @staticmethod
    def _clean_state(doc: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in doc.items() if k != "_id"}

    def get_device_state(self) -> dict[str, Any]:
        doc = self.db.device_state.find_one({"_id": "singleton"})
        return self._clean_state(doc) if doc else dict(DEFAULT_DEVICE_STATE)

    def update_device_state(self, fields: dict[str, Any]) -> dict[str, Any]:
        if fields:
            self.db.device_state.update_one({"_id": "singleton"}, {"$set": fields})
        return self.get_device_state()

    def increment_command_seq(self, fields: dict[str, Any]) -> dict[str, Any]:
        update_doc: dict[str, Any] = {"$inc": {"command_seq": 1}}
        if fields:
            update_doc["$set"] = fields
        self.db.device_state.update_one({"_id": "singleton"}, update_doc)
        return self.get_device_state()

    def get_last_sensor_timestamp(self) -> datetime | None:
        doc = self.db.sensor_readings.find_one(sort=[("recorded_at", -1)])
        if not doc:
            return None
        ts = doc.get("recorded_at")
        if isinstance(ts, datetime):
            return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
        return None

    def insert_sensor_reading(
        self, recorded_at: datetime, device_id: str, temp_c: float, hum_pct: float, pir: bool
    ) -> None:
        self.db.sensor_readings.insert_one(
            {
                "recorded_at": recorded_at,
                "device_id": device_id,
                "temperature_c": float(temp_c),
                "humidity_percent": float(hum_pct),
                "pir_motion": bool(pir),
            }
        )

    def query_sensor_readings(self, since: datetime) -> list[dict[str, Any]]:
        cursor = self.db.sensor_readings.find({"recorded_at": {"$gte": since}}).sort(
            "recorded_at", 1
        )
        out = []
        for doc in cursor:
            ts = doc["recorded_at"]
            if isinstance(ts, datetime) and ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            out.append(
                {
                    "recorded_at": ts,
                    "temperature_c": float(doc["temperature_c"]),
                    "humidity_percent": float(doc["humidity_percent"]),
                    "pir_motion": bool(doc["pir_motion"]),
                }
            )
        return out

    def count_motion_since(self, since: datetime) -> int:
        return int(
            self.db.sensor_readings.count_documents(
                {"recorded_at": {"$gte": since}, "pir_motion": True}
            )
        )

    @staticmethod
    def _clean_sched(doc: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(doc["_id"]),
            "label": doc["label"],
            "start_time": doc["start_time"],
            "end_time": doc["end_time"],
            "enabled": bool(doc["enabled"]),
            "synced_with_esp32": bool(doc["synced_with_esp32"]),
            "updated_at": doc["updated_at"],
        }

    def list_schedules(self, enabled_only: bool = False) -> list[dict[str, Any]]:
        query = {"enabled": True} if enabled_only else {}
        return [
            self._clean_sched(d)
            for d in self.db.schedules.find(query).sort("start_time", 1)
        ]

    def get_schedule(self, schedule_id: str) -> dict[str, Any] | None:
        doc = self.db.schedules.find_one({"_id": schedule_id})
        return self._clean_sched(doc) if doc else None

    def create_schedule(self, label: str, start: str, end: str, enabled: bool) -> dict[str, Any]:
        sid = f"sched-{uuid.uuid4().hex[:10]}"
        doc = {
            "_id": sid,
            "label": label,
            "start_time": start,
            "end_time": end,
            "enabled": enabled,
            "synced_with_esp32": False,
            "updated_at": utc_now_iso(),
        }
        self.db.schedules.insert_one(doc)
        return self._clean_sched(doc)

    def update_schedule(
        self, schedule_id: str, label: str, start: str, end: str, enabled: bool
    ) -> dict[str, Any] | None:
        res = self.db.schedules.find_one_and_update(
            {"_id": schedule_id},
            {
                "$set": {
                    "label": label,
                    "start_time": start,
                    "end_time": end,
                    "enabled": enabled,
                    "synced_with_esp32": False,
                    "updated_at": utc_now_iso(),
                }
            },
            return_document=True,
        )
        return self._clean_sched(res) if res else None

    def delete_schedule(self, schedule_id: str) -> dict[str, Any] | None:
        res = self.db.schedules.find_one_and_delete({"_id": schedule_id})
        return self._clean_sched(res) if res else None

    def mark_all_schedules_synced(self) -> None:
        self.db.schedules.update_many({}, {"$set": {"synced_with_esp32": True}})

    def insert_activity(
        self,
        *,
        activity: str,
        device_mode: str,
        repellent_status: str,
        pir_detected: bool,
        description: str,
        timestamp: str | None = None,
    ) -> None:
        self.db.activity_logs.insert_one(
            {
                "_id": f"act-{uuid.uuid4().hex[:12]}",
                "timestamp": timestamp or utc_now_iso(),
                "activity": activity,
                "device_mode": device_mode,
                "repellent_status": repellent_status,
                "pir_detected": bool(pir_detected),
                "description": description,
            }
        )

    def query_activities(
        self,
        *,
        search: str | None,
        activity_type: str | None,
        start_date: str | None,
        end_date: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[dict[str, Any]], int, int, int]:
        query: dict[str, Any] = {}
        if activity_type and activity_type != "ALL":
            query["activity"] = activity_type
        if search and search.strip():
            regex = {"$regex": search.strip(), "$options": "i"}
            query["$or"] = [
                {"activity": regex},
                {"description": regex},
                {"device_mode": regex},
            ]
        if start_date or end_date:
            ts_filter: dict[str, str] = {}
            if start_date:
                ts_filter["$gte"] = f"{start_date}T00:00:00"
            if end_date:
                ts_filter["$lte"] = f"{end_date}T23:59:59.999999+00:00"
            query["timestamp"] = ts_filter

        total = int(self.db.activity_logs.count_documents(query))
        total_pages = max(1, math.ceil(total / page_size))
        safe_page = min(page, total_pages)
        skip = (safe_page - 1) * page_size
        cursor = (
            self.db.activity_logs.find(query)
            .sort("timestamp", -1)
            .skip(skip)
            .limit(page_size)
        )
        items = [
            {
                "id": str(d["_id"]),
                "timestamp": d["timestamp"],
                "activity": d["activity"],
                "device_mode": d["device_mode"],
                "repellent_status": d["repellent_status"],
                "pir_detected": bool(d["pir_detected"]),
                "description": d["description"],
            }
            for d in cursor
        ]
        return items, total, safe_page, total_pages

    @staticmethod
    def _clean_alert(doc: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(doc["_id"]),
            "severity": doc["severity"],
            "category": doc["category"],
            "title": doc["title"],
            "message": doc["message"],
            "triggered_at": doc["triggered_at"],
            "acknowledged": bool(doc["acknowledged"]),
            "acknowledged_at": doc.get("acknowledged_at"),
            "acknowledged_by": doc.get("acknowledged_by"),
        }

    def upsert_alert(
        self, *, category: str, severity: str, title: str, message: str
    ) -> dict[str, Any]:
        now = utc_now_iso()
        existing = self.db.alerts.find_one({"category": category, "acknowledged": False})
        if existing:
            updated = self.db.alerts.find_one_and_update(
                {"_id": existing["_id"]},
                {
                    "$set": {
                        "severity": severity,
                        "title": title,
                        "message": message,
                        "triggered_at": now,
                    }
                },
                return_document=True,
            )
            return self._clean_alert(updated)
        doc = {
            "_id": f"alt-{uuid.uuid4().hex[:10]}",
            "severity": severity,
            "category": category,
            "title": title,
            "message": message,
            "triggered_at": now,
            "acknowledged": False,
            "acknowledged_at": None,
            "acknowledged_by": None,
        }
        self.db.alerts.insert_one(doc)
        return self._clean_alert(doc)

    def list_alerts(self, limit: int = 25) -> list[dict[str, Any]]:
        cursor = (
            self.db.alerts.find()
            .sort([("acknowledged", 1), ("triggered_at", -1)])
            .limit(limit)
        )
        return [self._clean_alert(d) for d in cursor]

    def ack_alert(self, alert_id: str, username: str) -> dict[str, Any] | None:
        res = self.db.alerts.find_one_and_update(
            {"_id": alert_id},
            {
                "$set": {
                    "acknowledged": True,
                    "acknowledged_at": utc_now_iso(),
                    "acknowledged_by": username,
                }
            },
            return_document=True,
        )
        return self._clean_alert(res) if res else None


storage: StorageBackend = (
    MongoStorage() if settings.db_backend == "mongodb" else SqliteStorage()
)

