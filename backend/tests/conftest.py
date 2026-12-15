from collections.abc import Iterator
from pathlib import Path
from secrets import token_urlsafe

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[1]
ALLOWED_ORIGIN = "https://frontend.example.test"


@pytest.fixture
def migration_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    monkeypatch.setenv("PAPERMIND_DATA_DIR", str(tmp_path))
    return config


@pytest.fixture
def settings(tmp_path: Path, migration_config: Config) -> Settings:
    command.upgrade(migration_config, "head")
    return Settings(
        data_dir=tmp_path,
        jwt_secret=SecretStr(token_urlsafe(48)),
        jwt_access_minutes=30,
        cors_origins=[ALLOWED_ORIGIN],
        _env_file=None,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client
