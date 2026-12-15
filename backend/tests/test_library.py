from pathlib import Path

import pymupdf
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from test_auth import login, register

from app.core.config import Settings
from app.db.models import Chunk, Document
from app.db.session import create_sqlite_engine
from app.main import create_app

PAPERS = "/api/v1/papers"


def fixture_pdf(scan: bool = False) -> bytes:
    with pymupdf.open() as pdf:
        first = pdf.new_page()
        if scan:
            image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
            image.clear_with(200)
            first.insert_image(pymupdf.Rect(30, 30, 120, 120), pixmap=image)
        else:
            first.insert_text(
                (40, 50), "Abstract\nFixture field observations.\nKeywords\n10.1234/Example-X"
            )
            pdf.new_page()
            pdf.new_page().insert_text((40, 50), "Third physical page")
        pdf.set_metadata(
            {
                "title": "Estuary observations",
                "author": "Alice Test",
                "creationDate": "D:20241201100000Z",
            }
        )
        return pdf.tobytes()


def owner_headers(client: TestClient, email: str = "reader@example.com") -> dict:
    register(client, email)
    return login(client, email)


def upload(client: TestClient, headers: dict, pdf: bytes, name: str = "study.pdf"):
    return client.post(
        f"{PAPERS}/upload", headers=headers, files={"file": (name, pdf, "application/pdf")}
    )


def test_pdf_upload_parse_file_access_progress_and_delete(client: TestClient) -> None:
    headers = owner_headers(client)
    other = owner_headers(client, "other@example.com")
    pdf = fixture_pdf()
    created = upload(client, headers, pdf, "../../private.pdf")
    assert created.status_code == 201, created.text
    paper = created.json()
    paper_id = paper["id"]
    path = f"{PAPERS}/{paper_id}"
    assert paper["title"] == "Estuary observations"
    assert paper["authors"] == "Alice Test"
    assert paper["abstract"] == "Fixture field observations."
    assert paper["doi"] == "10.1234/example-x"
    assert paper["publication_year"] == 2024
    assert paper["document"]["page_count"] == 3
    assert paper["document"]["parse_status"] == "ready"
    assert "storage_key" not in created.text and "private.pdf" not in created.text

    with client.app.state.session_factory() as session:
        document = session.scalar(select(Document))
        assert document is not None
        assert len(document.storage_key) == 36 and document.storage_key.endswith(".pdf")
        pages = session.scalars(select(Chunk).order_by(Chunk.page_number)).all()
        assert [page.page_number for page in pages] == [1, 3]
        assert "Third physical page" in pages[1].text

    assert client.get(f"{path}/pdf").status_code == 401
    assert client.get(f"{path}/pdf", headers=other).status_code == 404
    assert client.put(f"{path}/progress", headers=other, json={"page": 2}).status_code == 404
    assert client.delete(path, headers=other).status_code == 404
    served = client.get(f"{path}/pdf", headers=headers)
    assert served.status_code == 200 and served.content == pdf
    assert served.headers["Content-Type"] == "application/pdf"
    assert served.headers["Cache-Control"] == "private, no-store"
    ranged = client.get(f"{path}/pdf", headers={**headers, "Range": "bytes=0-7"})
    assert ranged.status_code == 206 and ranged.content == pdf[:8]
    assert client.put(f"{path}/progress", headers=headers, json={"page": 4}).status_code == 422
    assert client.put(f"{path}/progress", headers=headers, json={"page": 3}).status_code == 200
    listing = client.get(PAPERS, headers=headers).json()
    assert listing["items"][0]["document"]["last_page"] == 3
    assert client.get(f"{path}/pdf", headers=headers).content == pdf

    assert upload(client, headers, pdf).json()["detail"]["code"] == "duplicate_pdf"
    assert upload(client, other, pdf).status_code == 201
    assert client.delete(path, headers=headers).status_code == 204
    assert client.get(f"{path}/pdf", headers=headers).status_code == 404
    assert len(list((client.app.state.settings.data_dir / "pdfs").glob("*.pdf"))) == 1


def test_scanned_pdf_remains_readable_without_text(client: TestClient) -> None:
    headers = owner_headers(client)
    source = fixture_pdf(scan=True)
    uploaded = upload(client, headers, source)
    assert uploaded.status_code == 201, uploaded.text
    paper = uploaded.json()
    assert paper["document"]["parse_status"] == "no_text"
    assert paper["document"]["page_count"] == 1
    assert client.get(f"{PAPERS}/{paper['id']}/pdf", headers=headers).content == source
    with client.app.state.session_factory() as session:
        assert session.scalars(select(Chunk)).first() is None


def test_extraction_failure_is_recorded_with_the_original(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers = owner_headers(client)
    pdf = fixture_pdf()

    def fail_text(_page, **_kwargs):
        raise RuntimeError("Private parser detail")

    monkeypatch.setattr(pymupdf.Page, "get_text", fail_text)
    result = upload(client, headers, pdf)
    assert result.status_code == 201
    paper = result.json()
    assert paper["document"]["parse_status"] == "failed"
    assert paper["document"]["parse_error"] == "text_extraction_failed"
    assert "Private parser detail" not in result.text
    assert client.get(f"{PAPERS}/{paper['id']}/pdf", headers=headers).content == pdf


def test_upload_rejects_invalid_and_oversized_files(settings: Settings) -> None:
    with TestClient(create_app(settings.model_copy(update={"pdf_max_bytes": 2048}))) as client:
        headers = owner_headers(client)
        for source in (b"not a PDF", b"%PDF-1.7\ncorrupt"):
            assert upload(client, headers, source).status_code == 415
        assert upload(client, headers, b"%PDF-1.7\n" + b"X" * 2048).status_code == 413
        overflow = upload(client, headers, b"X" * 70_000)
        assert overflow.status_code == 413, overflow.text
    assert list((settings.data_dir / "pdfs").glob("*.pdf")) == []


def test_library_crud_classifications_and_filters(client: TestClient) -> None:
    headers = owner_headers(client)
    other = owner_headers(client, "other@example.com")
    folder_url, tag_url = "/api/v1/folders", "/api/v1/tags"
    folder = client.post(folder_url, headers=headers, json={"name": "Studies"}).json()
    tag = client.post(tag_url, headers=headers, json={"name": "Estuaries"}).json()
    other_tag = client.post(tag_url, headers=other, json={"name": "Other"}).json()
    assert client.post(folder_url, headers=headers, json={"name": "studies"}).status_code == 409
    assert client.get(folder_url, headers=other).json() == []
    assert (
        client.patch(
            f"{folder_url}/{folder['id']}", headers=other, json={"name": "Foreign"}
        ).status_code
        == 404
    )
    created = client.post(
        PAPERS,
        headers=headers,
        json={
            "title": "Field results",
            "authors": "Alice",
            "folder_id": folder["id"],
            "tag_ids": [tag["id"]],
            "doi": "https://doi.org/10.1234/Field",
        },
    )
    assert created.status_code == 201, created.text
    path = f"{PAPERS}/{created.json()['id']}"
    assert client.post(PAPERS, headers=headers, json={"title": "Control"}).status_code == 201
    assert client.patch(path, headers=other, json={"title": "Foreign"}).status_code == 404
    assert (
        client.patch(path, headers=headers, json={"tag_ids": [other_tag["id"]]}).status_code == 404
    )
    updated = client.patch(
        path, headers=headers, json={"title": "Revised field notes", "doi": None}
    )
    assert updated.status_code == 200 and updated.json()["doi"] is None
    query = {"q": "alice", "folder_id": folder["id"], "tag_id": tag["id"], "page_size": 1}
    result = client.get(PAPERS, headers=headers, params=query).json()
    assert result["total"] == 1 and result["items"][0]["title"] == "Revised field notes"
    assert client.get(PAPERS, headers=other, params=query).status_code == 404
    assert (
        client.get(PAPERS, headers=headers, params={"page": 2, "page_size": 1}).json()["total"] == 2
    )

    assert (
        client.patch(f"{tag_url}/{tag['id']}", headers=headers, json={"name": "Waterways"}).json()[
            "name"
        ]
        == "Waterways"
    )
    assert client.delete(f"{folder_url}/{folder['id']}", headers=headers).status_code == 204
    assert client.delete(f"{tag_url}/{tag['id']}", headers=headers).status_code == 204
    assert client.get(path, headers=headers).json()["folder_id"] is None
    assert client.get(path, headers=headers).json()["tags"] == []


def test_migration_keeps_previous_papers_documents_and_pages(
    migration_config: Config, tmp_path: Path
) -> None:
    command.upgrade(migration_config, "0001")
    engine = create_sqlite_engine(tmp_path)
    try:
        with engine.begin() as conn:
            conn.execute(
                text("INSERT INTO users (id,email,password_hash) VALUES (1,'old@test','x')")
            )
            conn.execute(
                text("INSERT INTO papers (id,user_id,title) VALUES (1,1,'Previous paper')")
            )
            conn.execute(
                text(
                    "INSERT INTO documents (id,user_id,paper_id,storage_key,sha256)"
                    " VALUES (1,1,1,'legacy','a')"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO chunks"
                    " (user_id,document_id,page_number,ordinal,text,parser_version)"
                    " VALUES (1,1,2,1,'Previous text','v1')"
                )
            )
        command.upgrade(migration_config, "head")
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT last_page FROM documents WHERE id=1")) == 1
        command.downgrade(migration_config, "0001")
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT title FROM papers WHERE id=1")) == "Previous paper"
            assert (
                conn.scalar(text("SELECT text FROM chunks WHERE page_number=2")) == "Previous text"
            )
    finally:
        engine.dispose()
