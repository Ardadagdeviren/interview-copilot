"""Profilleri, mülakatçıları ve ayarları JSON dosyasına aktarır / dosyadan geri yükler.

Veritabanı repoya girmez; başka bir bilgisayara taşımak için:
    uv run python -m app.seed export ../seed/copilot-seed.json
    uv run python -m app.seed import ../seed/copilot-seed.json
İçe aktarma aynı adlı kayıtları atlar, yani iki kez çalıştırmak güvenlidir.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.config import BACKEND_DIR
from app.db.database import connect, init_db
from app.interviewers.models import InterviewerInput
from app.interviewers.repository import InterviewerRepository
from app.profiles.models import ProfileInput
from app.profiles.repository import ProfileRepository
from app.settings.models import UserSettings
from app.settings.repository import SettingsRepository

DEFAULT_DB_PATH = BACKEND_DIR / "data" / "copilot.db"
SEED_VERSION = 1


class SeedError(Exception):
    """Dosya okunamadı ya da içeriği geçersiz."""


def _read_settings(db_path: Path) -> dict[str, str]:
    with connect(db_path) as connection:
        rows = connection.execute("SELECT key, value FROM settings").fetchall()
    return {row["key"]: row["value"] for row in rows if row["key"] in UserSettings.model_fields}


def export_seed(db_path: Path) -> dict[str, Any]:
    # Oluşturulma sırası korunur; içe aktarınca da aynı sırayla eklenir.
    profiles = sorted(ProfileRepository(db_path).find_all(), key=lambda item: item.id)
    interviewers = sorted(InterviewerRepository(db_path).find_all(), key=lambda item: item.id)
    return {
        "version": SEED_VERSION,
        "profiles": [
            profile.model_dump(include=set(ProfileInput.model_fields)) for profile in profiles
        ],
        "interviewers": [
            item.model_dump(include=set(InterviewerInput.model_fields)) for item in interviewers
        ],
        "settings": _read_settings(db_path),
    }


def _validated(seed: dict[str, Any]) -> tuple[list[ProfileInput], list[InterviewerInput], UserSettings | None]:
    """Hiçbir şey yazılmadan önce dosyanın tamamı doğrulanır."""
    profiles = seed.get("profiles", [])
    interviewers = seed.get("interviewers", [])
    if not isinstance(profiles, list) or not isinstance(interviewers, list):
        raise SeedError("profiles ve interviewers birer liste olmalı")
    try:
        profile_inputs = [ProfileInput(**item) for item in profiles]
        interviewer_inputs = [InterviewerInput(**item) for item in interviewers]
        settings_data = seed.get("settings") or {}
        settings = UserSettings(**settings_data) if settings_data else None
    except (TypeError, ValidationError) as error:
        raise SeedError(f"Dosyada geçersiz kayıt var: {error}") from error
    return profile_inputs, interviewer_inputs, settings


def import_seed(db_path: Path, seed: dict[str, Any]) -> dict[str, Any]:
    """Aynı adlı profil/mülakatçı varsa atlanır; ayarlar dosyadakiyle değiştirilir."""
    profile_inputs, interviewer_inputs, settings = _validated(seed)
    init_db(db_path)
    profile_repo = ProfileRepository(db_path)
    interviewer_repo = InterviewerRepository(db_path)
    existing_profiles = {profile.name for profile in profile_repo.find_all()}
    existing_interviewers = {item.name for item in interviewer_repo.find_all()}
    new_profiles = [item for item in profile_inputs if item.name not in existing_profiles]
    new_interviewers = [item for item in interviewer_inputs if item.name not in existing_interviewers]
    for profile in new_profiles:
        profile_repo.create(profile)
    for interviewer in new_interviewers:
        interviewer_repo.create(interviewer)
    if settings is not None:
        SettingsRepository(db_path, settings).update(settings)
    skipped = len(profile_inputs) + len(interviewer_inputs) - len(new_profiles) - len(new_interviewers)
    return {
        "profiles": len(new_profiles),
        "interviewers": len(new_interviewers),
        "skipped": skipped,
        "settings": settings is not None,
    }


def _load(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise SeedError(f"Dosya bulunamadı: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise SeedError(f"JSON okunamadı: {error}") from error
    if not isinstance(data, dict):
        raise SeedError("Dosyanın kökü bir JSON nesnesi olmalı")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["export", "import"])
    parser.add_argument("file", type=Path)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            seed = export_seed(args.db)
            args.file.parent.mkdir(parents=True, exist_ok=True)
            args.file.write_text(json.dumps(seed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"{len(seed['profiles'])} profil, {len(seed['interviewers'])} mülakatçı -> {args.file}")
            return 0
        args.db.parent.mkdir(parents=True, exist_ok=True)
        summary = import_seed(args.db, _load(args.file))
    except SeedError as error:
        print(f"Hata: {error}", file=sys.stderr)
        return 1
    print(
        f"{summary['profiles']} profil ve {summary['interviewers']} mülakatçı eklendi,"
        f" {summary['skipped']} kayıt zaten vardı. Ayarlar: {'yüklendi' if summary['settings'] else 'yok'}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
