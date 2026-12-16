"""Deneme mülakatı WebSocket ucu: /ws/practice."""

import logging

from fastapi import APIRouter, WebSocket
from pydantic import ValidationError

from app.practice.protocol import (
    MIC_PREFIX,
    DoneSpeakingMessage,
    PracticeSourceLostMessage,
    PracticeStartMessage,
    PracticeStopMessage,
    RequestFeedbackMessage,
    practice_message_adapter,
)
from app.practice.session import PracticeSession
from app.realtime.socket import accept_if_allowed, create_sender, receive_frames

logger = logging.getLogger(__name__)

router = APIRouter()


async def _dispatch(session: PracticeSession, raw: str) -> None:
    try:
        message = practice_message_adapter.validate_json(raw)
    except ValidationError:
        logger.warning("Geçersiz deneme mülakatı mesajı: %.200s", raw)
        return
    match message:
        case PracticeStartMessage():
            await session.start(message.interviewer_id, message.candidate_profile_id)
        case PracticeStopMessage():
            await session.stop()
        case DoneSpeakingMessage():
            await session.done_speaking()
        case PracticeSourceLostMessage():
            await session.handle_source_lost()
        case RequestFeedbackMessage():
            await session.request_feedback()


def _create_session(websocket: WebSocket) -> PracticeSession:
    state = websocket.app.state
    return PracticeSession(
        create_sender(websocket),
        state.stt_factory,
        state.llm,
        state.tts,
        state.player,
        state.interviewers,
        state.profiles,
        state.user_settings,
        feed=state.feed,
    )


@router.websocket("/ws/practice")
async def practice_socket(websocket: WebSocket) -> None:
    if not await accept_if_allowed(websocket, websocket.app.state.settings.allowed_origins):
        return
    session = _create_session(websocket)

    async def on_audio(prefix: int, pcm: bytes) -> None:
        if prefix == MIC_PREFIX:
            await session.handle_audio(pcm)

    async def on_text(raw: str) -> None:
        await _dispatch(session, raw)

    try:
        await receive_frames(websocket, on_audio, on_text)
    finally:
        await session.close()
