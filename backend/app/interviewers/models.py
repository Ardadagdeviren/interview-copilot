"""Deneme mülakatçısı profil modelleri (aday profillerinden ayrı)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_NAME_LENGTH = 200
MAX_SHORT_LENGTH = 200
MAX_FIELD_LENGTH = 100_000
MIN_QUESTIONS = 3
MAX_QUESTIONS = 20
DEFAULT_QUESTIONS = 8

InterviewStyle = Literal["friendly", "formal", "challenging"]
# Deepgram Aura-2 İngilizce sesleri.
Voice = Literal[
    "aura-2-thalia-en",
    "aura-2-andromeda-en",
    "aura-2-apollo-en",
    "aura-2-arcas-en",
]
DEFAULT_VOICE: Voice = "aura-2-thalia-en"


class InterviewerInput(BaseModel):
    model_config = ConfigDict(frozen=True, str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
    title: str = Field(default="", max_length=MAX_SHORT_LENGTH)
    company: str = Field(default="", max_length=MAX_SHORT_LENGTH)
    position: str = Field(default="", max_length=MAX_SHORT_LENGTH)
    company_info: str = Field(default="", max_length=MAX_FIELD_LENGTH)
    job_posting: str = Field(default="", max_length=MAX_FIELD_LENGTH)
    notes: str = Field(default="", max_length=MAX_FIELD_LENGTH)
    style: InterviewStyle = "friendly"
    question_count: int = Field(default=DEFAULT_QUESTIONS, ge=MIN_QUESTIONS, le=MAX_QUESTIONS)
    voice: Voice = DEFAULT_VOICE

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Mülakatçı adı boş olamaz")
        return value


class Interviewer(InterviewerInput):
    model_config = ConfigDict(frozen=True, extra="ignore")

    id: int
    created_at: str
    updated_at: str
