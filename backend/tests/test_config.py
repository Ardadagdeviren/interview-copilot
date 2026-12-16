from app.config import BACKEND_DIR, PROJECT_DIR, Settings, data_paths


def test_env_file_wins_over_ambient_environment_variables(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("ANTHROPIC_API_KEY=from-file\nANTHROPIC_BASE_URL=http://127.0.0.1:8317\n")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "from-shell")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://example.invalid")

    settings = Settings(_env_file=env_file)

    assert settings.anthropic_api_key == "from-file"
    assert settings.anthropic_base_url == "http://127.0.0.1:8317"


def test_defaults_apply_without_env_file(monkeypatch):
    monkeypatch.setenv("DEEPGRAM_API_KEY", "from-shell")

    settings = Settings(_env_file=None)

    assert settings.deepgram_api_key == ""
    assert settings.translate_model == "claude-haiku-5-5"


def test_answer_model_defaults_to_haiku_without_env_file():
    settings = Settings(_env_file=None)

    assert settings.answer_model == "claude-haiku-5-5"


def test_data_paths_use_project_layout_without_data_dir():
    env_file, db_path = data_paths(None)

    assert env_file == PROJECT_DIR / ".env"
    assert db_path == BACKEND_DIR / "data" / "copilot.db"


def test_data_paths_ignore_empty_data_dir():
    assert data_paths("") == data_paths(None)


def test_data_paths_move_env_and_db_into_data_dir(tmp_path):
    env_file, db_path = data_paths(str(tmp_path))

    assert env_file == tmp_path / ".env"
    assert db_path == tmp_path / "copilot.db"
