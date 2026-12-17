import pymupdf
import pytest
from fastapi.testclient import TestClient
from test_library import owner_headers, upload

from app.core.config import Settings
from app.core.errors import AppError
from app.main import create_app
from app.rag.schemas import Citation, ModelAnswer
from app.rag.service import resolved_citations


def paper_pdf(title: str, statement: str) -> bytes:
    with pymupdf.open() as document:
        document.new_page().insert_text((40, 60), "Navigation research.")
        document.new_page().insert_text((40, 60), statement)
        document.set_metadata({"title": title})
        return document.tobytes()


def test_rag_pdf_scopes_history_and_rebuild(settings: Settings) -> None:
    settings = settings.model_copy(update={"llm_provider": "mock", "embedding_provider": "mock"})
    url = "/api/v1/chat/sessions"
    with TestClient(create_app(settings)) as client:
        owner = owner_headers(client)
        other = owner_headers(client, "other@example.com")
        records = []
        for title, statement, headers in (
            ("Study A", "The adaptive filter improves vessel trajectory estimation.", owner),
            ("Study B", "The adaptive filter reduces vessel heading error.", owner),
            (
                "Private study",
                "The adaptive filter reveals a private vessel classification.",
                other,
            ),
        ):
            result = upload(client, headers, paper_pdf(title, statement))
            assert result.status_code == 201, result.text
            records.append(result.json()["id"])
        first, second, foreign = records
        assert (
            client.post(url, headers=owner, json={"paper_ids": [first, foreign]}).status_code == 404
        )
        assert (
            client.put(f"/api/v1/papers/{foreign}/vector-index", headers=owner).status_code == 404
        )
        single_id = client.post(url, headers=owner, json={"paper_ids": [first]}).json()["id"]
        multi_id = client.post(url, headers=owner, json={"paper_ids": [first, second]}).json()["id"]
        assert client.get(f"{url}/{multi_id}", headers=other).status_code == 404
        assert (
            client.post(
                f"{url}/{multi_id}/turns", headers=other, json={"question": "adaptive filter"}
            ).status_code
            == 404
        )

        def ask(chat_id, question):
            response = client.post(
                f"{url}/{chat_id}/turns", headers=owner, json={"question": question}
            )
            assert response.status_code == 201, response.text
            return response.json()

        single = ask(single_id, "adaptive filter")
        assert {citation["paper_id"] for citation in single["citations"]} == {first}
        assert single["citations"][0]["page_number"] == 2
        assert single["citations"][0]["start"] == 0
        multi = ask(multi_id, "adaptive filter vessel")
        assert {citation["paper_id"] for citation in multi["citations"]} == {first, second}
        assert all(citation["page_number"] == 2 for citation in multi["citations"])
        assert "private" not in multi["answer"]
        assert ask(multi_id, "quantum thermodynamics")["sufficient"] is False

        index_path = f"/api/v1/papers/{first}/vector-index"
        response = client.put(index_path, headers=owner)
        assert response.status_code == 200 and response.json()["chunks"] == 2
        assert client.delete(index_path, headers=owner).status_code == 204
        assert ask(single_id, "adaptive filter")["citations"]
        assert client.delete(f"/api/v1/papers/{first}", headers=owner).status_code == 204

    with TestClient(create_app(settings)) as restarted:
        history = restarted.get(f"{url}/{multi_id}", headers=owner).json()
        assert len(history["turns"]) == 2
        assert any(not citation["available"] for citation in history["turns"][0]["citations"])
        assert (
            restarted.post(
                f"{url}/{multi_id}/turns", headers=owner, json={"question": "adaptive filter"}
            ).status_code
            == 409
        )


@pytest.mark.parametrize(
    ("source_id", "quote"),
    [
        ("S2", "The actual evidence."),
        ("S1", "An invented value of 94%."),
    ],
)
def test_unverified_reference_rejected(source_id: str, quote: str) -> None:
    source = Citation(
        source_id="S1",
        paper_id=1,
        document_id=2,
        title="P",
        page_number=7,
        chunk_id="chunk",
        start=4,
        end=25,
        quote="The actual evidence.",
    )
    selection = ModelAnswer.model_validate(
        {
            "status": "answered",
            "evidence": [{"source_id": source_id, "quote": quote}],
        }
    )
    with pytest.raises(AppError) as failure:
        resolved_citations(selection, [source])
    assert failure.value.code == "rag_invalid_citation"
