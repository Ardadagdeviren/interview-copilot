"""STT soyutlaması: oturum kodu yalnızca bu arayüzü bilir."""

from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol


class SttError(Exception):
    """STT bağlantısı kurulamadı veya koptu."""


@dataclass(frozen=True)
class TranscriptEvent:
    text: str
    is_final: bool
    speaker: int | None = None


class SttStream(Protocol):
    async def send_audio(self, pcm: bytes) -> None: ...

    def events(self) -> AsyncIterator[TranscriptEvent]: ...

    async def close(self) -> None: ...


# diarize=True ise konuşmacı ayrıştırma istenir.
SttFactory = Callable[[bool], Awaitable[SttStream]]
