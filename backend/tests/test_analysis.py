import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from test_library import fixture_pdf, owner_headers, upload

from app.analysis import service
from app.analysis.schemas import DIMENSIONS, MISSING
from app.core.config import Settings
from app.integrations.ai import AIProviderError
from app.integrations.providers import CompatibleAPI, CompatibleEmbedding, CompatibleLLM
from app.main import create_app


def test_mock_analysis_history_survives_app_restart(settings: Settings) -> None:
    settings = settings.model_copy(update={"llm_provider": "mock"})
    with TestClient(create_app(settings)) as client:
        owner = owner_headers(client)
        other = owner_headers(client, "other@example.com")
        paper = upload(client, owner, fixture_pdf()).json()
        url = f"/api/v1/papers/{paper['id']}/analyses"
        first = client.post(url, headers=owner)
        assert first.status_code == 202
        assert client.post(url, headers=other).status_code == 404
        assert client.get(url, headers=other).status_code == 404
        assert client.get(f"{url}/{first.json()['id']}", headers=other).status_code == 404
        second = client.post(url, headers=owner).json()
        assert second["id"] != first.json()["id"]
        scanned = upload(client, owner, fixture_pdf(scan=True)).json()
        rejected = client.post(f"/api/v1/papers/{scanned['id']}/analyses", headers=owner)
        assert rejected.status_code == 422
        assert rejected.json()["detail"]["code"] == "ai_no_text"

    with TestClient(create_app(settings)) as retried:
        history = retried.get(url, headers=owner).json()
        assert [record["id"] for record in history] == [second["id"], first.json()["id"]]
        record = retried.get(f"{url}/{second['id']}", headers=owner).json()
        assert record["status"] == "ready" and record["provider"] == "mock"
        assert set(record["result"]) == set(DIMENSIONS)
        assert record["result"]["network_architecture"] == MISSING
        assert record["result"]["limitations"] == MISSING


def test_segmented_analysis_verifies_quotes_and_repairs_only_once(monkeypatch) -> None:
    monkeypatch.setattr(service, "SEGMENT_CHARS", 320)
    first = "Our method uses an adaptive filter."
    second = "Our method separates the two measurements."

    class Provider:
        calls = 0

        async def complete(self, messages):
            self.calls += 1
            assert len(messages) == 2
            if self.calls == 1:
                return "invalid JSON"
            pages = json.loads(messages[-1]["content"])["pages"]
            assert sum(len(item["text"]) for item in pages) <= 320
            item = pages[0]
            result = dict.fromkeys(DIMENSIONS, MISSING)
            quote = first if item["page"] == 1 else second
            result["core_method"] = [{"page": item["page"], "quote": quote}]
            return json.dumps(result)

    provider = Provider()
    rows = [(1, first + " a" * 130), (3, second + " b" * 130)]
    result = asyncio.run(service.analyse(provider, rows))
    assert provider.calls == 3
    assert [item.page for item in result.core_method] == [1, 3]


def test_unsupported_evidence_fails_after_two_calls() -> None:
    class Provider:
        calls = 0

        async def complete(self, messages):
            self.calls += 1
            result = dict.fromkeys(DIMENSIONS, MISSING)
            result["innovations"] = [{"page": 1, "quote": "Invented numerical improvements."}]
            return json.dumps(result)

    provider = Provider()
    with pytest.raises(AIProviderError, match="ai_invalid_analysis"):
        asyncio.run(service.analyse(provider, [(1, "Documented source text.")]))
    assert provider.calls == 2


def test_provider_contract_retries_and_restores_embedding_order() -> None:
    attempts = []

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer fixture-key"
        assert json.loads(request.content)["model"] == "fixture-model"
        if request.url.path.endswith("/embeddings"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"index": 1, "embedding": [2.0]},
                        {"index": 0, "embedding": [1.0]},
                    ]
                },
            )
        assert request.url.path == "/v1/chat/completions"
        attempts.append(request.url.path)
        if len(attempts) == 1:
            return httpx.Response(429)
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    async def verify():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            api = CompatibleAPI(
                client, "https://fixture.example/v1", "fixture-key", "fixture-model", 2, 1
            )
            assert await CompatibleLLM(api).complete([{"role": "user", "content": "JSON"}]) == "{}"
            assert await CompatibleEmbedding(api).embed(["a", "b"]) == [[1.0], [2.0]]

    asyncio.run(verify())
    assert len(attempts) == 2
