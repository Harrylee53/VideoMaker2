import asyncio

import pytest

from backend.utils.websocket_manager import ConnectionManager


class _FakeWebSocket:
    def __init__(self):
        self.sent = []

    async def send_json(self, message):
        self.sent.append(message)


@pytest.mark.parametrize("connection_type", ["status", "logs", "progress"])
def test_connect_replays_backlog(connection_type):
    manager = ConnectionManager(backlog_size=10)

    async def run():
        if connection_type == "status":
            await manager.broadcast_status("a", "pending")
        elif connection_type == "logs":
            await manager.broadcast_log("info", "hello")
        else:
            await manager.broadcast_progress("t", "op", 1)

        ws = _FakeWebSocket()
        await manager.connect(ws, connection_type)
        assert len(ws.sent) == 1

    asyncio.run(run())


def test_broadcast_targets_only_specific_type():
    manager = ConnectionManager(backlog_size=10)

    async def run():
        ws1 = _FakeWebSocket()
        ws2 = _FakeWebSocket()
        ws_logs = _FakeWebSocket()

        await manager.connect(ws1, "status")
        await manager.connect(ws2, "status")
        await manager.connect(ws_logs, "logs")

        await manager.broadcast_status("video1", "uploading", 10)

        assert len(ws1.sent) == 1
        assert len(ws2.sent) == 1
        assert len(ws_logs.sent) == 0

    asyncio.run(run())
