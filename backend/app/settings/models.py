"""Kullanıcının arayüzden değiştirdiği ayarlar."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AnswerLevel = Literal["easy", "medium", "hard"]
NaturalSpeechLevel = Literal["light", "medium", "heavy"]
MODEL_ID_PATTERN = r"^[A-Za-z0-9._\-]+$"
MAX_MODEL_ID_LENGTH = 100


class UserSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    answer_model: str = Field(pattern=MODEL_ID_PATTERN, max_length=MAX_MODEL_ID_LENGTH)
    translate_model: str = Field(pattern=MODEL_ID_PATTERN, max_length=MAX_MODEL_ID_LENGTH)
    answer_level: AnswerLevel = "medium"
    natural_speech_level: NaturalSpeechLevel = "medium"
