import logging
from collections import defaultdict
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import Chunk, Document, Paper
from app.library.models import Folder, PaperFolder, PaperTag, Tag
from app.library.pdf import PARSER_VERSION, parse_pdf, save_pdf
from app.library.schemas import DocumentResponse, NamedItem, PaperCreate, PaperPage, PaperResponse

logger = logging.getLogger(__name__)


def owned_paper(session: Session, user_id: int, paper_id: int) -> Paper:
    paper = session.scalar(select(Paper).where(Paper.id == paper_id, Paper.user_id == user_id))
    if paper is None:
        raise AppError(404, "paper_not_found", "Paper not found.")
    return paper


def owned_document(session: Session, user_id: int, paper_id: int) -> Document:
    owned_paper(session, user_id, paper_id)
    document = session.scalar(
        select(Document)
        .where(Document.user_id == user_id, Document.paper_id == paper_id)
        .order_by(Document.id)
        .limit(1)
    )
    if document is None:
        raise AppError(404, "pdf_not_found", "PDF not found.")
    return document


def named_item(
    session: Session, model: type[Folder] | type[Tag], user_id: int, item_id: int
) -> Folder | Tag:
    item = session.scalar(select(model).where(model.id == item_id, model.user_id == user_id))
    if item is None:
        kind = model.__tablename__.rstrip("s")
        raise AppError(404, f"{kind}_not_found", f"{kind.capitalize()} not found.")
    return item


def commit_library(session: Session) -> None:
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if getattr(error.orig, "sqlite_errorname", "") == "SQLITE_CONSTRAINT_UNIQUE":
            raise AppError(
                409, "library_duplicate", "A matching library record already exists."
            ) from None
        raise AppError(
            409, "library_conflict", "The library changed. Refresh and try again."
        ) from None


def projections(session: Session, user_id: int, papers: list[Paper]) -> list[PaperResponse]:
    if not papers:
        return []
    paper_ids = [paper.id for paper in papers]
    documents = {}
    for doc in session.scalars(
        select(Document)
        .where(Document.user_id == user_id, Document.paper_id.in_(paper_ids))
        .order_by(Document.id)
    ):
        documents.setdefault(doc.paper_id, DocumentResponse.model_validate(doc))
    folders = dict(
        session.execute(
            select(PaperFolder.paper_id, PaperFolder.folder_id).where(
                PaperFolder.user_id == user_id, PaperFolder.paper_id.in_(paper_ids)
            )
        )
        .tuples()
        .all()
    )
    tags: dict[int, list[NamedItem]] = defaultdict(list)
    for paper_id, tag in session.execute(
        select(PaperTag.paper_id, Tag)
        .join(Tag, (PaperTag.user_id == Tag.user_id) & (PaperTag.tag_id == Tag.id))
        .where(PaperTag.user_id == user_id, PaperTag.paper_id.in_(paper_ids))
        .order_by(Tag.name, Tag.id)
    ):
        tags[paper_id].append(NamedItem.model_validate(tag))
    return [
        PaperResponse(
            id=paper.id,
            title=paper.title,
            doi=paper.doi,
            publication_year=paper.publication_year,
            authors=paper.authors,
            abstract=paper.abstract,
            folder_id=folders.get(paper.id),
            tags=tags[paper.id],
            document=documents.get(paper.id),
        )
        for paper in papers
    ]


def list_papers(
    session: Session,
    user_id: int,
    *,
    query: str,
    folder_id: int | None,
    tag_id: int | None,
    page: int,
    page_size: int,
) -> PaperPage:
    criteria = [Paper.user_id == user_id]
    if keyword := query.strip():
        criteria.append(
            or_(
                *(
                    column.icontains(keyword, autoescape=True)
                    for column in (Paper.title, Paper.authors, Paper.abstract, Paper.doi)
                )
            )
        )
    if folder_id is not None:
        named_item(session, Folder, user_id, folder_id)
        criteria.append(
            Paper.id.in_(
                select(PaperFolder.paper_id).where(
                    PaperFolder.user_id == user_id, PaperFolder.folder_id == folder_id
                )
            )
        )
    if tag_id is not None:
        named_item(session, Tag, user_id, tag_id)
        criteria.append(
            Paper.id.in_(
                select(PaperTag.paper_id).where(
                    PaperTag.user_id == user_id, PaperTag.tag_id == tag_id
                )
            )
        )
    total = session.scalar(select(func.count()).select_from(Paper).where(*criteria))
    papers = list(
        session.scalars(
            select(Paper)
            .where(*criteria)
            .order_by(Paper.created_at.desc(), Paper.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return PaperPage(
        items=projections(session, user_id, papers),
        total=total or 0,
        page=page,
        page_size=page_size,
    )


def update_classification(session: Session, paper: Paper, fields: dict) -> None:
    if "folder_id" in fields:
        folder_id = fields.pop("folder_id")
        if folder_id is not None:
            named_item(session, Folder, paper.user_id, folder_id)
        session.execute(
            delete(PaperFolder).where(
                PaperFolder.user_id == paper.user_id, PaperFolder.paper_id == paper.id
            )
        )
        if folder_id is not None:
            session.add(PaperFolder(user_id=paper.user_id, paper_id=paper.id, folder_id=folder_id))

    if "tag_ids" in fields:
        tag_ids = set(fields.pop("tag_ids"))
        available = set(
            session.scalars(select(Tag.id).where(Tag.user_id == paper.user_id, Tag.id.in_(tag_ids)))
        )
        if available != tag_ids:
            raise AppError(404, "tag_not_found", "Tag not found.")
        session.execute(
            delete(PaperTag).where(PaperTag.user_id == paper.user_id, PaperTag.paper_id == paper.id)
        )
        session.add_all(
            PaperTag(user_id=paper.user_id, paper_id=paper.id, tag_id=tag_id) for tag_id in tag_ids
        )


def create_paper(session: Session, user_id: int, payload: PaperCreate) -> Paper:
    paper = Paper(user_id=user_id, **payload.model_dump(exclude={"folder_id", "tag_ids"}))
    session.add(paper)
    # The wrappers roll back on both a failed flush and a failed final commit.
    try:
        session.flush()
        update_classification(session, paper, payload.model_dump(include={"folder_id", "tag_ids"}))
    except IntegrityError:
        session.rollback()
        raise AppError(
            409, "library_duplicate", "A matching library record already exists."
        ) from None
    commit_library(session)
    return paper


def unlink_pdf(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("Unable to remove an unreferenced PDF.")


def import_pdf(
    session: Session, settings: Settings, user_id: int, filename: str, source: BinaryIO
) -> Paper:
    path, digest = save_pdf(settings.data_dir, source, settings.pdf_max_bytes)
    try:
        duplicate = session.scalar(
            select(Document.id).where(Document.user_id == user_id, Document.sha256 == digest)
        )
        if duplicate is not None:
            raise AppError(409, "duplicate_pdf", "This PDF is already in your library.")
        # Copy metadata and page text before the write transaction. No write lock during parsing.
        filename = filename.replace("\\", "/").rsplit("/", 1)[-1]
        fallback = (filename[:-4] if filename.casefold().endswith(".pdf") else filename).strip()
        parsed = parse_pdf(path, fallback[:512] or "Untitled PDF", settings.pdf_max_pages)
        paper = Paper(
            user_id=user_id,
            title=parsed.title,
            authors=parsed.authors,
            abstract=parsed.abstract,
            doi=parsed.doi,
            publication_year=parsed.publication_year,
        )
        document = Document(
            paper=paper,
            storage_key=path.name,
            sha256=digest,
            page_count=parsed.page_count,
            parse_status=parsed.status,
            parse_error=parsed.error,
        )
        document.chunks = [
            Chunk(page_number=page, ordinal=page - 1, text=text, parser_version=PARSER_VERSION)
            for page, text in parsed.page_text
        ]
        session.add(document)
        try:
            commit_library(session)
        except AppError as error:
            duplicate = session.scalar(
                select(Document.id).where(Document.user_id == user_id, Document.sha256 == digest)
            )
            if duplicate is not None:
                raise AppError(
                    409, "duplicate_pdf", "This PDF is already in your library."
                ) from None
            raise error
    except BaseException:
        unlink_pdf(path)
        raise
    return paper
