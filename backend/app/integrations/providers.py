import asyncio
import math
from collections.abc import Sequence
from hashlib import sha256

import httpx

from app.core.config import Settings
from app.integrations.ai import AIProviderError, ChatMessage, EmbeddingProvider, LLMProvider


class CompatibleAPI:
    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        key: str,
        model: str,
        timeout: float,
        retries: int,
    ) -> None:
        self.client = client
        self.base_url = base_url.rstrip("/")
        self.key = key
        self.model = model
        self.timeout = timeout
        self.retries = retries

    async def post(self, endpoint: str, **body) -> object:
        for attempt in range(self.retries + 1):
            try:
                async with asyncio.timeout(self.timeout):
                    response = await self.client.post(
                        f"{self.base_url}/{endpoint}",
                        json={"model": self.model, **body},
                        headers={"Authorization": f"Bearer {self.key}"},
                        timeout=self.timeout,
                        follow_redirects=False,
                    )
            except (TimeoutError, httpx.TimeoutException):
                code = "ai_timeout"
            except httpx.TransportError:
                code = "ai_provider_unavailable"
            else:
                if response.is_success:
                    try:
                        return response.json()
                    except ValueError:
                        raise AIProviderError("ai_provider_response") from None
                if response.status_code not in {408, 429, 500, 502, 503, 504}:
                    raise AIProviderError("ai_provider_rejected")
                code = "ai_provider_unavailable"
            if attempt < self.retries:
                await asyncio.sleep(0.25 * 2**attempt)
        raise AIProviderError(code)


class CompatibleLLM:
    def __init__(self, api: CompatibleAPI) -> None:
        self.api = api

    async def complete(self, messages: Sequence[ChatMessage]) -> str:
        data = await self.api.post("chat/completions", messages=list(messages))
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, TypeError, IndexError):
            raise AIProviderError("ai_provider_response") from None
        if not isinstance(content, str):
            raise AIProviderError("ai_provider_response")
        return content


class CompatibleEmbedding:
    def __init__(self, api: CompatibleAPI) -> None:
        self.api = api

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        data = await self.api.post("embeddings", input=list(texts))
        try:
            items = sorted(data["data"], key=lambda item: item["index"])
            vectors = [item["embedding"] for item in items]
            valid = [item["index"] for item in items] == list(range(len(texts))) and all(
                isinstance(vector, list)
                and vector
                and len(vector) == len(vectors[0])
                and all(type(value) in (int, float) and math.isfinite(value) for value in vector)
                for vector in vectors
            )
        except (KeyError, TypeError, ValueError, OverflowError):
            valid = False
        if not valid:
            raise AIProviderError("ai_provider_response")
        return [[float(value) for value in vector] for vector in vectors]


class MockEmbedding:
    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [
            [(value - 127.5) / 127.5 for value in sha256(text.encode()).digest()] for text in texts
        ]


def configured_api(
    settings: Settings, client: httpx.AsyncClient, *, embedding: bool = False
) -> CompatibleAPI:
    if embedding:
        provider, url, key, model = (
            settings.embedding_provider,
            settings.embedding_base_url,
            settings.embedding_api_key,
            settings.embedding_model,
        )
    else:
        provider, url, key, model = (
            settings.llm_provider,
            settings.llm_base_url,
            settings.llm_api_key,
            settings.llm_model,
        )
    if provider != "openai-compatible" or not (url and key and model):
        raise AIProviderError("ai_not_configured")
    return CompatibleAPI(
        client,
        str(url),
        key.get_secret_value(),
        model,
        settings.ai_timeout_seconds,
        settings.ai_retries,
    )


def get_llm_provider(settings: Settings, client: httpx.AsyncClient) -> LLMProvider:
    return CompatibleLLM(configured_api(settings, client))


def get_embedding_provider(settings: Settings, client: httpx.AsyncClient) -> EmbeddingProvider:
    if settings.embedding_provider == "mock":
        return MockEmbedding()
    return CompatibleEmbedding(configured_api(settings, client, embedding=True))
