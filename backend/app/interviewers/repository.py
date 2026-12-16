"""Mülakatçı profili deposu (SQLite)."""

import sqlite3
from pathlib import Path

from app.db.database import connect
from app.interviewers.models import MAX_NAME_LENGTH, Interviewer, InterviewerInput

COPY_SUFFIX = " (kopya)"
_FIELDS = tuple(InterviewerInput.model_fields)
_COLUMNS = ", ".join(_FIELDS)
_PLACEHOLDERS = ", ".join("?" for _ in _FIELDS)
_ASSIGNMENTS = ", ".join(f"{field} = ?" for field in _FIELDS)


def _to_interviewer(row: sqlite3.Row) -> Interviewer:
    return Interviewer(**dict(row))


def _values(data: InterviewerInput) -> tuple[object, ...]:
    return tuple(getattr(data, field) for field in _FIELDS)


class InterviewerRepository:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path

    def find_all(self) -> list[Interviewer]:
        with connect(self._db_path) as connection:
            rows = connection.execute(
                "SELECT * FROM interviewers ORDER BY updated_at DESC, id DESC"
            ).fetchall()
        return [_to_interviewer(row) for row in rows]

    def find_by_id(self, interviewer_id: int) -> Interviewer | None:
        with connect(self._db_path) as connection:
            row = connection.execute(
                "SELECT * FROM interviewers WHERE id = ?", (interviewer_id,)
            ).fetchone()
        return _to_interviewer(row) if row else None

    def create(self, data: InterviewerInput) -> Interviewer:
        with connect(self._db_path) as connection:
            cursor = connection.execute(
                f"INSERT INTO interviewers ({_COLUMNS}) VALUES ({_PLACEHOLDERS})",
                _values(data),
            )
            row = connection.execute(
                "SELECT * FROM interviewers WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _to_interviewer(row)

    def update(self, interviewer_id: int, data: InterviewerInput) -> Interviewer | None:
        with connect(self._db_path) as connection:
            cursor = connection.execute(
                f"UPDATE interviewers SET {_ASSIGNMENTS}, updated_at = datetime('now')"
                " WHERE id = ?",
                (*_values(data), interviewer_id),
            )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                "SELECT * FROM interviewers WHERE id = ?", (interviewer_id,)
            ).fetchone()
        return _to_interviewer(row)

    def delete(self, interviewer_id: int) -> bool:
        with connect(self._db_path) as connection:
            cursor = connection.execute(
                "DELETE FROM interviewers WHERE id = ?", (interviewer_id,)
            )
        return cursor.rowcount > 0

    def duplicate(self, interviewer_id: int) -> Interviewer | None:
        original = self.find_by_id(interviewer_id)
        if original is None:
            return None
        base_name = original.name[: MAX_NAME_LENGTH - len(COPY_SUFFIX)]
        copy = InterviewerInput(
            **{**original.model_dump(include=set(_FIELDS)), "name": base_name + COPY_SUFFIX}
        )
        return self.create(copy)
