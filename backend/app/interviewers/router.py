"""Mülakatçı profili REST uçları."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api import ok
from app.interviewers.models import InterviewerInput
from app.interviewers.repository import InterviewerRepository

router = APIRouter(prefix="/api/interviewers", tags=["interviewers"])

NOT_FOUND_MESSAGE = "Mülakatçı bulunamadı"


def get_repository(request: Request) -> InterviewerRepository:
    return request.app.state.interviewers


@router.get("")
def list_interviewers(repo: InterviewerRepository = Depends(get_repository)) -> dict[str, Any]:
    return ok([interviewer.model_dump() for interviewer in repo.find_all()])


@router.post("", status_code=201)
def create_interviewer(
    data: InterviewerInput, repo: InterviewerRepository = Depends(get_repository)
) -> dict[str, Any]:
    return ok(repo.create(data).model_dump())


@router.get("/{interviewer_id}")
def get_interviewer(
    interviewer_id: int, repo: InterviewerRepository = Depends(get_repository)
) -> dict[str, Any]:
    interviewer = repo.find_by_id(interviewer_id)
    if interviewer is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND_MESSAGE)
    return ok(interviewer.model_dump())


@router.put("/{interviewer_id}")
def update_interviewer(
    interviewer_id: int,
    data: InterviewerInput,
    repo: InterviewerRepository = Depends(get_repository),
) -> dict[str, Any]:
    interviewer = repo.update(interviewer_id, data)
    if interviewer is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND_MESSAGE)
    return ok(interviewer.model_dump())


@router.delete("/{interviewer_id}")
def delete_interviewer(
    interviewer_id: int, repo: InterviewerRepository = Depends(get_repository)
) -> dict[str, Any]:
    if not repo.delete(interviewer_id):
        raise HTTPException(status_code=404, detail=NOT_FOUND_MESSAGE)
    return ok(None)


@router.post("/{interviewer_id}/duplicate", status_code=201)
def duplicate_interviewer(
    interviewer_id: int, repo: InterviewerRepository = Depends(get_repository)
) -> dict[str, Any]:
    interviewer = repo.duplicate(interviewer_id)
    if interviewer is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND_MESSAGE)
    return ok(interviewer.model_dump())
