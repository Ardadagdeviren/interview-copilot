import json

import pytest

from app.db.database import init_db
from app.interviewers.models import InterviewerInput
from app.interviewers.repository import InterviewerRepository
from app.profiles.models import ProfileInput
from app.profiles.repository import ProfileRepository
from app.seed import SeedError, export_seed, import_seed, main
from app.settings.models import UserSettings
from app.settings.repository import SettingsRepository

DEFAULTS = UserSettings(answer_model="claude-opus-5-5", translate_model="claude-haiku-5-5")


@pytest.fixture
def source_db(tmp_path):
    db_path = tmp_path / "source.db"
    init_db(db_path)
    ProfileRepository(db_path).create(ProfileInput(name="Alex - Park", cv="Didim"))
    ProfileRepository(db_path).create(ProfileInput(name="Mehmet Özgür - Park", cv="Sinop"))
    InterviewerRepository(db_path).create(InterviewerInput(name="Mike", question_count=15))
    SettingsRepository(db_path, DEFAULTS).update(
        UserSettings(
            answer_model="claude-haiku-5-5",
            translate_model="claude-haiku-5-5",
            answer_level="easy",
            natural_speech_level="light",
        )
    )
    return db_path


@pytest.fixture
def empty_db(tmp_path):
    db_path = tmp_path / "target.db"
    init_db(db_path)
    return db_path


def test_export_contains_profiles_interviewers_and_settings(source_db):
    seed = export_seed(source_db)

    assert [p["name"] for p in seed["profiles"]] == ["Alex - Park", "Mehmet Özgür - Park"]
    assert seed["profiles"][1]["cv"] == "Sinop"
    assert "id" not in seed["profiles"][0]
    assert seed["interviewers"][0]["name"] == "Mike"
    assert seed["interviewers"][0]["question_count"] == 15
    assert seed["settings"]["answer_level"] == "easy"


def test_import_into_empty_database_copies_everything(source_db, empty_db):
    summary = import_seed(empty_db, export_seed(source_db))

    assert summary == {"profiles": 2, "interviewers": 1, "skipped": 0, "settings": True}
    assert {p.name for p in ProfileRepository(empty_db).find_all()} == {
        "Alex - Park",
        "Mehmet Özgür - Park",
    }
    assert InterviewerRepository(empty_db).find_all()[0].question_count == 15
    assert SettingsRepository(empty_db, DEFAULTS).get().answer_level == "easy"


def test_import_twice_skips_existing_names(source_db, empty_db):
    seed = export_seed(source_db)
    import_seed(empty_db, seed)

    summary = import_seed(empty_db, seed)

    assert summary == {"profiles": 0, "interviewers": 0, "skipped": 3, "settings": True}
    assert len(ProfileRepository(empty_db).find_all()) == 2


def test_import_rejects_invalid_seed(empty_db):
    with pytest.raises(SeedError):
        import_seed(empty_db, {"profiles": [{"cv": "no name"}]})
    with pytest.raises(SeedError):
        import_seed(empty_db, {"profiles": "not a list"})
    assert ProfileRepository(empty_db).find_all() == []


def test_cli_round_trip_through_file(source_db, tmp_path, capsys):
    seed_file = tmp_path / "seed.json"
    target = tmp_path / "fresh" / "copilot.db"

    assert main(["export", str(seed_file), "--db", str(source_db)]) == 0
    assert main(["import", str(seed_file), "--db", str(target)]) == 0

    assert json.loads(seed_file.read_text(encoding="utf-8"))["profiles"][0]["name"] == "Alex - Park"
    assert len(ProfileRepository(target).find_all()) == 2
    assert "2 profil" in capsys.readouterr().out


def test_cli_reports_missing_file(tmp_path, capsys):
    assert main(["import", str(tmp_path / "missing.json"), "--db", str(tmp_path / "x.db")]) == 1
    assert "bulunamadı" in capsys.readouterr().err
