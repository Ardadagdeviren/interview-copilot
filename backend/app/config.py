"""Uygulama ayarları (.env dosyasından okunur).

Geliştirmede .env proje kök klasöründedir. Paketlenmiş uygulamada masaüstü
tarafı COPILOT_DATA_DIR verir; .env ve veritabanı o klasörde tutulur.
"""

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent
DATA_DIR_ENV = "COPILOT_DATA_DIR"
RECOMMENDED_MODEL = "claude-haiku-5-5"


def data_paths(data_dir: str | None) -> tuple[Path, Path]:
    """(.env, veritabanı) yollarını döner; veri klasörü yoksa proje düzeni kullanılır."""
    if not data_dir:
        return PROJECT_DIR / ".env", BACKEND_DIR / "data" / "copilot.db"
    base = Path(data_dir)
    return base / ".env", base / "copilot.db"


ENV_FILE, DEFAULT_DB_PATH = data_paths(os.environ.get(DATA_DIR_ENV))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE, extra="ignore", frozen=True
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
    # Önerilen model; masaüstündeki RECOMMENDED_MODEL ile aynı olmalı
    # (desktop/src/renderer/src/settings/modelOptions.ts).
    translate_model: str = RECOMMENDED_MODEL
    answer_model: str = RECOMMENDED_MODEL
    answer_effort: str = "low"

    db_path: Path = DEFAULT_DB_PATH
    # Yalnızca bu Host başlıklarına cevap verilir; başka bir alan adını 127.0.0.1'e
    # yönlendiren site (DNS rebinding) profilleri okuyamaz.
    allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost")
    allowed_origins: tuple[str, ...] = (
        "file://",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
