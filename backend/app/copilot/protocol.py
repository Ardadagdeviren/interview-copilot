"""WebSocket mesaj sözleşmesi (istemci -> sunucu)."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

SOURCE_MIC = "mic"
SOURCE_SYSTEM = "system"
# İkili ses çerçevesinin ilk baytı kaynağı belirtir.
SOURCE_BY_PREFIX = {0: SOURCE_MIC, 1: SOURCE_SYSTEM}

Source = Literal["mic", "system"]
Mode = Literal["dual", "mic", "system"]
# candidate: kullanıcı adaydır, cevap önerisi alır.
# interviewer: kullanıcı mülakatçıdır, okuyacağı cümleyi alır.
SessionRole = Literal["candidate", "interviewer"]
MODE_SOURCES: dict[str, tuple[str, ...]] = {
    "dual": (SOURCE_MIC, SOURCE_SYSTEM),
    "mic": (SOURCE_MIC,),
    "system": (SOURCE_SYSTEM,),
}


class _Message(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class StartMessage(_Message):
    type: Literal["start"]
    role: SessionRole = "candidate"
    # Adaysan kendi profilin; mülakatçıysan adayın CV'si (isteğe bağlı).
    profile_id: int | None = None
    interviewer_id: int | None = None
    mode: Mode
    auto_answer: bool = False
    natural_speech: bool = False
    partner_profile_id: int | None = None

    @model_validator(mode="after")
    def role_has_its_profile(self) -> "StartMessage":
        if self.role == "candidate" and self.profile_id is None:
            raise ValueError("Aday rolü için profil gerekli")
        if self.role == "interviewer" and self.interviewer_id is None:
            raise ValueError("Mülakatçı rolü için mülakatçı profili gerekli")
        return self


class StopMessage(_Message):
    type: Literal["stop"]


class GenerateAnswerMessage(_Message):
    type: Literal["generate_answer"]


class SetProfileMessage(_Message):
    type: Literal["set_profile"]
    profile_id: int


class SetAutoAnswerMessage(_Message):
    type: Literal["set_auto_answer"]
    enabled: bool


class SetNaturalSpeechMessage(_Message):
    type: Literal["set_natural_speech"]
    enabled: bool


class SourceLostMessage(_Message):
    type: Literal["source_lost"]
    source: Source


ClientMessage = Annotated[
    StartMessage
    | StopMessage
    | GenerateAnswerMessage
    | SetProfileMessage
    | SetAutoAnswerMessage
    | SetNaturalSpeechMessage
    | SourceLostMessage,
    Field(discriminator="type"),
]
client_message_adapter: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)
