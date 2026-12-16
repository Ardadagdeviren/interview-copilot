"""Deepgram canlı yazıya dökme istemcisi (WebSocket)."""

import json
import logging
from collections import Counter
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import urlencode

import websockets
from websockets.asyncio.client import ClientConnection
from websockets.exceptions import WebSocketException

from app.config import Settings
from app.stt.base import SttError, SttFactory, TranscriptEvent

logger = logging.getLogger(__name__)

DEEPGRAM_URL = "wss://api.deepgram.com/v1/listen"
SAMPLE_RATE = 16_000
ENDPOINTING_MS = 300
CONNECT_TIMEOUT_SECONDS = 10


def build_url(settings: Settings, diarize: bool) -> str:
    params = {
        "model": settings.deepgram_model,
        "language": settings.interview_language,
        "encoding": "linear16",
        "sample_rate": SAMPLE_RATE,
        "channels": 1,
        "interim_results": "true",
        "smart_format": "true",
        "endpointing": ENDPOINTING_MS,
        "diarize": "true" if diarize else "false",
    }
    return f"{DEEPGRAM_URL}?{urlencode(params)}"


def _dominant_speaker(words: list[dict[str, Any]]) -> int | None:
    speakers = [word["speaker"] for word in words if isinstance(word.get("speaker"), int)]
    if not speakers:
        return None
    return Counter(speakers).most_common(1)[0][0]


def parse_message(raw: str | bytes) -> TranscriptEvent | None:
    """Deepgram mesajını olaya çevirir; transkript değilse None döner."""
    try:
        message = json.loads(raw)
    except (ValueError, TypeError):
        logger.warning("Deepgram mesajı çözümlenemedi")
        return None
    if not isinstance(message, dict) or message.get("type") != "Results":
        return None
    alternatives = (message.get("channel") or {}).get("alternatives") or []
    if not alternatives:
        return None
    best = alternatives[0]
    text = (best.get("transcript") or "").strip()
    if not text:
        return None
    return TranscriptEvent(
        text=text,
        is_final=bool(message.get("is_final")),
        speaker=_dominant_speaker(best.get("words") or []),
    )


class DeepgramStream:
    def __init__(self, connection: ClientConnection) -> None:
        self._connection = connection

    async def send_audio(self, pcm: bytes) -> None:
        try:
            await self._connection.send(pcm)
        except WebSocketException as error:
            raise SttError("Deepgram bağlantısı koptu") from error

    async def events(self) -> AsyncIterator[TranscriptEvent]:
        try:
            async for raw in self._connection:
                event = parse_message(raw)
                if event is not None:
                    yield event
        except WebSocketException as error:
            raise SttError("Deepgram bağlantısı koptu") from error

    async def close(self) -> None:
        try:
            await self._connection.close()
        except WebSocketException:
            logger.debug("Deepgram bağlantısı kapatılırken hata", exc_info=True)


def create_deepgram_factory(settings: Settings) -> SttFactory:
    async def factory(diarize: bool) -> DeepgramStream:
        if not settings.deepgram_api_key:
            raise SttError("DEEPGRAM_API_KEY tanımlı değil (.env)")
        try:
            connection = await websockets.connect(
                build_url(settings, diarize),
                additional_headers={"Authorization": f"Token {settings.deepgram_api_key}"},
                open_timeout=CONNECT_TIMEOUT_SECONDS,
            )
        except (WebSocketException, OSError, TimeoutError) as error:
            logger.error("Deepgram bağlantısı kurulamadı: %s", error)
            raise SttError("Deepgram bağlantısı kurulamadı") from error
        return DeepgramStream(connection)

    return factory
