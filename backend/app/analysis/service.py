import asyncio
import logging
from collections import defaultdict
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import httpx
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import Chunk, Document
from app.integrations.ai import AIProviderError, LLMProvider
from app.integrations.providers import get_llm_provider

from .mock import MockLLM
from .models import DocumentAnalysis
from .prompts import analysis_messages
from .schemas import DIMENSIONS, MISSING, AnalysisResult

logger = logging.getLogger(__name__)
SEGMENT_CHARS = 9_000
JOB_TIMEOUT = 900


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def history_query(document: Document):
    return select(DocumentAnalysis).where(
        DocumentAnalysis.user_id == document.user_id,
        DocumentAnalysis.document_id == document.id,
    )


def expire_interrupted(session: Session, document: Document) -> None:
    now = utc_now()
    stale = history_query(document).where(
        DocumentAnalysis.status == "running",
        DocumentAnalysis.created_at < now - timedelta(seconds=JOB_TIMEOUT + 60),
    )
    ids = list(session.scalars(stale.with_only_columns(DocumentAnalysis.id)))
    if ids:
        session.execute(
            update(DocumentAnalysis)
            .where(DocumentAnalysis.id.in_(ids), DocumentAnalysis.status == "running")
            .values(status="failed", error_code="ai_interrupted", finished_at=now)
        )
        session.commit()


def create_analysis(session: Session, settings: Settings, document: Document) -> DocumentAnalysis:
    if document.parse_status != "ready" or not session.scalar(
        select(Chunk.id)
        .where(Chunk.user_id == document.user_id, Chunk.document_id == document.id)
        .limit(1)
    ):
        raise AppError(422, "ai_no_text", "This PDF has no extracted text available for analysis.")
    if settings.llm_provider != "mock" and not (
        settings.llm_base_url and settings.llm_api_key and settings.llm_model
    ):
        raise AppError(503, "ai_not_configured", "Configure the server LLM provider first.")
    expire_interrupted(session, document)
    record = DocumentAnalysis(
        user_id=document.user_id,
        document_id=document.id,
        status="running",
        provider=settings.llm_provider,
        model=settings.llm_model if settings.llm_provider != "mock" else None,
    )
    session.add(record)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if getattr(error.orig, "sqlite_errorname", "") != "SQLITE_CONSTRAINT_UNIQUE":
            raise
        raise AppError(409, "ai_already_running", "An analysis is already in progress.") from None
    return record


def split_segments(rows: list[tuple[int, str]]) -> Iterator[list[dict]]:
    segment: list[dict] = []
    used = 0
    for page, source in rows:
        remaining = " ".join(source.split())
        while remaining:
            available = SEGMENT_CHARS - used
            if available < 300 and segment:
                yield segment
                segment, used = [], 0
                available = SEGMENT_CHARS
            end = min(len(remaining), available)
            if end < len(remaining):
                boundary = remaining.rfind(" ", 0, end)
                if boundary > available // 2:
                    end = boundary
            segment.append({"page": page, "text": remaining[:end]})
            used += end
            remaining = remaining[end:].lstrip()
    if segment:
        yield segment


def validate_evidence(result: AnalysisResult, segment: list[dict]) -> None:
    pages = defaultdict(list)
    for part in segment:
        pages[part["page"]].append(part["text"])
    for field in DIMENSIONS:
        evidence = getattr(result, field)
        if evidence == MISSING:
            continue
        for item in evidence:
            quote = " ".join(item.quote.split())
            if not any(quote in text for text in pages[item.page]):
                raise ValueError("Quote is absent from its cited page.")
            item.quote = quote


async def analyse(provider: LLMProvider, rows: list[tuple[int, str]]) -> AnalysisResult:
    merged = {field: {} for field in DIMENSIONS}
    for segment in split_segments(rows):
        for repair in (False, True):
            output = await provider.complete(analysis_messages(segment, repair=repair))
            try:
                result = AnalysisResult.model_validate_json(output)
                validate_evidence(result, segment)
                break
            except (ValidationError, ValueError):
                if repair:
                    raise AIProviderError("ai_invalid_analysis") from None
        for field, items in result:
            if items != MISSING:
                for item in items:
                    if len(merged[field]) < 6:
                        merged[field].setdefault((item.page, item.quote), item)
    return AnalysisResult(
        **{field: list(items.values())[:6] or MISSING for field, items in merged.items()}
    )


async def request_analysis(settings: Settings, rows: list[tuple[int, str]]) -> AnalysisResult:
    async with asyncio.timeout(JOB_TIMEOUT):
        if settings.llm_provider == "mock":
            return await analyse(MockLLM(), rows)
        async with httpx.AsyncClient(trust_env=False, proxy=settings.ai_proxy_endpoint) as client:
            return await analyse(get_llm_provider(settings, client), rows)


def run_analysis(
    factory: sessionmaker, settings: Settings, analysis_id: int, user_id: int, document_id: int
) -> None:
    error_code = None
    result = None
    try:
        with factory() as session:
            rows = [
                tuple(row)
                for row in session.execute(
                    select(Chunk.page_number, Chunk.text)
                    .where(Chunk.user_id == user_id, Chunk.document_id == document_id)
                    .order_by(Chunk.page_number, Chunk.ordinal, Chunk.id)
                )
            ]
        if not any(source.strip() for _, source in rows):
            raise AIProviderError("ai_no_text")
        result = asyncio.run(request_analysis(settings, rows)).model_dump()
    except AIProviderError as error:
        error_code = str(error)
    except TimeoutError:
        error_code = "ai_timeout"
    except Exception as error:
        logger.warning("Analysis %s failed with %s", analysis_id, type(error).__name__)
        error_code = "ai_internal_error"

    with factory.begin() as session:
        session.execute(
            update(DocumentAnalysis)
            .where(
                DocumentAnalysis.id == analysis_id,
                DocumentAnalysis.user_id == user_id,
                DocumentAnalysis.document_id == document_id,
                DocumentAnalysis.status == "running",
            )
            .values(
                status="ready" if result is not None else "failed",
                result=result,
                error_code=error_code,
                finished_at=utc_now(),
            )
        )
