"""Profil deposu (SQLite)."""

import sqlite3
from pathlib import Path

from app.db.database import connect
from app.profiles.models import MAX_NAME_LENGTH, Profile, ProfileInput

COPY_SUFFIX = " (kopya)"
_FIELDS = ("name", "cv", "job_posting", "company_info", "projects")


def _to_profile(row: sqlite3.Row) -> Profile:
    return Profile(**dict(row))


class ProfileRepository:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path

    def find_all(self) -> list[Profile]:
        with connect(self._db_path) as connection:
            rows = connection.execute(
                "SELECT * FROM profiles ORDER BY updated_at DESC, id DESC"
            ).fetchall()
        return [_to_profile(row) for row in rows]

    def find_by_id(self, profile_id: int) -> Profile | None:
        with connect(self._db_path) as connection:
            row = connection.execute(
                "SELECT * FROM profiles WHERE id = ?", (profile_id,)
            ).fetchone()
        return _to_profile(row) if row else None

    def create(self, data: ProfileInput) -> Profile:
        values = tuple(getattr(data, field) for field in _FIELDS)
        with connect(self._db_path) as connection:
            cursor = connection.execute(
                "INSERT INTO profiles (name, cv, job_posting, company_info, projects)"
                " VALUES (?, ?, ?, ?, ?)",
                values,
            )
            row = connection.execute(
                "SELECT * FROM profiles WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _to_profile(row)

    def update(self, profile_id: int, data: ProfileInput) -> Profile | None:
        values = tuple(getattr(data, field) for field in _FIELDS)
        with connect(self._db_path) as connection:
            cursor = connection.execute(
                "UPDATE profiles SET name = ?, cv = ?, job_posting = ?,"
                " company_info = ?, projects = ?, updated_at = datetime('now')"
                " WHERE id = ?",
                (*values, profile_id),
            )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                "SELECT * FROM profiles WHERE id = ?", (profile_id,)
            ).fetchone()
        return _to_profile(row)

    def delete(self, profile_id: int) -> bool:
        with connect(self._db_path) as connection:
            cursor = connection.execute(
                "DELETE FROM profiles WHERE id = ?", (profile_id,)
            )
        return cursor.rowcount > 0

    def duplicate(self, profile_id: int) -> Profile | None:
        original = self.find_by_id(profile_id)
        if original is None:
            return None
        base_name = original.name[: MAX_NAME_LENGTH - len(COPY_SUFFIX)]
        # Doğrulamasız kopya: sınırdan uzun eski bir profilin kopyası da çoğaltılabilsin.
        copy = ProfileInput.model_construct(
            **{**original.model_dump(include=set(_FIELDS)), "name": base_name + COPY_SUFFIX}
        )
        return self.create(copy)
