import json
import logging
import ssl
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable
from app.config import settings

if TYPE_CHECKING:
    import paho.mqtt.client as mqtt

logger = logging.getLogger("smr.mqtt")


class MqttBridge:
    def __init__(self) -> None:
        self._client: Any = None
        self._on_telemetry: Callable[[dict[str, Any]], None] | None = None
        self._on_lwt: Callable[[str], None] | None = None
        self.connected: bool = False

    def start(
        self,
        *,
        on_telemetry: Callable[[dict[str, Any]], None],
        on_lwt: Callable[[str], None],
    ) -> None:
        if not settings.mqtt_enabled:
            logger.info("MQTT bridge disabled (SMR_MQTT_ENABLED=false)")
            return

        import paho.mqtt.client as mqtt

        self._on_telemetry = on_telemetry
        self._on_lwt = on_lwt

        client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="smr-fastapi-backend",
            protocol=mqtt.MQTTv311,
        )

        if settings.mqtt_username:
            client.username_pw_set(settings.mqtt_username, settings.mqtt_password)

        if settings.mqtt_tls_enabled:
            ca = settings.mqtt_ca_cert if Path(settings.mqtt_ca_cert).exists() else None
            cert = (
                settings.mqtt_client_cert
                if Path(settings.mqtt_client_cert).exists()
                else None
            )
            key = (
                settings.mqtt_client_key
                if Path(settings.mqtt_client_key).exists()
                else None
            )
            client.tls_set(
                ca_certs=ca,
                certfile=cert,
                keyfile=key,
                tls_version=ssl.PROTOCOL_TLSv1_2,
            )

        def on_connect(c: Any, _userdata: Any, _flags: Any, reason_code: Any, _props: Any) -> None:
            if reason_code == 0:
                self.connected = True
                logger.info("Connected to MQTT broker %s:%s (TLS=%s)", settings.mqtt_host, settings.mqtt_port, settings.mqtt_tls_enabled)
                c.subscribe("smr/devices/+/telemetry", qos=1)
                c.subscribe("smr/devices/+/lwt", qos=1)
            else:
                self.connected = False
                logger.warning("MQTT connection rejected: %s", reason_code)

        def on_disconnect(_c: Any, _userdata: Any, _flags: Any, _rc: Any, _props: Any) -> None:
            self.connected = False

        def on_message(_c: Any, _userdata: Any, msg: Any) -> None:
            topic = msg.topic
            raw = msg.payload.decode("utf-8", errors="ignore")
            parts = topic.split("/")
            device_id = parts[2] if len(parts) >= 4 else "ESP32-SMR-001"
            if topic.endswith("/lwt") and raw.strip().upper() == "OFFLINE":
                if self._on_lwt:
                    self._on_lwt(device_id)
                return
            if topic.endswith("/telemetry"):
                try:
                    data = json.loads(raw)
                    if isinstance(data, dict) and self._on_telemetry:
                        data.setdefault("deviceId", device_id)
                        self._on_telemetry(data)
                except json.JSONDecodeError:
                    logger.warning("Invalid JSON telemetry on %s", topic)

        client.on_connect = on_connect
        client.on_disconnect = on_disconnect
        client.on_message = on_message

        try:
            client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=30)
            client.loop_start()
            self._client = client
        except Exception as exc:
            logger.warning("Failed to start MQTT bridge: %s", exc)

    def stop(self) -> None:
        if self._client is not None:
            self._client.loop_stop()
            self._client.disconnect()
            self._client = None
            self.connected = False

    def publish_command(
        self,
        device_id: str,
        *,
        operating_mode: str,
        repellent_state: str,
        command_seq: int,
    ) -> None:
        if self._client is None or not self.connected:
            return
        payload = json.dumps(
            {
                "operatingMode": operating_mode,
                "repellentState": repellent_state,
                "commandSeq": command_seq,
            }
        )
        self._client.publish(f"smr/devices/{device_id}/command", payload, qos=1, retain=True)

    def publish_schedules(
        self, device_id: str, schedules: list[dict[str, str]]
    ) -> None:
        if self._client is None or not self.connected:
            return
        payload = json.dumps({"schedules": schedules})
        self._client.publish(f"smr/devices/{device_id}/schedules", payload, qos=1, retain=True)


mqtt_bridge = MqttBridge()
