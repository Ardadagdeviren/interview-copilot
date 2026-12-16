"""Copilot'un ses kaynakları: her kaynak için bir yazıya dökme bağlantısı.

Mikrofon ve sistem sesi ayrı bağlantılardan yazıya dökülür. Bu sınıf
bağlantıları açar, gelen sesi iletir, dönen metni oturuma aktarır ve kopan
kaynağı arayüze bildirir. Metnin kime ait olduğuna oturum karar verir.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.stt.base import SttError, SttFactory, SttStream, TranscriptEvent

Send = Callable[[dict[str, Any]], Awaitable[None]]
TranscriptHandler = Callable[[str, TranscriptEvent], Awaitable[None]]
LostHandler = Callable[[str], None]

CLOSED_REASON = "Yazıya dökme bağlantısı kapandı"
SOURCE_LOST_REASON = "Ses kaynağı koptu"
ALL_LOST_MESSAGE = "Tüm ses kaynakları koptu; dinleme durdu"
UNEXPECTED_REASON = "Yazıya dökme beklenmedik şekilde durdu"

logger = logging.getLogger(__name__)


class AudioSources:
    def __init__(
        self,
        send: Send,
        stt_factory: SttFactory,
        on_transcript: TranscriptHandler,
        on_lost: LostHandler,
    ) -> None:
        self._send = send
        self._stt_factory = stt_factory
        self._on_transcript = on_transcript
        # Kaynak koptuğunda oturum o kaynağın yarım kalan cümlesini unutur.
        self._on_lost = on_lost
        self._streams: dict[str, SttStream] = {}
        self._pump_tasks: dict[str, asyncio.Task[None]] = {}

    @property
    def is_listening(self) -> bool:
        """En az bir kaynak hâlâ dinleniyor."""
        return bool(self._streams)

    async def open(self, source: str, diarize: bool) -> str | None:
        """Kaynağı açar; açılamazsa hata nedenini döndürür."""
        try:
            stream = await self._stt_factory(diarize)
        except SttError as error:
            await self._send_status(source, "lost", str(error))
            return str(error)
        self._streams = {**self._streams, source: stream}
        self._pump_tasks = {
            **self._pump_tasks,
            source: asyncio.create_task(self._pump(source, stream)),
        }
        await self._send_status(source, "listening")
        return None

    async def send_audio(self, source: str, pcm: bytes) -> None:
        stream = self._streams.get(source)
        if stream is None:
            return
        try:
            await stream.send_audio(pcm)
        except SttError as error:
            await self.mark_lost(source, str(error))

    async def mark_lost(self, source: str, reason: str = SOURCE_LOST_REASON) -> None:
        stream = self._streams.get(source)
        if stream is None:
            return
        self._streams = {key: value for key, value in self._streams.items() if key != source}
        self._on_lost(source)
        await stream.close()
        await self._send_status(source, "lost", reason)
        if not self._streams:
            await self._send({"type": "error", "message": ALL_LOST_MESSAGE})

    def detach(self) -> tuple[list[asyncio.Task[None]], list[SttStream]]:
        """Tüm kaynakları bırakır; okuma görevlerini iptal eder.

        Hemen (await etmeden) yapılır ki kapanış sürerken yeni ses ya da metin
        işlenmesin. Görevleri beklemek ve bağlantıları kapatmak çağırana kalır;
        böylece oturumun kendi görevleriyle birlikte beklenirler.
        """
        tasks = list(self._pump_tasks.values())
        streams = list(self._streams.values())
        self._pump_tasks = {}
        self._streams = {}
        for task in tasks:
            task.cancel()
        return tasks, streams

    async def _pump(self, source: str, stream: SttStream) -> None:
        reason = CLOSED_REASON
        try:
            async for event in stream.events():
                await self._on_transcript(source, event)
        except SttError as error:
            reason = str(error)
        except Exception:
            # Okuma görevi sessizce ölürse kaynak "dinliyor" görünmeye devam eder.
            logger.exception("%s kaynağının yazıya dökümü düştü", source)
            reason = UNEXPECTED_REASON
        await self.mark_lost(source, reason)

    async def _send_status(self, source: str, status: str, reason: str | None = None) -> None:
        message: dict[str, Any] = {"type": "source_status", "source": source, "status": status}
        if reason is not None:
            message = {**message, "reason": reason}
        await self._send(message)
