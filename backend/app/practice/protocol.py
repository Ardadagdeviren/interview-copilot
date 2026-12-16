"""Deneme mülakatı WebSocket mesaj sözleşmesi (istemci -> sunucu)."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

# İkili ses çerçevesinin ilk baytı; deneme mülakatı yalnızca mikrofonu dinler.
MIC_PREFIX = 0


class _Message(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PracticeStartMessage(_Message):
    type: Literal["practice_start"]
    interviewer_id: int
    candidate_profile_id: int | None = None


class PracticeStopMessage(_Message):
    type: Literal["practice_stop"]


class DoneSpeakingMessage(_Message):
    type: Literal["done_speaking"]


class PracticeSourceLostMessage(_Message):
    type: Literal["source_lost"]


class RequestFeedbackMessage(_Message):
    type: Literal["request_feedback"]


PracticeClientMessage = Annotated[
    PracticeStartMessage
    | PracticeStopMessage
    | DoneSpeakingMessage
    | PracticeSourceLostMessage
    | RequestFeedbackMessage,
    Field(discriminator="type"),
]
practice_message_adapter: TypeAdapter[PracticeClientMessage] = TypeAdapter(
    PracticeClientMessage
)
