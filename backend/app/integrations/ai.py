from collections.abc import Sequence
from typing import Literal, Protocol, TypedDict


class ChatMessage(TypedDict):
    role: Literal["system", "user", "assistant"]
    content: str


class AIProviderError(Exception):
    """Provider failure that callers can translate to a safe API response."""


class LLMProvider(Protocol):
    async def complete(self, messages: Sequence[ChatMessage]) -> str: ...


class EmbeddingProvider(Protocol):
    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one vector per input in input order."""
        ...
