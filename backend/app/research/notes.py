from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.models import Paper
from app.library.models import Tag
from app.library.schemas import NamedItem
from app.library.service import commit_library, owned_document, owned_paper

from .models import ReadingNote, ReadingNoteTag
from .schemas import NoteInput, NoteResponse


def owned_note(db: Session, user_id: int, note_id: int) -> ReadingNote:
    note = db.scalar(
        select(ReadingNote).where(ReadingNote.id == note_id, ReadingNote.user_id == user_id)
    )
    if note is None:
        raise AppError(404, "note_not_found", "Reading note not found.")
    return note


def save_note(
    db: Session, user_id: int, paper_id: int, payload: NoteInput, note: ReadingNote | None = None
) -> ReadingNote:
    owned_paper(db, user_id, paper_id)
    if payload.page_number is not None:
        document = owned_document(db, user_id, paper_id)
        if document.page_count is None or payload.page_number > document.page_count:
            raise AppError(422, "invalid_page", "Page is outside this PDF.")
    ids = set(payload.tag_ids)
    tags = set(db.scalars(select(Tag.id).where(Tag.user_id == user_id, Tag.id.in_(ids))))
    if tags != ids:
        raise AppError(404, "tag_not_found", "A selected tag is unavailable.")

    if note is None:
        note = ReadingNote(user_id=user_id, paper_id=paper_id)
        db.add(note)
    for field in ("title", "content", "page_number", "favorite"):
        setattr(note, field, getattr(payload, field))
    db.flush()
    db.execute(
        delete(ReadingNoteTag).where(
            ReadingNoteTag.user_id == user_id, ReadingNoteTag.note_id == note.id
        )
    )
    db.add_all(ReadingNoteTag(user_id=user_id, note_id=note.id, tag_id=tag) for tag in ids)
    commit_library(db)
    return note


def note_list(
    db: Session,
    user_id: int,
    *,
    paper_id: int | None = None,
    favorite: bool | None = None,
    tag_id: int | None = None,
    before_id: int | None = None,
    limit: int | None = None,
    note_id: int | None = None,
) -> list[NoteResponse]:
    query = (
        select(ReadingNote, Paper.title)
        .join(Paper, (Paper.id == ReadingNote.paper_id) & (Paper.user_id == ReadingNote.user_id))
        .where(ReadingNote.user_id == user_id)
    )
    if paper_id is not None:
        owned_paper(db, user_id, paper_id)
        query = query.where(ReadingNote.paper_id == paper_id)
    if favorite is not None:
        query = query.where(ReadingNote.favorite == favorite)
    if tag_id is not None:
        query = query.where(
            ReadingNote.id.in_(
                select(ReadingNoteTag.note_id).where(
                    ReadingNoteTag.user_id == user_id, ReadingNoteTag.tag_id == tag_id
                )
            )
        )
    if before_id is not None:
        query = query.where(ReadingNote.id < before_id)
    if note_id is not None:
        query = query.where(ReadingNote.id == note_id)
    rows = list(db.execute(query.order_by(ReadingNote.id.desc()).limit(limit)))
    if not rows:
        return []
    tags_by_note: dict[int, list[NamedItem]] = {}
    for linked_id, tag in db.execute(
        select(ReadingNoteTag.note_id, Tag)
        .join(Tag, (Tag.id == ReadingNoteTag.tag_id) & (Tag.user_id == ReadingNoteTag.user_id))
        .where(
            ReadingNoteTag.user_id == user_id,
            ReadingNoteTag.note_id.in_([note.id for note, _ in rows]),
        )
        .order_by(Tag.name, Tag.id)
    ):
        tags_by_note.setdefault(linked_id, []).append(NamedItem.model_validate(tag))
    return [
        NoteResponse(
            id=note.id,
            paper_id=note.paper_id,
            paper_title=title,
            title=note.title,
            content=note.content,
            page_number=note.page_number,
            favorite=note.favorite,
            tags=tags_by_note.get(note.id, []),
            created_at=note.created_at,
            updated_at=note.updated_at,
        )
        for note, title in rows
    ]
