from alembic import context

from app.analysis import models as analysis_models  # noqa: F401 - register analysis table
from app.core.config import Settings
from app.db import models
from app.db.session import create_sqlite_engine, sqlite_url
from app.library import models as library_models  # noqa: F401 - register library tables
from app.rag import models as rag_models  # noqa: F401 - register chat tables
from app.research import models as research_models  # noqa: F401 - register research tables


def run_migrations() -> None:
    data_dir = Settings().data_dir
    options = {"target_metadata": models.Base.metadata, "render_as_batch": True}

    if context.is_offline_mode():
        context.configure(url=sqlite_url(data_dir), literal_binds=True, **options)
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_sqlite_engine(data_dir)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, **options)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
