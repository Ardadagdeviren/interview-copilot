"""Yerel API yalnızca kendi adresinden gelen isteklere cevap verir (DNS rebinding koruması)."""

import pytest
from starlette.websockets import WebSocketDisconnect

FOREIGN_HOST = {"host": "evil.example:47615"}


@pytest.mark.parametrize("host", ["127.0.0.1:47615", "localhost:47615"])
def test_accepts_local_hosts(client, host):
    response = client.get("/api/health", headers={"host": host})

    assert response.status_code == 200


def test_rejects_foreign_host_on_rest(client):
    response = client.get("/api/profiles", headers=FOREIGN_HOST)

    assert response.status_code == 400


def test_rejects_foreign_host_on_websocket(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers=FOREIGN_HOST) as ws:
            # Bağlantı kabul edilirse cevap gelir ve test askıda kalmadan başarısız olur.
            ws.send_json({"type": "set_profile", "profile_id": 999})
            ws.receive_json()


def test_default_hosts_are_only_local():
    from app.config import Settings

    assert Settings(_env_file=None).allowed_hosts == ("127.0.0.1", "localhost")
