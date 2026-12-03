import os
from pathlib import Path


def _load_dotenv_if_present() -> None:
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv_if_present()


class Settings:
    db_backend: str = os.getenv("SMR_DB_BACKEND", "sqlite").lower()
    db_path: str = str(
        (Path(__file__).resolve().parent.parent / os.getenv("SMR_DB_PATH", "smr_iot.db"))
    )
    mongo_uri: str = os.getenv(
        "SMR_MONGO_URI",
        "mongodb://smr_admin:smr_mongo_pass_change_me@localhost:27017/smr_iot?authSource=admin",
    )
    mongo_db: str = os.getenv("SMR_MONGO_DB", "smr_iot")

    mqtt_enabled: bool = os.getenv("SMR_MQTT_ENABLED", "false").lower() == "true"
    mqtt_host: str = os.getenv("SMR_MQTT_HOST", "localhost")
    mqtt_port: int = int(os.getenv("SMR_MQTT_PORT", "8883"))
    mqtt_username: str = os.getenv("SMR_MQTT_USERNAME", "smr_backend")
    mqtt_password: str = os.getenv("SMR_MQTT_PASSWORD", "")
    mqtt_tls_enabled: bool = os.getenv("SMR_MQTT_TLS_ENABLED", "true").lower() == "true"
    mqtt_ca_cert: str = os.getenv("SMR_MQTT_CA_CERT", "")
    mqtt_client_cert: str = os.getenv("SMR_MQTT_CLIENT_CERT", "")
    mqtt_client_key: str = os.getenv("SMR_MQTT_CLIENT_KEY", "")

    admin_username: str = os.getenv("SMR_ADMIN_USERNAME", "admin")
    admin_password: str = os.getenv("SMR_ADMIN_PASSWORD", "admin123")
    auth_secret: str = os.getenv("SMR_AUTH_SECRET", "dev-only-change-in-production")
    esp32_token: str = os.getenv("SMR_ESP32_TOKEN", "")
    cors_origins: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "SMR_CORS_ORIGINS",
            "https://localhost,http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]
    esp32_offline_timeout_sec: int = int(
        os.getenv("SMR_ESP32_OFFLINE_TIMEOUT_SEC", "12")
    )
    temp_alert_threshold_c: float = float(
        os.getenv("SMR_TEMP_ALERT_THRESHOLD_C", "34.0")
    )
    humidity_alert_threshold_pct: float = float(
        os.getenv("SMR_HUMIDITY_ALERT_THRESHOLD_PCT", "80.0")
    )


settings = Settings()
