"""Kullanıcı ayarları deposu (SQLite anahtar-değer tablosu)."""

import logging
from pathlib import Path

from pydantic import ValidationError

from app.db.database import connect
from app.settings.models import UserSettings

logger = logging.getLogger(__name__)


class SettingsRepository:
    def __init__(self, db_path: Path, defaults: UserSettings) -> None:
        self._db_path = db_path
        self._defaults = defaults

    def get(self) -> UserSettings:
        with connect(self._db_path) as connection:
            rows = connection.execute("SELECT key, value FROM settings").fetchall()
        stored = {
            row["key"]: row["value"] for row in rows if row["key"] in UserSettings.model_fields
        }
        try:
            return UserSettings(**{**self._defaults.model_dump(), **stored})
        except ValidationError:
            logger.warning("Kayıtlı ayarlar geçersiz, varsayılanlar kullanılıyor")
            return self._defaults

    def update(self, settings: UserSettings) -> UserSettings:
        with connect(self._db_path) as connection:
            connection.executemany(
                "INSERT INTO settings (key, value) VALUES (?, ?)"
                " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                list(settings.model_dump().items()),
            )
        return settings
