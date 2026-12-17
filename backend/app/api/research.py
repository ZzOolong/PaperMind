from fastapi import APIRouter, Response
from sqlalchemy import select

from app.auth.dependencies import CurrentUser, RequestSettings
from app.core.errors import AppError
from app.db.session import DatabaseSession
from app.library.schemas import ResourceId
from app.research.compare import create_comparison, latest_analyses, owned_papers
from app.research.exports import attachment, bibtex, comparison_markdown, notes_markdown
from app.research.models import Comparison
from app.research.notes import note_list, owned_note, save_note
from app.research.schemas import (
    ComparisonHistoryItem,
    ComparisonRecord,
    ComparisonRequest,
    NoteCreate,
    NoteInput,
    NoteResponse,
    PaperSelection,
)

router = APIRouter(tags=["research"])


def owned_comparison(db, user_id: int, comparison_id: int) -> ComparisonRecord:
    record = db.scalar(
        select(Comparison).where(Comparison.user_id == user_id, Comparison.id == comparison_id)
    )
    if not record:
        raise AppError(404, "comparison_not_found", "Comparison not found.")
    return ComparisonRecord.model_validate(record)


@router.post("/comparisons/check")
def check_comparison(
    payload: ComparisonRequest, user: CurrentUser, db: DatabaseSession
) -> dict[str, list[int]]:
    available = latest_analyses(db, user.id, payload.paper_ids)
    return {"missing_paper_ids": [key for key in payload.paper_ids if key not in available]}


@router.post("/comparisons", status_code=201)
def compare(
    payload: ComparisonRequest, user: CurrentUser, db: DatabaseSession, settings: RequestSettings
) -> ComparisonRecord:
    record = create_comparison(db, settings, user.id, payload.paper_ids)
    return ComparisonRecord.model_validate(record)


@router.get("/comparisons")
def comparison_history(
    user: CurrentUser, db: DatabaseSession, before_id: ResourceId | None = None
) -> list[ComparisonHistoryItem]:
    query = select(Comparison).where(Comparison.user_id == user.id)
    if before_id is not None:
        query = query.where(Comparison.id < before_id)
    return [
        ComparisonHistoryItem(
            id=item.id,
            created_at=item.created_at,
            titles=[paper["title"] for paper in item.result["papers"]],
        )
        for item in db.scalars(query.order_by(Comparison.id.desc()).limit(30))
    ]


@router.get("/comparisons/{comparison_id}")
def comparison_detail(
    comparison_id: ResourceId, user: CurrentUser, db: DatabaseSession
) -> ComparisonRecord:
    return owned_comparison(db, user.id, comparison_id)


@router.get("/comparisons/{comparison_id}/export")
def export_comparison(
    comparison_id: ResourceId, user: CurrentUser, db: DatabaseSession
) -> Response:
    record = owned_comparison(db, user.id, comparison_id)
    return attachment(comparison_markdown(record), f"comparison-{comparison_id}.md")


@router.get("/notes")
def list_notes(
    user: CurrentUser,
    db: DatabaseSession,
    paper_id: ResourceId | None = None,
    favorite: bool | None = None,
    tag_id: ResourceId | None = None,
    before_id: ResourceId | None = None,
) -> list[NoteResponse]:
    return note_list(
        db,
        user.id,
        paper_id=paper_id,
        favorite=favorite,
        tag_id=tag_id,
        before_id=before_id,
        limit=30,
    )


@router.get("/notes/export")
def export_notes(
    user: CurrentUser,
    db: DatabaseSession,
    paper_id: ResourceId | None = None,
    favorite: bool | None = None,
    tag_id: ResourceId | None = None,
) -> Response:
    notes = note_list(db, user.id, paper_id=paper_id, favorite=favorite, tag_id=tag_id)
    return attachment(notes_markdown(notes), "reading-notes.md")


@router.post("/notes", status_code=201)
def create_note(payload: NoteCreate, user: CurrentUser, db: DatabaseSession) -> NoteResponse:
    note = save_note(db, user.id, payload.paper_id, payload)
    return note_list(db, user.id, note_id=note.id)[0]


@router.get("/notes/{note_id}")
def get_note(note_id: ResourceId, user: CurrentUser, db: DatabaseSession) -> NoteResponse:
    note = owned_note(db, user.id, note_id)
    return note_list(db, user.id, note_id=note.id)[0]


@router.put("/notes/{note_id}")
def update_note(
    note_id: ResourceId, payload: NoteInput, user: CurrentUser, db: DatabaseSession
) -> NoteResponse:
    note = owned_note(db, user.id, note_id)
    save_note(db, user.id, note.paper_id, payload, note)
    return note_list(db, user.id, note_id=note_id)[0]


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: ResourceId, user: CurrentUser, db: DatabaseSession) -> Response:
    db.delete(owned_note(db, user.id, note_id))
    db.commit()
    return Response(status_code=204)


@router.post("/exports/bibtex")
def export_bibtex(payload: PaperSelection, user: CurrentUser, db: DatabaseSession) -> Response:
    return attachment(
        bibtex(owned_papers(db, user.id, payload.paper_ids)),
        "references.bib",
        "application/x-bibtex; charset=utf-8",
    )
