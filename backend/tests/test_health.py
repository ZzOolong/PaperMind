from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_reports_liveness_without_external_services(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path, jwt_secret=None, _env_file=None))
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert not (tmp_path / "papermind.sqlite3").exists()
