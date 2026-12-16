from fastapi import WebSocketDisconnect
from starlette.websockets import WebSocketState

from app.realtime.socket import create_sender


class FakeWebSocket:
    def __init__(self, state: WebSocketState, error: Exception | None = None) -> None:
        self.application_state = state
        self._error = error
        self.sent: list[dict] = []

    async def send_json(self, message: dict) -> None:
        if self._error is not None:
            raise self._error
        self.sent.append(message)


async def test_sender_sends_while_connected():
    websocket = FakeWebSocket(WebSocketState.CONNECTED)

    await create_sender(websocket)({"type": "ping"})

    assert websocket.sent == [{"type": "ping"}]


async def test_sender_skips_disconnected_client():
    websocket = FakeWebSocket(WebSocketState.DISCONNECTED)

    await create_sender(websocket)({"type": "ping"})

    assert websocket.sent == []


async def test_sender_ignores_client_that_drops_mid_send():
    for error in (WebSocketDisconnect(), RuntimeError("closed")):
        websocket = FakeWebSocket(WebSocketState.CONNECTED, error)

        await create_sender(websocket)({"type": "ping"})

        assert websocket.sent == []


async def test_sender_ignores_abrupt_connection_loss():
    for error in (ConnectionResetError("reset"), BrokenPipeError("pipe"), OSError("gone")):
        websocket = FakeWebSocket(WebSocketState.CONNECTED, error)

        await create_sender(websocket)({"type": "ping"})

        assert websocket.sent == []
