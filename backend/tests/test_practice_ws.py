import time

import pytest
from starlette.websockets import WebSocketDisconnect

from app.practice.session import ECHO_TAIL_SECONDS


def _receive_until(ws, message_type: str) -> list[dict]:
    received = []
    while True:
        message = ws.receive_json()
        received.append(message)
        if message["type"] == message_type:
            return received


def _create_interviewer(client) -> int:
    return client.post("/api/interviewers", json={"name": "Sarah"}).json()["data"]["id"]


def test_practice_flow_over_websocket(client, stt_factory, player):
    interviewer_id = _create_interviewer(client)
    with client.websocket_connect("/ws/practice") as ws:
        ws.send_json({"type": "practice_start", "interviewer_id": interviewer_id})
        _receive_until(ws, "practice_started")
        opening = _receive_until(ws, "practice_state")
        opening += _receive_until(ws, "practice_state")
        assert opening[-1]["state"] == "candidate"
        # Mikrofon, mülakatçının yankısı sönene kadar kapalı kalır.
        time.sleep(ECHO_TAIL_SECONDS + 0.05)

        ws.send_bytes(b"\x00" + b"\x10\x20")
        ws.send_bytes(b"\x01" + b"\x30")
        stt_factory.streams[0].emit("Great, thanks")
        ws.send_json({"type": "done_speaking"})
        answer = _receive_until(ws, "practice_state")

        ws.send_json({"type": "practice_stop"})
        _receive_until(ws, "practice_stopped")

    assert stt_factory.streams[0].audio == [b"\x10\x20"]
    finals = [m for m in answer if m["type"] == "practice_line" and m["is_final"]]
    assert finals[0] == {
        "type": "practice_line",
        "id": 2,
        "role": "candidate",
        "text": "Great, thanks",
        "is_final": True,
    }
    assert player.played[:2] == [b"Hi, I'm Sarah from Acme.", b"How are you doing today?"]


def test_invalid_practice_messages_are_ignored(client):
    with client.websocket_connect("/ws/practice") as ws:
        ws.send_text("not json")
        ws.send_json({"type": "practice_start"})
        ws.send_json({"type": "practice_start", "interviewer_id": 999})

        assert ws.receive_json() == {"type": "error", "message": "Seçilen mülakatçı bulunamadı"}


def test_practice_rejects_foreign_origin(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            "/ws/practice", headers={"origin": "https://evil.example"}
        ):
            pass


def test_copilot_hears_practice_interviewer_without_audio(client, stt_factory, profile):
    interviewer_id = _create_interviewer(client)
    with client.websocket_connect("/ws") as copilot, client.websocket_connect(
        "/ws/practice"
    ) as practice:
        copilot.send_json({"type": "start", "profile_id": profile.id, "mode": "system"})
        _receive_until(copilot, "started")

        practice.send_json({"type": "practice_start", "interviewer_id": interviewer_id})
        _receive_until(practice, "practice_started")
        heard = _receive_until(copilot, "translation")

        practice.send_json({"type": "practice_stop"})
        _receive_until(practice, "practice_stopped")

    transcripts = [m for m in heard if m["type"] == "transcript"]
    assert transcripts[0]["role"] == "them"
    assert transcripts[0]["text"] == "Hi, I'm Sarah from Acme."
    assert heard[-1]["type"] == "translation"


def test_feedback_is_requested_after_the_interview(client, stt_factory):
    interviewer_id = _create_interviewer(client)
    with client.websocket_connect("/ws/practice") as ws:
        ws.send_json({"type": "practice_start", "interviewer_id": interviewer_id})
        _receive_until(ws, "practice_started")
        _receive_until(ws, "practice_state")
        _receive_until(ws, "practice_state")
        stt_factory.streams[0].emit("Great, thanks")
        ws.send_json({"type": "done_speaking"})
        _receive_until(ws, "practice_state")
        ws.send_json({"type": "practice_stop"})
        _receive_until(ws, "practice_stopped")

        ws.send_json({"type": "request_feedback"})
        feedback = _receive_until(ws, "practice_feedback")[-1]["feedback"]

    assert feedback["overall_score"] == 6
