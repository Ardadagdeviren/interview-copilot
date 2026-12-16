"""Onay gelene kadar mesajları bekleten gönderici.

Soru algılama ile cevap üretimi aynı anda başlar. Cevap mesajları, model
"bu bir soru" diyene kadar burada tutulur; "değil" derse hiç gönderilmez.
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from app.llm.service import LlmError

Send = Callable[[dict[str, Any]], Awaitable[None]]


class GatedSender:
    def __init__(self, send: Send, confirmation: asyncio.Task[bool] | None) -> None:
        self._send = send
        self._confirmation = confirmation
        self._pending: tuple[dict[str, Any], ...] = ()
        self._is_open = confirmation is None

    async def send(self, message: dict[str, Any]) -> None:
        """Onay yoksa ya da olumluysa gönderir; karar beklenirken biriktirir."""
        if not self._is_open and self._is_confirmed_now():
            await self._open()
        if self._is_open:
            await self._send(message)
            return
        self._pending = (*self._pending, message)

    async def wait_for_confirmation(self) -> bool:
        """Kararı bekler; olumluysa biriken mesajları gönderip True döner."""
        if self._is_open:
            return True
        if not await self._verdict():
            self._pending = ()
            return False
        await self._open()
        return True

    def _is_confirmed_now(self) -> bool:
        task = self._confirmation
        if task is None or not task.done() or task.cancelled():
            return False
        return task.exception() is None and task.result()

    async def _verdict(self) -> bool:
        assert self._confirmation is not None
        try:
            return await asyncio.shield(self._confirmation)
        except LlmError:
            return False

    async def _open(self) -> None:
        self._is_open = True
        pending, self._pending = self._pending, ()
        for message in pending:
            await self._send(message)
