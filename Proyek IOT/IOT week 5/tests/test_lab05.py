from pathlib import Path
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import main as backend_main  # noqa: E402


def run_all_tests() -> None:
    # Reset state sebelum pengujian
    backend_main.telemetry_history.clear()
    backend_main.device_state.clear()
    backend_main.device_sockets.clear()
    backend_main.dashboard_sockets.clear()

    client = TestClient(backend_main.app)

    # 1. Dashboard HTML (200 OK)
    res_home = client.get("/")
    assert res_home.status_code == 200, f"Expected 200, got {res_home.status_code}"

    # 2. Uji positif POST /api/v1/telemetry -> 201 Created
    valid_payload = {
        "node_id": "esp32-bengkulu-01",
        "seq": 1,
        "temp_c": 29.5,
        "hum_pct": 78.0,
        "water_level_cm": 85.5,
        "pump_state": "OFF",
    }
    res_post = client.post("/api/v1/telemetry", json=valid_payload)
    assert res_post.status_code == 201, f"Expected 201, got {res_post.status_code}"
    assert res_post.json()["status"] == "accepted"

    # 3. Uji negatif Pydantic -> 422 Unprocessable Entity
    invalid_payload = {
        "node_id": "esp32-bengkulu-01",
        "seq": 2,
        "temp_c": -99.0,
        "hum_pct": 78.0,
        "water_level_cm": 85.5,
        "pump_state": "OFF",
    }
    res_invalid = client.post("/api/v1/telemetry", json=invalid_payload)
    assert res_invalid.status_code == 422, f"Expected 422, got {res_invalid.status_code}"

    # 4. Uji GET /latest
    res_latest = client.get("/latest")
    assert res_latest.status_code == 200
    assert res_latest.json()["latest"]["seq"] == 1

    # 5. Uji C6 (a) GET /api/v1/stats (rata-rata, min, maks dari <= 50 rekaman terakhir)
    for i in range(2, 62):
        client.post(
            "/api/v1/telemetry",
            json={
                "node_id": "esp32-bengkulu-01",
                "seq": i,
                "temp_c": 28.0,
                "hum_pct": 70.0,
                "water_level_cm": float(50 + (i % 20)),
                "pump_state": "OFF",
            },
        )
    res_stats = client.get("/api/v1/stats")
    assert res_stats.status_code == 200
    stats = res_stats.json()
    assert stats["sample_size"] == 50, f"Expected 50 samples, got {stats['sample_size']}"
    assert stats["min_water_level_cm"] is not None
    assert stats["max_water_level_cm"] is not None
    assert stats["avg_water_level_cm"] is not None

    # 6. Uji WebSocket Push Dashboard -> Device + ACK & Auto-Flood Guard
    with client.websocket_connect("/ws/device/esp32-bengkulu-01") as dev_ws:
        with client.websocket_connect("/ws/dashboard") as dash_ws:
            init_msg = dash_ws.receive_json()
            assert init_msg["type"] == "INIT"

            # Kirim perintah Nyalakan Pompa dari dashboard
            dash_ws.send_json(
                {
                    "type": "PUMP_CMD",
                    "node_id": "esp32-bengkulu-01",
                    "pump_state": "ON",
                }
            )
            cmd_msg = dev_ws.receive_json()
            assert cmd_msg["type"] == "ACTUATOR_CMD"
            assert cmd_msg["pump_state"] == "ON"
            assert cmd_msg["source"] == "DASHBOARD"

            # Perangkat membalas ACK
            dev_ws.send_json(
                {
                    "type": "ACK",
                    "node_id": "esp32-bengkulu-01",
                    "pump_state": "ON",
                }
            )

            # Uji C6 (b) Auto-Flood Guard saat water_level_cm >= 150.0
            res_flood = client.post(
                "/api/v1/telemetry",
                json={
                    "node_id": "esp32-bengkulu-01",
                    "seq": 100,
                    "temp_c": 27.5,
                    "hum_pct": 90.0,
                    "water_level_cm": 165.0,
                    "pump_state": "OFF",
                },
            )
            assert res_flood.status_code == 201
            flood_cmd = dev_ws.receive_json()
            assert flood_cmd["type"] == "ACTUATOR_CMD"
            assert flood_cmd["pump_state"] == "ON"
            assert flood_cmd["source"] == "AUTO_FLOOD_GUARD"

    print("SEMUA PENGUJIAN LAB-05 BERHASIL!")


if __name__ == "__main__":
    run_all_tests()
