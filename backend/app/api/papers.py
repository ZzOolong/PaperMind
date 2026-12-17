from typing import Annotated

from fastapi import APIRouter, File, Path, Query, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.auth.dependencies import CurrentUser, RequestSettings
from app.core.errors import AppError
from app.db.models import Document
from app.db.session import DatabaseSession
from app.library.pdf import pdf_path
from app.library.schemas import (
    DocumentResponse,
    PaperCreate,
    PaperPage,
    PaperPatch,
    PaperResponse,
    ReadingProgress,
    ResourceId,
)
from app.library.service import (
    commit_library,
    create_paper,
    import_pdf,
    list_papers,
    owned_document,
    owned_paper,
    projections,
    unlink_pdf,
    update_classification,
)
from app.rag.index import discard_paper_index

router = APIRouter(prefix="/papers", tags=["papers"])
PaperId = Annotated[ResourceId, Path()]


@router.get("")
def get_papers(
    user: CurrentUser,
    session: DatabaseSession,
    q: Annotated[str, Query(max_length=200)] = "",
    folder_id: ResourceId | None = None,
    tag_id: ResourceId | None = None,
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> PaperPage:
    return list_papers(
        session,
        user.id,
        query=q,
        folder_id=folder_id,
        tag_id=tag_id,
        page=page,
        page_size=page_size,
    )


@router.post("", status_code=201)
def add_paper(payload: PaperCreate, user: CurrentUser, session: DatabaseSession) -> PaperResponse:
    paper = create_paper(session, user.id, payload)
    return projections(session, user.id, [paper])[0]


@router.post("/upload", status_code=201)
def upload_pdf(
    user: CurrentUser,
    session: DatabaseSession,
    settings: RequestSettings,
    file: Annotated[UploadFile, File()],
) -> PaperResponse:
    if file.size is not None and file.size > settings.pdf_max_bytes:
        raise AppError(413, "pdf_too_large", "PDF exceeds the upload size limit.")
    paper = import_pdf(session, settings, user.id, file.filename or "", file.file)
    return projections(session, user.id, [paper])[0]


@router.get("/{paper_id}")
def get_paper(paper_id: PaperId, user: CurrentUser, session: DatabaseSession) -> PaperResponse:
    return projections(session, user.id, [owned_paper(session, user.id, paper_id)])[0]


@router.patch("/{paper_id}")
def edit_paper(
    paper_id: PaperId, payload: PaperPatch, user: CurrentUser, session: DatabaseSession
) -> PaperResponse:
    paper = owned_paper(session, user.id, paper_id)
    fields = payload.model_dump(exclude_unset=True)
    update_classification(session, paper, fields)
    for name, value in fields.items():
        setattr(paper, name, value)
    commit_library(session)
    return projections(session, user.id, [paper])[0]


@router.delete("/{paper_id}", status_code=204)
def delete_paper(
    paper_id: PaperId, user: CurrentUser, session: DatabaseSession, settings: RequestSettings
) -> Response:
    paper = owned_paper(session, user.id, paper_id)
    keys = list(
        session.scalars(
            select(Document.storage_key).where(
                Document.user_id == user.id, Document.paper_id == paper_id
            )
        )
    )
    session.delete(paper)
    commit_library(session)
    for key in keys:
        discard_paper_index(settings, user.id, key)
        try:
            unlink_pdf(pdf_path(settings.data_dir, key))
        except AppError:
            continue
    return Response(status_code=204)


@router.get(
    "/{paper_id}/pdf",
    response_class=FileResponse,
    responses={200: {"content": {"application/pdf": {}}}},
)
def get_pdf(
    paper_id: PaperId, user: CurrentUser, session: DatabaseSession, settings: RequestSettings
) -> FileResponse:
    document = owned_document(session, user.id, paper_id)
    path = pdf_path(settings.data_dir, document.storage_key)
    if not path.is_file():
        raise AppError(404, "pdf_not_found", "PDF not found.")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=f"paper-{paper_id}.pdf",
        content_disposition_type="inline",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.put("/{paper_id}/progress")
def save_progress(
    paper_id: PaperId, payload: ReadingProgress, user: CurrentUser, session: DatabaseSession
) -> DocumentResponse:
    document = owned_document(session, user.id, paper_id)
    if document.page_count is None or payload.page > document.page_count:
        raise AppError(422, "invalid_page", "Page is outside this PDF.")
    document.last_page = payload.page
    commit_library(session)
    return DocumentResponse.model_validate(document)
