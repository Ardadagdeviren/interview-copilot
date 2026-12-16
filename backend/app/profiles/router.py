"""Profil REST uçları."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api import ok as _ok
from app.profiles.models import ProfileInput
from app.profiles.repository import ProfileRepository

router = APIRouter(prefix="/api/profiles", tags=["profiles"])

NOT_FOUND_MESSAGE = "Profil bulunamadı"


def get_repository(request: Request) -> ProfileRepository:
    return request.app.state.profiles


@router.get("")
def list_profiles(repo: ProfileRepository = Depends(get_repository)) -> dict[str, Any]:
    return _ok([profile.model_dump() for profile in repo.find_all()])


@router.post("", status_code=201)
def create_profile(
    data: ProfileInput, repo: ProfileRepository = Depends(get_repository)
) -> dict[str, Any]:
    return _ok(repo.create(data).model_dump())


@router.get("/{profile_id}")
def get_profile(
    profile_id: int, repo: ProfileRepository = Depends(get_repository)
) -> dict[str, Any]:
    profile = repo.find_by_id(profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND_MESSAGE)
    return _ok(profile.model_dump())


@router.put("/{profile_id}")
def update_profile(
    profile_id: int,
    data: ProfileInput,
    repo: ProfileRepository = Depends(get_repository),
) -> dict[str, Any]:
    profile = repo.update(profile_id, data)
    if profile is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND_MESSAGE)
    return _ok(profile.model_dump())


@router.delete("/{profile_id}")
def delete_profile(
    profile_id: int, repo: ProfileRepository = Depends(get_repository)
) -> dict[str, Any]:
    if not repo.delete(profile_id):
        raise HTTPException(status_code=404, detail=NOT_FOUND_MESSAGE)
    return _ok(None)


@router.post("/{profile_id}/duplicate", status_code=201)
def duplicate_profile(
    profile_id: int, repo: ProfileRepository = Depends(get_repository)
) -> dict[str, Any]:
    profile = repo.duplicate(profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND_MESSAGE)
    return _ok(profile.model_dump())
