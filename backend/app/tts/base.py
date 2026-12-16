"""Seslendirme soyutlaması: deneme oturumu yalnızca bu arayüzleri bilir."""

from typing import Protocol


class TtsError(Exception):
    """Metin sese çevrilemedi veya ses çalınamadı (kullanıcıya gösterilebilir)."""


class TextToSpeech(Protocol):
    async def synthesize(self, text: str, voice: str) -> bytes: ...


class AudioPlayer(Protocol):
    async def play(self, audio: bytes) -> None:
        """Sesi çalar ve bitene kadar bekler. İptal edilirse çalmayı durdurur."""
        ...
