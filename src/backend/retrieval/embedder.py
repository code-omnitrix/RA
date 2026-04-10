"""
Embedder — generates dense embeddings via VoyageAI, OpenAI, or a fast mock.
"""
from __future__ import annotations

import hashlib
import math
import random
from typing import List

from ..config import get_settings

settings = get_settings()


def _mock_embed(text: str, dim: int = 1024) -> List[float]:
    """Deterministic pseudo-embedding based on text hash (for dev/testing)."""
    seed = int(hashlib.sha256(text.encode()).hexdigest(), 16) % (2 ** 32)
    rng = random.Random(seed)
    vec = [rng.gauss(0, 1) for _ in range(dim)]
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class Embedder:
    def __init__(self) -> None:
        self._provider = settings.embedding_provider

    async def embed(self, text: str) -> List[float]:
        if self._provider == "voyage" and settings.voyage_api_key:
            return await self._voyage_embed(text)
        if self._provider == "openai" and settings.openai_api_key:
            return await self._openai_embed(text)
        return _mock_embed(text, settings.embedding_dim)

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        if self._provider == "voyage" and settings.voyage_api_key:
            return await self._voyage_embed_batch(texts)
        if self._provider == "openai" and settings.openai_api_key:
            return [await self._openai_embed(t) for t in texts]
        return [_mock_embed(t, settings.embedding_dim) for t in texts]

    async def _voyage_embed(self, text: str) -> List[float]:
        import voyageai  # type: ignore
        client = voyageai.AsyncClient(api_key=settings.voyage_api_key)
        result = await client.embed([text], model=settings.embedding_model)
        return result.embeddings[0]

    async def _voyage_embed_batch(self, texts: List[str]) -> List[List[float]]:
        import voyageai  # type: ignore
        client = voyageai.AsyncClient(api_key=settings.voyage_api_key)
        result = await client.embed(texts, model=settings.embedding_model)
        return result.embeddings

    async def _openai_embed(self, text: str) -> List[float]:
        from openai import AsyncOpenAI  # type: ignore
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        resp = await client.embeddings.create(
            model="text-embedding-3-small", input=text
        )
        return resp.data[0].embedding

    @staticmethod
    def cosine_similarity(a: List[float], b: List[float]) -> float:
        return _cosine_similarity(a, b)


_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    global _embedder
    if _embedder is None:
        _embedder = Embedder()
    return _embedder
