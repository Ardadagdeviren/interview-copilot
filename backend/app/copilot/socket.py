"""Copilot WebSocket ucu: /ws."""

import logging

from fastapi import APIRouter, WebSocket
from pydantic import ValidationError

from app.copilot.protocol import (
    SOURCE_BY_PREFIX,
    GenerateAnswerMessage,
    SetAutoAnswerMessage,
    SetNaturalSpeechMessage,
    SetProfileMessage,
    SourceLostMessage,
    StartMessage,
    StopMessage,
    client_message_adapter,
)
from app.copilot.session import CopilotSession
from app.realtime.socket import (
    Sender,
    accept_if_allowed,
    create_sender,
    guard_text_handler,
    receive_frames,
)

logger = logging.getLogger(__name__)

router = APIRouter()


async def _dispatch(session: CopilotSession, raw: str) -> None:
    try:
        message = client_message_adapter.validate_json(raw)
    except ValidationError:
        logger.warning("Geçersiz istemci mesajı: %.200s", raw)
        return
    match message:
        case StartMessage():
            is_interviewer = message.role == "interviewer"
            await session.start(
                message.profile_id,
                message.mode,
                message.auto_answer,
                message.natural_speech,
                None if is_interviewer else message.partner_profile_id,
                message.interviewer_id if is_interviewer else None,
            )
        case StopMessage():
            await session.stop()
        case GenerateAnswerMessage():
            await session.generate_answer()
        case SetProfileMessage():
            await session.set_profile(message.profile_id)
        case SetAutoAnswerMessage():
            session.set_auto_answer(message.enabled)
        case SetNaturalSpeechMessage():
            session.set_natural_speech(message.enabled)
        case SourceLostMessage():
            await session.handle_source_lost(message.source)


def _create_session(websocket: WebSocket, send: Sender) -> CopilotSession:
    state = websocket.app.state
    return CopilotSession(
        send,
        state.stt_factory,
        state.llm,
        state.profiles,
        state.user_settings,
        feed=state.feed,
        interviewers=state.interviewers,
    )


@router.websocket("/ws")
async def copilot_socket(websocket: WebSocket) -> None:
    if not await accept_if_allowed(websocket, websocket.app.state.settings.allowed_origins):
        return
    send = create_sender(websocket)
    session = _create_session(websocket, send)

    async def on_audio(prefix: int, pcm: bytes) -> None:
        source = SOURCE_BY_PREFIX.get(prefix)
        if source is not None:
            await session.handle_audio(source, pcm)

    async def on_text(raw: str) -> None:
        await _dispatch(session, raw)

    try:
        await receive_frames(websocket, on_audio, guard_text_handler(on_text, send))
    finally:
        await session.stop(notify=False)
