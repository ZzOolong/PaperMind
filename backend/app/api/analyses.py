from fastapi import APIRouter, BackgroundTasks, Request

from app.analysis.models import DocumentAnalysis
from app.analysis.schemas import AnalysisDetail, AnalysisRecord
from app.analysis.service import create_analysis, expire_interrupted, history_query, run_analysis
from app.api.papers import PaperId
from app.auth.dependencies import CurrentUser, RequestSettings
from app.core.errors import AppError
from app.db.session import DatabaseSession
from app.library.schemas import ResourceId
from app.library.service import owned_document

router = APIRouter(prefix="/papers/{paper_id}/analyses", tags=["analyses"])


@router.post("", status_code=202)
def start_analysis(
    paper_id: PaperId,
    user: CurrentUser,
    session: DatabaseSession,
    settings: RequestSettings,
    request: Request,
    background_tasks: BackgroundTasks,
) -> AnalysisRecord:
    document = owned_document(session, user.id, paper_id)
    record = create_analysis(session, settings, document)
    background_tasks.add_task(
        run_analysis, request.app.state.session_factory, settings, record.id, user.id, document.id
    )
    return AnalysisRecord.model_validate(record)


@router.get("")
def analysis_history(
    paper_id: PaperId,
    user: CurrentUser,
    session: DatabaseSession,
    before_id: ResourceId | None = None,
) -> list[AnalysisRecord]:
    document = owned_document(session, user.id, paper_id)
    expire_interrupted(session, document)
    query = history_query(document)
    if before_id is not None:
        query = query.where(DocumentAnalysis.id < before_id)
    return [
        AnalysisRecord.model_validate(item)
        for item in session.scalars(query.order_by(DocumentAnalysis.id.desc()).limit(20))
    ]


@router.get("/{analysis_id}")
def analysis_detail(
    paper_id: PaperId, analysis_id: ResourceId, user: CurrentUser, session: DatabaseSession
) -> AnalysisDetail:
    document = owned_document(session, user.id, paper_id)
    expire_interrupted(session, document)
    record = session.scalar(history_query(document).where(DocumentAnalysis.id == analysis_id))
    if record is None:
        raise AppError(404, "analysis_not_found", "Analysis not found.")
    return AnalysisDetail.model_validate(record)
