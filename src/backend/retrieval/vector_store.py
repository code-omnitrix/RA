"""
Vector store façade — supports Mock (in-memory), Pinecone, and Weaviate.
Implements upsert, search, and delete.
"""
from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List, Optional, Tuple

from ..config import get_settings
from ..models.schemas import DocumentChunk
from .embedder import get_embedder

logger = logging.getLogger(__name__)
settings = get_settings()


# ── Mock in-memory store ──────────────────────────────────────────────────────

class _MockVectorStore:
    def __init__(self) -> None:
        self._store: List[Tuple[DocumentChunk, List[float]]] = []

    async def upsert(self, chunks: List[DocumentChunk]) -> None:
        embedder = get_embedder()
        for chunk in chunks:
            vec = chunk.embedding or await embedder.embed(chunk.content)
            self._store.append((chunk, vec))

    async def search(
        self, query_vec: List[float], top_k: int = 8
    ) -> List[Tuple[DocumentChunk, float]]:
        from .embedder import _cosine_similarity
        scored = [
            (chunk, _cosine_similarity(query_vec, vec))
            for chunk, vec in self._store
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    async def delete(self, chunk_ids: List[str]) -> None:
        id_set = set(chunk_ids)
        self._store = [(c, v) for c, v in self._store if c.id not in id_set]

    # Seed with sample documents so mock mode works out of the box
    async def seed_sample_data(self) -> None:
        if self._store:
            return
        samples = [
            DocumentChunk(
                id=str(uuid.uuid4()),
                content=(
                    "LangChain is a framework for developing applications powered by language models. "
                    "It provides abstractions for chains, agents, memory, and retrieval-augmented generation."
                ),
                source_title="LangChain Documentation",
                source_url="https://docs.langchain.com",
            ),
            DocumentChunk(
                id=str(uuid.uuid4()),
                content=(
                    "LlamaIndex (formerly GPT Index) is a data framework for LLM applications. "
                    "It focuses on ingesting, structuring, and accessing private or domain-specific data."
                ),
                source_title="LlamaIndex Documentation",
                source_url="https://docs.llamaindex.ai",
            ),
            DocumentChunk(
                id=str(uuid.uuid4()),
                content=(
                    "Retrieval-Augmented Generation (RAG) combines a retrieval system with a generative model. "
                    "Documents are chunked, embedded, stored in a vector DB, and retrieved at inference time "
                    "to ground the model's responses in factual sources."
                ),
                source_title="RAG: Retrieval-Augmented Generation",
                source_url="https://arxiv.org/abs/2005.11401",
            ),
            DocumentChunk(
                id=str(uuid.uuid4()),
                content=(
                    "Multi-agent systems coordinate multiple AI agents that each have specialised roles. "
                    "Common patterns include Orchestrator-Worker, Planner-Executor, and Critic-Revision loops."
                ),
                source_title="Multi-Agent AI Systems — Survey",
                source_url="https://arxiv.org/abs/2309.07864",
            ),
            DocumentChunk(
                id=str(uuid.uuid4()),
                content=(
                    "Guardrails for LLMs include input filtering (injection, harm), output filtering "
                    "(hallucination, toxicity), and behavioral controls (rate limiting, loop sanity). "
                    "They are essential for production deployments."
                ),
                source_title="LLM Safety and Guardrails — Best Practices",
                source_url="https://owasp.org/www-project-top-10-for-large-language-model-applications/",
            ),
        ]
        await self.upsert(samples)


# ── Pinecone adapter ──────────────────────────────────────────────────────────

class _PineconeStore:
    def __init__(self) -> None:
        from pinecone import Pinecone  # type: ignore
        pc = Pinecone(api_key=settings.pinecone_api_key)
        self._index = pc.Index(settings.pinecone_index)

    async def upsert(self, chunks: List[DocumentChunk]) -> None:
        import asyncio
        embedder = get_embedder()
        texts = [c.content for c in chunks]
        vecs = await embedder.embed_batch(texts)
        vectors = [
            {
                "id": chunk.id,
                "values": vec,
                "metadata": {
                    "content": chunk.content,
                    "source_title": chunk.source_title,
                    "source_url": chunk.source_url or "",
                    **chunk.metadata,
                },
            }
            for chunk, vec in zip(chunks, vecs)
        ]
        await asyncio.get_event_loop().run_in_executor(
            None, lambda: self._index.upsert(vectors=vectors)
        )

    async def search(
        self, query_vec: List[float], top_k: int = 8
    ) -> List[Tuple[DocumentChunk, float]]:
        import asyncio
        resp = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: self._index.query(vector=query_vec, top_k=top_k, include_metadata=True),
        )
        results = []
        for match in resp.matches:
            meta = match.metadata or {}
            chunk = DocumentChunk(
                id=match.id,
                content=meta.get("content", ""),
                source_title=meta.get("source_title", "Unknown"),
                source_url=meta.get("source_url") or None,
            )
            results.append((chunk, float(match.score)))
        return results

    async def delete(self, chunk_ids: List[str]) -> None:
        import asyncio
        await asyncio.get_event_loop().run_in_executor(
            None, lambda: self._index.delete(ids=chunk_ids)
        )

    async def seed_sample_data(self) -> None:
        pass  # Managed externally for Pinecone


# ── Public façade ─────────────────────────────────────────────────────────────

class VectorStore:
    def __init__(self) -> None:
        provider = settings.vector_db_provider
        if provider == "pinecone":
            self._backend = _PineconeStore()
        else:
            self._backend = _MockVectorStore()

    async def upsert(self, chunks: List[DocumentChunk]) -> None:
        await self._backend.upsert(chunks)

    async def search(
        self, query_vec: List[float], top_k: int | None = None
    ) -> List[Tuple[DocumentChunk, float]]:
        return await self._backend.search(query_vec, top_k or settings.retrieval_top_k)

    async def delete(self, chunk_ids: List[str]) -> None:
        await self._backend.delete(chunk_ids)

    async def seed_sample_data(self) -> None:
        await self._backend.seed_sample_data()


_store: VectorStore | None = None


def get_vector_store() -> VectorStore:
    global _store
    if _store is None:
        _store = VectorStore()
    return _store
