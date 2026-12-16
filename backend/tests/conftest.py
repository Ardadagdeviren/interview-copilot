import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db.database import init_db
from app.main import create_app
from app.profiles.models import ProfileInput
from app.profiles.repository import ProfileRepository
from app.settings.models import UserSettings
from app.settings.repository import SettingsRepository
from tests.fakes import FakeInterviewerLlm, FakePlayer, FakeSttFactory, FakeTts


@pytest.fixture
def settings(tmp_path) -> Settings:
    # TestClient WebSocket isteklerini her zaman "testserver" adresine yollar.
    return Settings(
        _env_file=None,
        db_path=tmp_path / "test.db",
        allowed_hosts=("127.0.0.1", "localhost", "testserver"),
    )


@pytest.fixture
def repo(settings) -> ProfileRepository:
    init_db(settings.db_path)
    return ProfileRepository(settings.db_path)


@pytest.fixture
def user_settings(settings, repo) -> SettingsRepository:
    defaults = UserSettings(answer_model="claude-opus-5-5", translate_model="claude-haiku-5-5")
    return SettingsRepository(settings.db_path, defaults)


@pytest.fixture
def profile(repo):
    return repo.create(ProfileInput(name="Backend - X", cv="5 yıl Python"))


@pytest.fixture
def stt_factory() -> FakeSttFactory:
    return FakeSttFactory()


@pytest.fixture
def llm() -> FakeInterviewerLlm:
    return FakeInterviewerLlm()


@pytest.fixture
def tts() -> FakeTts:
    return FakeTts()


@pytest.fixture
def player() -> FakePlayer:
    return FakePlayer()


@pytest.fixture
def client(settings, stt_factory, llm, tts, player):
    app = create_app(settings, stt_factory, llm, tts, player)
    with TestClient(app) as test_client:
        yield test_client
