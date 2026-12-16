"""Beklenmeyen bir hata bağlantıyı düşürmez; kullanıcıya bildirilir."""

import asyncio
import sqlite3

from app.copilot.sources import AudioSources
from app.realtime.socket import UNEXPECTED_ERROR_MESSAGE
from tests.fakes import FakeSttFactory


def _create_profile(client) -> int:
    return client.post("/api/profiles", json={"name": "P"}).json()["data"]["id"]


def _locked(*_args: object) -> None:
    raise sqlite3.OperationalError("database is locked")


def test_copilot_socket_survives_unexpected_error(client, monkeypatch):
    profile_id = _create_profile(client)
    profiles = client.app.state.profiles
    with client.websocket_connect("/ws") as ws:
        with monkeypatch.context() as patch:
            patch.setattr(profiles, "find_by_id", _locked)
            ws.send_json({"type": "set_profile", "profile_id": profile_id})
            error = ws.receive_json()

        ws.send_json({"type": "set_profile", "profile_id": profile_id})
        after = ws.receive_json()

    assert error == {"type": "error", "message": UNEXPECTED_ERROR_MESSAGE}
    assert after["type"] == "profile_changed"


def test_practice_socket_survives_unexpected_error(client, monkeypatch):
    interviewers = client.app.state.interviewers
    with client.websocket_connect("/ws/practice") as ws:
        with monkeypatch.context() as patch:
            patch.setattr(interviewers, "find_by_id", _locked)
            ws.send_json({"type": "practice_start", "interviewer_id": 1})
            error = ws.receive_json()

        ws.send_json({"type": "practice_start", "interviewer_id": 999})
        after = ws.receive_json()

    assert error == {"type": "error", "message": UNEXPECTED_ERROR_MESSAGE}
    assert after == {"type": "error", "message": "Seçilen mülakatçı bulunamadı"}


async def test_source_is_marked_lost_when_transcript_handler_crashes():
    sent: list[dict] = []
    lost: list[str] = []

    async def send(message: dict) -> None:
        sent.append(message)

    async def crash(_source: str, _event: object) -> None:
        raise RuntimeError("boom")

    factory = FakeSttFactory()
    sources = AudioSources(send, factory, crash, lost.append)
    await sources.open("mic", diarize=False)

    factory.streams[0].emit("hello")
    await asyncio.sleep(0.05)

    assert not sources.is_listening
    assert lost == ["mic"]
    assert sent[-2]["status"] == "lost"
    assert sent[-1]["type"] == "error"


async def test_practice_stops_when_transcript_handler_crashes(settings, repo, user_settings):
    from tests.test_practice_session import Harness, _start

    harness = Harness(settings, repo, user_settings)
    await _start(harness)

    async def crash(_event: object) -> None:
        raise RuntimeError("boom")

    harness.session._on_transcript = crash
    harness.factory.streams[0].emit("hello")
    await asyncio.sleep(0.05)

    assert "beklenmedik" in harness.of_type("error")[-1]["message"]
    assert harness.of_type("practice_stopped")
