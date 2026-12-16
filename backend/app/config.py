"""Uygulama ayarları (proje kök klasöründeki .env dosyasından okunur)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_DIR / ".env", extra="ignore", frozen=True
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Yalnızca .env okunur. Terminalde tanımlı ANTHROPIC_API_KEY gibi ortam
        # değişkenleri (başka araçlara ait olabilir) bu ayarları ezmemeli.
        return (init_settings, dotenv_settings)

    deepgram_api_key: str = ""
    deepgram_model: str = "nova-3"
    interview_language: str = "en"

    anthropic_base_url: str = "http://127.0.0.1:8317"
    anthropic_api_key: str = ""
    translate_model: str = "claude-haiku-5-5"
    answer_model: str = "claude-opus-5-5"
    answer_effort: str = "low"

    db_path: Path = BACKEND_DIR / "data" / "copilot.db"
    allowed_origins: tuple[str, ...] = (
        "file://",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
