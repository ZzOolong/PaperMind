from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import sessionmaker

from app.api.analyses import router as analyses_router
from app.api.classification import classification_router
from app.api.health import router as health_router
from app.api.papers import router as papers_router
from app.api.rag import router as rag_router
from app.api.research import router as research_router
from app.auth.router import router as auth_router
from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.db.session import create_sqlite_engine
from app.library.models import Folder, Tag
from app.library.upload_limit import PDFBodyLimit


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        engine = create_sqlite_engine(config.data_dir)
        application.state.session_factory = sessionmaker(engine, expire_on_commit=False)
        try:
            yield
        finally:
            engine.dispose()

    application = FastAPI(title="PaperMind", version="0.6.0", lifespan=lifespan)
    application.state.settings = config
    application.add_middleware(PDFBodyLimit, max_pdf_bytes=config.pdf_max_bytes)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "PUT"],
        allow_headers=["Authorization", "Content-Type"],
    )
    install_error_handlers(application)
    application.include_router(health_router, prefix="/api/v1")
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(papers_router, prefix="/api/v1")
    application.include_router(analyses_router, prefix="/api/v1")
    application.include_router(rag_router, prefix="/api/v1")
    application.include_router(research_router, prefix="/api/v1")
    application.include_router(classification_router("folders", Folder), prefix="/api/v1")
    application.include_router(classification_router("tags", Tag), prefix="/api/v1")
    return application


app = create_app()
