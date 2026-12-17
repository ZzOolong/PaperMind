from dataclasses import dataclass
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Chunk, Document


@dataclass(frozen=True)
class Slice:
    chunk_id: str
    page_number: int
    start: int
    end: int
    text: str


def document_slices(session: Session, document: Document) -> list[Slice]:
    pages = session.scalars(
        select(Chunk)
        .where(Chunk.document_id == document.id, Chunk.user_id == document.user_id)
        .order_by(Chunk.page_number, Chunk.ordinal, Chunk.id)
    )
    slices = []
    for page in pages:
        start = 0
        while start < len(page.text):
            end = min(start + 950, len(page.text))
            if end < len(page.text):
                boundary = max(
                    page.text.rfind(" ", start + 600, end), page.text.rfind("\n", start + 600, end)
                )
                if boundary != -1:
                    end = boundary
            content = page.text[start:end]
            key = sha256(f"{page.id}:{start}:{end}:{content}".encode()).hexdigest()[:32]
            if content.strip():
                slices.append(Slice(key, page.page_number, start, end, content))
            if end == len(page.text):
                break
            start = end - 120
    return slices
