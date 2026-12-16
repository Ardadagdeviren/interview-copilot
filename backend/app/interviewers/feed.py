"""Deneme mülakatçısının sözlerini Copilot oturumlarına doğrudan iletir.

Copilot mülakatçıyı ses kaydından duymak zorunda kalmaz: mülakatçının her
cümlesi, çalınmaya başladığı anda Copilot'a gerçek bir sesli cümle gibi gelir.
Deneme mülakatı açıkken Copilot, mülakatçı kanalını yalnızca buradan alır.
"""

import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)

Listener = Callable[[str], Awaitable[None]]


class InterviewerFeed:
    def __init__(self) -> None:
        self._listeners: frozenset[Listener] = frozenset()
        self._active_sessions = 0
        self._is_speaking = False

    @property
    def is_active(self) -> bool:
        """Bir deneme mülakatı sürüyor."""
        return self._active_sessions > 0

    @property
    def is_speaking(self) -> bool:
        """Mülakatçı şu an konuşuyor (hoparlörden ses çıkıyor)."""
        return self.is_active and self._is_speaking

    def subscribe(self, listener: Listener) -> None:
        self._listeners = self._listeners | {listener}

    def unsubscribe(self, listener: Listener) -> None:
        self._listeners = self._listeners - {listener}

    def practice_started(self) -> None:
        self._active_sessions += 1

    def practice_finished(self) -> None:
        self._active_sessions = max(0, self._active_sessions - 1)
        if not self.is_active:
            self._is_speaking = False

    def set_speaking(self, is_speaking: bool) -> None:
        self._is_speaking = is_speaking

    async def publish(self, text: str) -> None:
        for listener in self._listeners:
            try:
                await listener(text)
            except Exception:
                # Bir Copilot oturumundaki hata deneme mülakatını durdurmamalı.
                logger.exception("Mülakatçı cümlesi Copilot'a iletilemedi")
