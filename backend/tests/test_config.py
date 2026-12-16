from app.config import Settings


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
