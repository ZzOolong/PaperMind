import pytest
from fastapi.testclient import TestClient
from test_library import owner_headers, upload
from test_rag import paper_pdf

from app.core.config import Settings
from app.core.errors import AppError
from app.main import create_app
from app.research.compare import validate_judgment
from app.research.schemas import ComparisonJudgment, Fact

API = "/api/v1"


def add_pdf(client: TestClient, headers: dict, title: str, evidence: str) -> int:
    response = upload(client, headers, paper_pdf(title, evidence), f"{title}.pdf")
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_comparison_reuses_analysis_preserves_evidence_and_exports(settings: Settings) -> None:
    settings = settings.model_copy(update={"llm_provider": "mock"})
    path = f"{API}/comparisons"
    with TestClient(create_app(settings)) as client:
        owner = owner_headers(client)
        foreign = owner_headers(client, "other@example.com")
        first = add_pdf(
            client, owner, "Paper A", "Our method uses a neural network with two layers."
        )
        second = add_pdf(client, owner, "Paper B", "Our method uses a linear adaptive filter.")
        outsider = add_pdf(client, foreign, "Private", "Our method uses private input data.")
        payload = {"paper_ids": [first, second]}
        assert client.post(f"{path}/check", headers=owner, json=payload).json() == {
            "missing_paper_ids": [first, second]
        }
        assert client.post(path, headers=owner, json=payload).status_code == 409
        assert (
            client.post(path, headers=owner, json={"paper_ids": [first, outsider]}).status_code
            == 404
        )
        assert (
            client.post(path, headers=owner, json={"paper_ids": [first, first]}).status_code == 422
        )
        saved_analyses = []
        for paper_id in (first, second):
            analysis = client.post(f"{API}/papers/{paper_id}/analyses", headers=owner)
            assert analysis.status_code == 202, analysis.text
            saved_analyses.append(analysis.json()["id"])
        result = client.post(path, headers=owner, json=payload)
        assert result.status_code == 201, result.text
        item = result.json()
        assert [paper["analysis_id"] for paper in item["result"]["papers"]] == saved_analyses
        assert {fact["page"] for fact in item["result"]["facts"]} == {2}
        assert item["result"]["observations"]
        detail = f"{path}/{item['id']}"
        assert client.get(f"{detail}/export", headers=foreign).status_code == 404

    with TestClient(create_app(settings)) as client:
        assert client.get(path, headers=owner).json()[0]["id"] == item["id"]
        saved = client.get(detail, headers=owner).json()
        assert saved == item
        markdown = client.get(f"{detail}/export", headers=owner)
        assert (
            markdown.status_code == 200 and "attachment" in markdown.headers["content-disposition"]
        )
        assert all(
            token in markdown.text
            for token in (
                "原文事实",
                "综合总结与归纳",
                "Paper A",
                "Paper B",
                "第 2 页",
                "linear adaptive",
            )
        )


def test_notes_crud_filters_and_exports(client: TestClient) -> None:
    owner = owner_headers(client)
    another = owner_headers(client, "other@example.com")
    first = add_pdf(client, owner, "A & B", "Evidence on the second page.")
    tag = client.post(f"{API}/tags", headers=owner, json={"name": "方法"}).json()["id"]
    private_tag = client.post(f"{API}/tags", headers=another, json={"name": "Private"}).json()["id"]
    note = {
        "paper_id": first,
        "page_number": 2,
        "title": "复习",
        "content": "正文笔记",
        "favorite": True,
        "tag_ids": [tag],
    }
    notes = f"{API}/notes"
    assert client.post(notes, headers=owner, json={**note, "page_number": 3}).status_code == 422
    assert (
        client.post(notes, headers=owner, json={**note, "tag_ids": [private_tag]}).status_code
        == 404
    )
    assert client.post(notes, headers=another, json=note).status_code == 404
    response = client.post(notes, headers=owner, json=note)
    assert response.status_code == 201, response.text
    saved = response.json()
    assert saved["tags"] == [{"id": tag, "name": "方法"}]
    filters = {"paper_id": first, "favorite": True, "tag_id": tag}
    assert client.get(notes, headers=owner, params=filters).json() == [saved]
    path = f"{notes}/{saved['id']}"
    assert client.delete(path, headers=another).status_code == 404
    update = {
        "title": "新标题",
        "content": "修订后的 Markdown **全文**",
        "page_number": 1,
        "favorite": True,
        "tag_ids": [tag],
    }
    assert client.put(path, headers=owner, json=update).json()["page_number"] == 1
    export = client.get(f"{notes}/export", headers=owner, params=filters)
    assert all(value in export.text for value in ("新标题", "**全文**", "页码：1", "方法", "A & B"))
    assert "reading-notes.md" in export.headers["content-disposition"]
    bib = client.post(f"{API}/exports/bibtex", headers=owner, json={"paper_ids": [first]})
    assert bib.text == "@misc{papermind1,\n  title = {A \\& B}\n}\n"
    assert bib.headers["content-disposition"].endswith('"references.bib"')
    assert (
        client.post(
            f"{API}/exports/bibtex", headers=another, json={"paper_ids": [first]}
        ).status_code
        == 404
    )
    assert client.delete(path, headers=owner).status_code == 204
    assert client.get(path, headers=owner).status_code == 404


def test_comparison_rejects_unverified_model_references() -> None:
    facts = [
        Fact(id="F1", paper_id=1, dimension="metrics", page=7, quote="accuracy"),
        Fact(id="F2", paper_id=2, dimension="training_method", page=2, quote="training"),
    ]
    judgment = ComparisonJudgment.model_validate(
        {
            "observations": [
                {"dimension": "metrics", "relation": "different_focus", "fact_ids": ["F1", "F2"]}
            ]
        }
    )
    with pytest.raises(AppError) as rejected:
        validate_judgment(judgment, facts)
    assert rejected.value.code == "comparison_invalid"
