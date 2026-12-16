import pytest
from starlette.websockets import WebSocketDisconnect


def _receive_until(ws, message_type: str) -> list[dict]:
    received = []
    while True:
        message = ws.receive_json()
        received.append(message)
        if message["type"] == message_type:
            return received


def _create_profile(client) -> int:
    return client.post("/api/profiles", json={"name": "P"}).json()["data"]["id"]


def test_full_flow_over_websocket(client, stt_factory):
    profile_id = _create_profile(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "start", "profile_id": profile_id, "mode": "dual"})
        _receive_until(ws, "started")

        ws.send_bytes(b"\x01" + b"\x10\x20")
        ws.send_bytes(b"\x07" + b"\x10\x20")
        stt_factory.streams[1].emit("What is REST?")
        translation = _receive_until(ws, "translation")[-1]
        ws.send_json({"type": "generate_answer"})
        answer = _receive_until(ws, "answer_done")

        ws.send_json({"type": "stop"})
        _receive_until(ws, "stopped")

    assert stt_factory.streams[1].audio == [b"\x10\x20"]
    assert stt_factory.streams[0].audio == []
    assert translation["text"] == "TR:What is REST?"
    assert "".join(m["text"] for m in answer if m["type"] == "answer_delta") == "Full answer."


def test_invalid_messages_are_ignored(client):
    profile_id = _create_profile(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_text("not json")
        ws.send_json({"type": "start", "profile_id": profile_id, "mode": "bogus"})
        ws.send_json({"type": "set_profile", "profile_id": profile_id})

        assert ws.receive_json()["type"] == "profile_changed"


def test_rejects_foreign_origin(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"origin": "https://evil.example"}):
            pass


def test_accepts_allowed_origin(client):
    profile_id = _create_profile(client)
    with client.websocket_connect("/ws", headers={"origin": "file://"}) as ws:
        ws.send_json({"type": "set_profile", "profile_id": profile_id})
        assert ws.receive_json()["type"] == "profile_changed"


def test_auto_answer_flag_reaches_session(client, stt_factory):
    profile_id = _create_profile(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "start", "profile_id": profile_id, "mode": "dual", "auto_answer": True})
        _receive_until(ws, "started")
        ws.send_json({"type": "set_auto_answer", "enabled": True})

        stt_factory.streams[1].emit("What is REST?")
        answer = _receive_until(ws, "answer_done")

    assert "".join(m["text"] for m in answer if m["type"] == "answer_delta") == "Full answer."


def test_natural_speech_toggle_is_accepted(client, stt_factory):
    profile_id = _create_profile(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_json(
            {"type": "start", "profile_id": profile_id, "mode": "dual", "natural_speech": True}
        )
        _receive_until(ws, "started")
        ws.send_json({"type": "set_natural_speech", "enabled": False})
        stt_factory.streams[1].emit("What is REST?")
        _receive_until(ws, "translation")
        ws.send_json({"type": "generate_answer"})
        _receive_until(ws, "answer_done")


def test_start_with_partner_tags_system_speech(client, stt_factory):
    profile_id = client.post("/api/profiles", json={"name": "Alex - Park"}).json()["data"]["id"]
    partner_id = client.post("/api/profiles", json={"name": "Mehmet Özgür - Park"}).json()["data"]["id"]
    with client.websocket_connect("/ws") as ws:
        ws.send_json(
            {"type": "start", "profile_id": profile_id, "mode": "dual", "partner_profile_id": partner_id}
        )
        started = _receive_until(ws, "started")[-1]
        stt_factory.streams[1].emit("Why Seaside?")
        tag = _receive_until(ws, "tag")[-1]
        ws.send_json({"type": "stop"})
        _receive_until(ws, "stopped")

    assert started["partner_name"] == "Mehmet Özgür"
    assert (tag["speaker"], tag["addressee"]) == ("interviewer", "unclear")


def _create_interviewer(client) -> int:
    body = {"name": "Emily", "notes": "1. Tell me about yourself. (always)\n2. Why us?"}
    return client.post("/api/interviewers", json=body).json()["data"]["id"]


def test_interviewer_role_sends_lines_to_read(client):
    interviewer_id = _create_interviewer(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_json(
            {"type": "start", "role": "interviewer", "interviewer_id": interviewer_id, "mode": "dual"}
        )
        started = _receive_until(ws, "started")[-1]
        opening = _receive_until(ws, "answer_done")
        translation = _receive_until(ws, "answer_translation")[-1]

    assert started["role"] == "interviewer"
    assert started["interviewer"]["name"] == "Emily"
    line = "".join(m["text"] for m in opening if m["type"] == "answer_delta")
    assert line == "Hi, I'm Sarah from Acme. How are you doing today?"
    assert translation["text"] == f"TR:{line}"


def test_start_without_the_role_profile_is_ignored(client):
    profile_id = _create_profile(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "start", "role": "interviewer", "mode": "dual"})
        ws.send_json({"type": "start", "mode": "dual"})
        ws.send_json({"type": "set_profile", "profile_id": profile_id})

        assert ws.receive_json()["type"] == "profile_changed"
