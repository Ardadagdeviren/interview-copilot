"""Copilot ve deneme mülakatı WebSocket uçlarının ortak iskeleti.

İki uç da aynı kurallarla çalışır: izin verilmeyen kaynaktan gelen bağlantıyı
reddeder, kopmuş istemciye yazmaya çalışmaz ve gelen çerçeveleri ses (ilk bayt
kaynak öneki) ile metin (JSON mesaj) olarak ayırır.
"""

import logging
from collections.abc import Awaitable, Callable, Iterable
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

logger = logging.getLogger(__name__)

WS_POLICY_VIOLATION = 1008
UNEXPECTED_ERROR_MESSAGE = "Beklenmeyen bir hata oldu; işlem yapılamadı"

Sender = Callable[[dict[str, Any]], Awaitable[None]]
AudioHandler = Callable[[int, bytes], Awaitable[None]]
TextHandler = Callable[[str], Awaitable[None]]


async def accept_if_allowed(websocket: WebSocket, allowed_origins: Iterable[str]) -> bool:
    """Kaynağı izinliyse bağlantıyı kabul eder; değilse kapatır."""
    origin = websocket.headers.get("origin")
    if origin is not None and origin not in allowed_origins:
        await websocket.close(code=WS_POLICY_VIOLATION)
        return False
    await websocket.accept()
    return True


def create_sender(websocket: WebSocket) -> Sender:
    async def send(message: dict[str, Any]) -> None:
        if websocket.application_state != WebSocketState.CONNECTED:
            return
        try:
            await websocket.send_json(message)
        # OSError: uvicorn'un ClientDisconnected'ı ve ani TCP kopmaları (reset, broken pipe).
        except (WebSocketDisconnect, RuntimeError, OSError):
            logger.debug("İstemci kopmuş, mesaj gönderilemedi")

    return send


def guard_text_handler(handler: TextHandler, send: Sender) -> TextHandler:
    """Mesaj işlenirken beklenmeyen hata çıkarsa bağlantı düşmez; kullanıcıya bildirilir."""

    async def guarded(raw: str) -> None:
        try:
            await handler(raw)
        except Exception:
            logger.exception("İstemci mesajı işlenirken beklenmeyen hata: %.200s", raw)
            await send({"type": "error", "message": UNEXPECTED_ERROR_MESSAGE})

    return guarded


async def receive_frames(
    websocket: WebSocket, on_audio: AudioHandler, on_text: TextHandler
) -> None:
    """İstemci kopana kadar çerçeveleri okur; ses çerçevesi önek + PCM'dir."""
    while True:
        frame = await websocket.receive()
        if frame["type"] == "websocket.disconnect":
            return
        audio = frame.get("bytes")
        if audio:
            if len(audio) > 1:
                await on_audio(audio[0], audio[1:])
        elif frame.get("text"):
            await on_text(frame["text"])
