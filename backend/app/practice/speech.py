"""Mülakatçının akan metnini cümle cümle seslendirir.

Bir cümle çalınırken sonraki cümleler arka planda sese çevrilir; böylece
ilk ses hızlı başlar ve cümleler arasında boşluk kalmaz.
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import aclosing

from app.interviewers.prompts import END_MARKER
from app.llm.service import LlmError
from app.practice.sentences import split_sentences
from app.tts.base import AudioPlayer, TextToSpeech, TtsError

OnSpoken = Callable[[str], Awaitable[None]]
_Item = tuple[str, asyncio.Task[bytes]]


def strip_marker(text: str) -> str:
    return text.replace(END_MARKER, "").strip()


async def speak(
    chunks: AsyncIterator[str],
    tts: TextToSpeech,
    player: AudioPlayer,
    voice: str,
    on_spoken: OnSpoken,
) -> bool:
    """Metni seslendirir; mülakatçı mülakatı bitirdiyse True döner.

    on_spoken her cümle çalınmaya başlamadan hemen önce çağrılır.
    """
    queue: asyncio.Queue[_Item | None] = asyncio.Queue()
    synth_tasks: list[asyncio.Task[bytes]] = []
    raw_parts: list[str] = []

    def enqueue(sentence: str) -> None:
        clean = strip_marker(sentence)
        if not clean:
            return
        task = asyncio.create_task(tts.synthesize(clean, voice))
        synth_tasks.append(task)
        queue.put_nowait((clean, task))

    async def produce() -> None:
        buffer = ""
        try:
            # İptalde Claude akışı GC'yi beklemeden hemen kapanır.
            async with aclosing(chunks) as stream:
                async for chunk in stream:
                    raw_parts.append(chunk)
                    sentences, buffer = split_sentences(buffer + chunk)
                    for sentence in sentences:
                        enqueue(sentence)
            enqueue(buffer)
        finally:
            queue.put_nowait(None)

    async def consume() -> None:
        while (item := await queue.get()) is not None:
            sentence, task = item
            audio = await task
            await on_spoken(sentence)
            await player.play(audio)

    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(produce())
            group.create_task(consume())
    except BaseExceptionGroup as group_error:
        known = _first_known(group_error)
        if known is None:
            raise
        raise known from None
    finally:
        for task in synth_tasks:
            task.cancel()
        await asyncio.gather(*synth_tasks, return_exceptions=True)
    return END_MARKER in "".join(raw_parts)


def _first_known(group_error: BaseExceptionGroup) -> BaseException | None:
    """Kullanıcıya gösterilebilir ilk hatayı seçer."""
    match = group_error.subgroup((LlmError, TtsError))
    if match is None:
        return None
    leaf: BaseException = match
    while isinstance(leaf, BaseExceptionGroup):
        leaf = leaf.exceptions[0]
    return leaf
