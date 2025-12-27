import asyncio

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.utils.websocket_manager import manager


@pytest.fixture(autouse=True)
def _reset_ws_manager():
    manager.reset_for_tests()
    yield
    manager.reset_for_tests()


def test_websocket_status_connection_and_ping_pong():
    with TestClient(app) as client:
        with client.websocket_connect("/ws/status") as websocket:
            websocket.send_json({"type": "ping"})
            data = websocket.receive_json()
            assert data["type"] == "pong"


def test_websocket_status_connection_api_v1_path():
    with TestClient(app) as client:
        with client.websocket_connect("/api/v1/ws/status") as websocket:
            websocket.send_text("ping")
            data = websocket.receive_json()
            assert data["type"] == "pong"


def test_websocket_status_backlog_replayed_on_connect():
    asyncio.run(manager.broadcast_status("video123", "uploading", 50))

    with TestClient(app) as client:
        with client.websocket_connect("/ws/status") as websocket:
            data = websocket.receive_json()
            assert data["type"] == "status_update"
            assert data["data"]["upload_id"] == "video123"
            assert data["data"]["status"] == "uploading"
            assert data["data"]["progress"] == 50


def test_websocket_queue_update_emitted_on_start_uploads():
    with TestClient(app) as client:
        with client.websocket_connect("/ws/status") as websocket:
            response = client.post("/api/v1/uploads/start", json={"video_ids": []})
            assert response.status_code == 200

            message = websocket.receive_json()
            assert message["type"] == "queue_update"


def test_websocket_logs_receives_log_entry_from_request():
    with TestClient(app) as client:
        with client.websocket_connect("/ws/logs") as websocket:
            response = client.get("/api/health")
            assert response.status_code == 200

            # We may receive other log entries too; assert at least one is a log_entry.
            message = websocket.receive_json()
            assert message["type"] == "log_entry"
            assert "message" in message["data"]


def test_websocket_progress_receives_diagnostics_updates():
    with TestClient(app) as client:
        with client.websocket_connect("/ws/progress") as websocket:
            response = client.get("/api/v1/diagnostics")
            assert response.status_code == 200

            message = websocket.receive_json()
            assert message["type"] == "progress_update"
            assert message["data"]["operation"] == "diagnostics"
