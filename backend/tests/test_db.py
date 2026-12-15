from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import Chunk, Document, IndexJob, Paper, User
from app.db.session import create_sqlite_engine

CORE_TABLES = {"users", "papers", "documents", "chunks", "index_jobs"}


def test_sqlite_engine_enables_foreign_keys(tmp_path: Path) -> None:
    engine = create_sqlite_engine(tmp_path / "data")
    try:
        with engine.connect() as connection:
            assert connection.scalar(text("PRAGMA foreign_keys")) == 1
        assert (tmp_path / "data" / "papermind.sqlite3").is_file()
    finally:
        engine.dispose()


def test_initial_migration_upgrade_downgrade_and_metadata(
    tmp_path: Path, migration_config: Config
) -> None:
    engine = create_sqlite_engine(tmp_path)
    try:
        command.upgrade(migration_config, "head")
        assert CORE_TABLES <= set(inspect(engine).get_table_names())
        command.check(migration_config)
        command.downgrade(migration_config, "base")
        assert not CORE_TABLES.intersection(inspect(engine).get_table_names())
        command.upgrade(migration_config, "head")
        assert CORE_TABLES <= set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_ownership_foreign_keys_and_cascade(settings: Settings) -> None:
    engine = create_sqlite_engine(settings.data_dir)
    try:
        with Session(engine) as session:
            user = User(email="alice@example.com", password_hash="fixture-only")
            other = User(email="bob@example.com", password_hash="fixture-only")
            paper = Paper(user=user, title="Private paper")
            document = Document(paper=paper, storage_key="a.pdf", sha256="a" * 64)
            chunk = Chunk(
                document=document, page_number=1, ordinal=0, text="Fixture", parser_version="v1"
            )
            job = IndexJob(document=document, index_version="v1")
            session.add_all([user, other, chunk, job])
            session.commit()
            assert paper.user_id == document.user_id == chunk.user_id == job.user_id == user.id
            user_id, other_id, paper_id, document_id = user.id, other.id, paper.id, document.id

            invalid_children = [
                Document(user_id=other_id, paper_id=paper_id, storage_key="b.pdf", sha256="b" * 64),
                Chunk(
                    user_id=other_id,
                    document_id=document_id,
                    page_number=1,
                    ordinal=0,
                    text="Fixture",
                    parser_version="v2",
                ),
                IndexJob(user_id=other_id, document_id=document_id, index_version="v2"),
            ]
            for child in invalid_children:
                session.add(child)
                with pytest.raises(IntegrityError, match="FOREIGN KEY"):
                    session.flush()
                session.rollback()

            session.execute(delete(User).where(User.id == user_id))
            session.commit()
            for model in (Paper, Document, Chunk, IndexJob):
                assert session.scalars(select(model)).all() == []
            replacement = User(email="replacement@example.com", password_hash="fixture-only")
            session.add(replacement)
            session.commit()
            assert replacement.id > max(user_id, other_id)
    finally:
        engine.dispose()
