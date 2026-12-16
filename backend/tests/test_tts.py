import asyncio
import stat

import httpx
import pytest

from app.config import Settings
from app.tts.base import TtsError
from app.tts.deepgram import DEEPGRAM_SPEAK_URL, DeepgramTts
from app.tts.player import AfplayPlayer


def _tts(handler, api_key: str = "secret") -> DeepgramTts:
    settings = Settings(_env_file=None, deepgram_api_key=api_key)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return DeepgramTts(settings, client)


async def test_synthesize_posts_text_with_voice_and_returns_audio():
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, content=b"mp3-bytes")

    audio = await _tts(handler).synthesize("Hello there.", "aura-2-thalia-en")

    assert audio == b"mp3-bytes"
    request = requests[0]
    assert str(request.url).startswith(DEEPGRAM_SPEAK_URL)
    assert request.url.params["model"] == "aura-2-thalia-en"
    assert request.headers["Authorization"] == "Token secret"
    assert request.content == b'{"text":"Hello there."}'


async def test_synthesize_reports_http_errors():
    tts = _tts(lambda _: httpx.Response(401, text="bad key"))

    with pytest.raises(TtsError, match="HTTP 401"):
        await tts.synthesize("Hi", "aura-2-thalia-en")


async def test_synthesize_reports_connection_errors():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(TtsError, match="ulaşılamadı"):
        await _tts(handler).synthesize("Hi", "aura-2-thalia-en")


async def test_synthesize_requires_api_key():
    tts = _tts(lambda _: httpx.Response(200), api_key="")

    with pytest.raises(TtsError, match="DEEPGRAM_API_KEY"):
        await tts.synthesize("Hi", "aura-2-thalia-en")


def _script(tmp_path, body: str) -> str:
    path = tmp_path / "player.sh"
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


async def test_player_runs_command_and_removes_temp_file(tmp_path):
    log = tmp_path / "played.txt"
    player = AfplayPlayer(_script(tmp_path, f'cat "$1" > {log}; echo "$1" >> {log}.path'))

    await player.play(b"audio")

    assert log.read_bytes() == b"audio"
    played_path = (tmp_path / "played.txt.path").read_text().strip()
    assert not (tmp_path / played_path).exists()


async def test_player_reports_failure_and_missing_command(tmp_path):
    with pytest.raises(TtsError, match="Ses çalınamadı"):
        await AfplayPlayer(_script(tmp_path, "exit 1")).play(b"audio")
    with pytest.raises(TtsError, match="bulunamadı"):
        await AfplayPlayer("no-such-player-xyz").play(b"audio")


async def test_cancelling_playback_kills_the_player(tmp_path):
    task = asyncio.create_task(AfplayPlayer(_script(tmp_path, "sleep 5")).play(b"audio"))
    await asyncio.sleep(0.2)

    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, timeout=2)
