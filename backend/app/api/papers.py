from typing import Annotated

from fastapi import APIRouter, Path
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.auth.dependencies import CurrentUser
from app.auth.security import MAX_SQLITE_ID
from app.core.errors import AppError, ErrorResponse
from app.db.models import Paper
from app.db.session import DatabaseSession

router = APIRouter(prefix="/papers", tags=["papers"])


class PaperResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    doi: str | None
    publication_year: int | None


@router.get(
    "/{paper_id}",
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def get_paper(
    paper_id: Annotated[int, Path(ge=1, le=MAX_SQLITE_ID)],
    user: CurrentUser,
    session: DatabaseSession,
) -> PaperResponse:
    paper = session.scalar(select(Paper).where(Paper.id == paper_id, Paper.user_id == user.id))
    if paper is None:
        raise AppError(404, "paper_not_found", "Paper not found.")
    return PaperResponse.model_validate(paper)
