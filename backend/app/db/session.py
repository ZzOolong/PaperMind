from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import URL, Engine, create_engine, event
from sqlalchemy.orm import Session

SQLITE_FILENAME = "papermind.sqlite3"


def sqlite_url(data_dir: Path) -> URL:
    return URL.create("sqlite", database=str(data_dir / SQLITE_FILENAME))


def create_sqlite_engine(data_dir: Path) -> Engine:
    data_dir.mkdir(parents=True, exist_ok=True)
    engine = create_engine(sqlite_url(data_dir), hide_parameters=True)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record) -> None:
        # SQLite ignores this pragma inside a transaction.
        autocommit = connection.autocommit
        connection.autocommit = True
        try:
            connection.execute("PRAGMA foreign_keys=ON").close()
        finally:
            connection.autocommit = autocommit

    return engine


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session


DatabaseSession = Annotated[Session, Depends(get_session)]
