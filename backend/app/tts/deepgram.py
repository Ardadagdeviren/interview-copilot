"""Deepgram Aura ile metni sese çevirir (REST)."""

import logging

import httpx

from app.config import Settings
from app.tts.base import TtsError

logger = logging.getLogger(__name__)

DEEPGRAM_SPEAK_URL = "https://api.deepgram.com/v1/speak"
AUDIO_ENCODING = "mp3"
REQUEST_TIMEOUT_SECONDS = 20.0


class DeepgramTts:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._api_key = settings.deepgram_api_key
        self._client = client or httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS)

    async def synthesize(self, text: str, voice: str) -> bytes:
        if not self._api_key:
            raise TtsError("DEEPGRAM_API_KEY tanımlı değil (.env)")
        try:
            response = await self._client.post(
                DEEPGRAM_SPEAK_URL,
                params={"model": voice, "encoding": AUDIO_ENCODING},
                headers={"Authorization": f"Token {self._api_key}"},
                json={"text": text},
            )
        except httpx.HTTPError as error:
            logger.error("Deepgram seslendirme isteği başarısız: %s", error)
            raise TtsError("Deepgram seslendirme servisine ulaşılamadı") from error
        if response.status_code != httpx.codes.OK:
            logger.error(
                "Deepgram seslendirme hatası %s: %.300s", response.status_code, response.text
            )
            raise TtsError(f"Deepgram seslendirme hatası (HTTP {response.status_code})")
        return response.content

    async def close(self) -> None:
        await self._client.aclose()
