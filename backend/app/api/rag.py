from fastapi import APIRouter, Response
from sqlalchemy import select

from app.api.papers import PaperId
from app.auth.dependencies import CurrentUser, RequestSettings
from app.core.errors import AppError
from app.db.session import DatabaseSession
from app.library.schemas import ResourceId
from app.library.service import owned_document
from app.rag.chunks import document_slices
from app.rag.index import VectorIndex, index_prefix
from app.rag.models import ChatSession, ChatTurn
from app.rag.schemas import Answer, AskRequest, SessionCreate, SessionDetail, SessionSummary
from app.rag.service import (
    ask,
    available_documents,
    display_turn,
    new_session,
    own_session,
    summary,
    vector_operation,
)

router = APIRouter(tags=["rag"])


@router.post("/chat/sessions", status_code=201)
def create_chat(payload: SessionCreate, user: CurrentUser, db: DatabaseSession) -> SessionSummary:
    chat = new_session(db, user.id, payload.paper_ids)
    return summary(chat, available_documents(db, user.id, chat.scope))


@router.get("/chat/sessions")
def list_chats(
    user: CurrentUser, db: DatabaseSession, before_id: ResourceId | None = None
) -> list[SessionSummary]:
    query = select(ChatSession).where(ChatSession.user_id == user.id)
    if before_id is not None:
        query = query.where(ChatSession.id < before_id)
    chats = list(db.scalars(query.order_by(ChatSession.id.desc()).limit(30)))
    return [summary(chat, available_documents(db, user.id, chat.scope)) for chat in chats]


@router.get("/chat/sessions/{session_id}")
def chat_detail(
    session_id: ResourceId,
    user: CurrentUser,
    db: DatabaseSession,
    before_turn: ResourceId | None = None,
) -> SessionDetail:
    chat = own_session(db, user.id, session_id)
    available = available_documents(db, user.id, chat.scope)
    query = select(ChatTurn).where(ChatTurn.session_id == chat.id)
    if before_turn is not None:
        query = query.where(ChatTurn.number < before_turn)
    latest = list(db.scalars(query.order_by(ChatTurn.number.desc()).limit(50)))
    return SessionDetail(
        **summary(chat, available).model_dump(),
        turns=[display_turn(turn, available) for turn in reversed(latest)],
    )


@router.post("/chat/sessions/{session_id}/turns", status_code=201)
def send_question(
    session_id: ResourceId,
    payload: AskRequest,
    user: CurrentUser,
    db: DatabaseSession,
    settings: RequestSettings,
) -> Answer:
    return ask(db, settings, own_session(db, user.id, session_id), payload.question)


@router.put("/papers/{paper_id}/vector-index")
def rebuild_index(
    paper_id: PaperId, user: CurrentUser, db: DatabaseSession, settings: RequestSettings
) -> dict[str, int]:
    document = owned_document(db, user.id, paper_id)
    chunks = document_slices(db, document)
    if not chunks or document.parse_status != "ready":
        raise AppError(422, "rag_no_text", "This PDF has no extracted text.")
    db.commit()
    vector_operation(
        lambda: VectorIndex(settings).ensure(
            index_prefix(user.id, document.storage_key),
            user.id,
            document.id,
            chunks,
            rebuild=True,
        )
    )
    return {"chunks": len(chunks)}


@router.delete("/papers/{paper_id}/vector-index", status_code=204)
def delete_index(
    paper_id: PaperId, user: CurrentUser, db: DatabaseSession, settings: RequestSettings
) -> Response:
    document = owned_document(db, user.id, paper_id)
    if (settings.data_dir / "chroma").exists():
        vector_operation(
            lambda: VectorIndex(settings).remove(index_prefix(user.id, document.storage_key))
        )
    return Response(status_code=204)
