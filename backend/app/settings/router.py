"""Ayar ve model listesi REST uçları."""

from typing import Any

from fastapi import APIRouter, Request

from app.api import ok
from app.settings.models import UserSettings

router = APIRouter(prefix="/api", tags=["settings"])


@router.get("/settings")
def get_settings(request: Request) -> dict[str, Any]:
    return ok(request.app.state.user_settings.get().model_dump())


@router.put("/settings")
def update_settings(data: UserSettings, request: Request) -> dict[str, Any]:
    return ok(request.app.state.user_settings.update(data).model_dump())


@router.get("/models")
async def list_models(request: Request) -> dict[str, Any]:
    """Proxy'nin sunduğu modeller; alınamazsa boş liste döner."""
    return ok(await request.app.state.llm.list_models())
