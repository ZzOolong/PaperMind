import asyncio
import logging
import math
import re
from collections import Counter
from hashlib import sha256
from threading import RLock

import httpx

from app.core.config import Settings
from app.core.errors import AppError
from app.integrations.providers import get_embedding_provider

from .chunks import Slice

_document_locks = tuple(RLock() for _ in range(64))
logger = logging.getLogger(__name__)


def _lock_for(prefix: str):
    return _document_locks[int(prefix[6:10], 16) % len(_document_locks)]


def terms(text: str) -> list[str]:
    return [
        *re.findall(r"[a-z0-9]{2,}", text.lower()),
        *re.findall(r"[\u3400-\u9fff]", text),
        *re.findall(r"(?=([\u3400-\u9fff]{2}))", text),
    ]


class LexicalMockEmbedding:
    async def embed(self, texts):
        vectors = []
        for text in texts:
            vector = [0.0] * 1024
            for word, count in Counter(terms(text)).items():
                key = int.from_bytes(sha256(word.encode()).digest()[:4], "big")
                vector[key % len(vector)] += (1 if key & 1024 else -1) * (1 + math.log(count))
            vectors.append(vector)
        return vectors


async def embed(settings: Settings, texts: list[str]) -> list[list[float]]:
    if settings.embedding_provider == "mock":
        return await LexicalMockEmbedding().embed(texts)
    async with httpx.AsyncClient(trust_env=False, proxy=settings.ai_proxy_endpoint) as client:
        return await get_embedding_provider(settings, client).embed(texts)


def index_prefix(user_id: int, storage_key: str) -> str:
    return "pmrag-" + sha256(f"{user_id}:{storage_key}".encode()).hexdigest()[:20] + "-"


class VectorIndex:
    def __init__(self, settings: Settings) -> None:
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings

            self.client = chromadb.PersistentClient(
                path=str(settings.data_dir / "chroma"),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
        except Exception:
            raise AppError(
                503, "rag_index_unavailable", "The vector index is unavailable."
            ) from None
        self.settings = settings

    def remove(self, prefix: str, keep: str | None = None) -> None:
        with _lock_for(prefix):
            for collection in self.client.list_collections():
                name = collection if isinstance(collection, str) else collection.name
                if name.startswith(prefix) and name != keep:
                    self.client.delete_collection(name)

    def ensure(
        self,
        prefix: str,
        user_id: int,
        document_id: int,
        slices: list[Slice],
        *,
        rebuild: bool = False,
    ):
        settings = self.settings
        revision = sha256()
        revision.update(
            str(
                (
                    settings.embedding_provider,
                    settings.embedding_base_url,
                    settings.embedding_model,
                    "v1",
                )
            ).encode()
        )
        for chunk in slices:
            revision.update(chunk.chunk_id.encode())
        name = prefix + revision.hexdigest()[:24]
        with _lock_for(prefix):
            current = self.client.get_or_create_collection(
                name, embedding_function=None, metadata={"hnsw:space": "cosine"}
            )
            if not rebuild and current.count() == len(slices):
                return current

            staging_name = name + "-build"
            self.remove(staging_name)
            staging = self.client.create_collection(
                staging_name, embedding_function=None, metadata={"hnsw:space": "cosine"}
            )
            try:
                for offset in range(0, len(slices), 32):
                    batch = slices[offset : offset + 32]
                    vectors = asyncio.run(embed(settings, [chunk.text for chunk in batch]))
                    staging.upsert(
                        ids=[chunk.chunk_id for chunk in batch],
                        embeddings=vectors,
                        metadatas=[
                            {
                                "user_id": user_id,
                                "document_id": document_id,
                                "page_number": chunk.page_number,
                                "start": chunk.start,
                                "end": chunk.end,
                            }
                            for chunk in batch
                        ],
                    )
                self.client.delete_collection(name)
                staging.modify(name=name)
            except Exception:
                self.remove(staging_name)
                raise
            self.remove(prefix, keep=name)
            return staging

    def query(self, collection, user_id: int, document_id: int, vector: list[float], limit: int):
        result = collection.query(
            query_embeddings=[vector],
            n_results=limit,
            where={"$and": [{"user_id": user_id}, {"document_id": document_id}]},
            include=["distances"],
        )
        return list(zip(result["ids"][0], result["distances"][0], strict=True))


def discard_paper_index(settings: Settings, user_id: int, storage_key: str) -> None:
    if (settings.data_dir / "chroma").exists():
        try:
            VectorIndex(settings).remove(index_prefix(user_id, storage_key))
        except Exception as error:
            logger.warning("Could not remove a deleted paper index: %s", type(error).__name__)
