"""FastAPI uygulaması: REST uçları ile Copilot ve deneme mülakatı WebSocket'leri."""

from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.copilot.socket import router as copilot_router
from app.db.database import init_db
from app.interviewers.feed import InterviewerFeed
from app.interviewers.repository import InterviewerRepository
from app.interviewers.router import router as interviewers_router
from app.llm.service import LlmService, create_client
from app.practice.socket import router as practice_router
from app.profiles.repository import ProfileRepository
from app.profiles.router import router as profiles_router
from app.settings.models import UserSettings
from app.settings.repository import SettingsRepository
from app.settings.router import router as settings_router
from app.stt.base import SttFactory
from app.stt.deepgram import create_deepgram_factory
from app.tts.base import AudioPlayer, TextToSpeech
from app.tts.deepgram import DeepgramTts
from app.tts.player import AfplayPlayer

# Masaüstü uygulaması, porttaki sunucunun gerçekten bu backend olduğunu bu adla anlar.
SERVICE_NAME = "interview-copilot"


def create_app(
    settings: Settings | None = None,
    stt_factory: SttFactory | None = None,
    llm: LlmService | None = None,
    tts: TextToSpeech | None = None,
    player: AudioPlayer | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    init_db(settings.db_path)

    app = FastAPI(title="Interview Copilot")
    app.state.settings = settings
    app.state.profiles = ProfileRepository(settings.db_path)
    app.state.interviewers = InterviewerRepository(settings.db_path)
    app.state.user_settings = SettingsRepository(
        settings.db_path,
        UserSettings(
            answer_model=settings.answer_model, translate_model=settings.translate_model
        ),
    )
    app.state.stt_factory = stt_factory or create_deepgram_factory(settings)
    app.state.llm = llm or LlmService(create_client(settings), settings)
    app.state.tts = tts or DeepgramTts(settings)
    app.state.player = player or AfplayPlayer()
    app.state.feed = InterviewerFeed()

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.include_router(profiles_router)
    app.include_router(settings_router)
    app.include_router(interviewers_router)
    app.include_router(copilot_router)
    app.include_router(practice_router)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, error: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            content={"success": False, "data": None, "error": error.detail},
        )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "success": True,
            "data": {
                "service": SERVICE_NAME,
                "stt_configured": bool(settings.deepgram_api_key),
                "llm_configured": bool(settings.anthropic_api_key),
            },
            "error": None,
        }

    return app
