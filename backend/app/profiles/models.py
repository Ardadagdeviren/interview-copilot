"""Profil veri modelleri."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_NAME_LENGTH = 200
MAX_FIELD_LENGTH = 10_000


class ProfileInput(BaseModel):
    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
    cv: str = Field(default="", max_length=MAX_FIELD_LENGTH)
    job_posting: str = Field(default="", max_length=MAX_FIELD_LENGTH)
    company_info: str = Field(default="", max_length=MAX_FIELD_LENGTH)
    projects: str = Field(default="", max_length=MAX_FIELD_LENGTH)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Profil adı boş olamaz")
        return value


class Profile(BaseModel):
    """Kayıtlı profil. Uzunluk sınırı yok: sınır düşmeden önce kaydedilmiş
    uzun metinler de okunabilsin; sınır yalnızca girişte (ProfileInput) uygulanır."""

    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    cv: str = ""
    job_posting: str = ""
    company_info: str = ""
    projects: str = ""
    created_at: str
    updated_at: str
