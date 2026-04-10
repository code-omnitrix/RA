"""
Retriever — orchestrates embed → search → rerank → citation mapping.
"""
from __future__ import annotations

import logging
from typing import List, Tuple

from ..config import get_settings
from ..models.schemas import Citation, ConfidenceLevel, DocumentChunk, RetrievalResult
from .embedder import get_embedder
from .vector_store import get_vector_store

logger = logging.getLogger(__name__)
settings = get_settings()


def _score_to_confidence(score: float) -> ConfidenceLevel:
    if score >= settings.confidence_high:
        return ConfidenceLevel.HIGH
    if score >= settings.confidence_medium:
        return ConfidenceLevel.MEDIUM
    return ConfidenceLevel.LOW


def _rerank(
    hits: List[Tuple[DocumentChunk, float]], query: str, top_k: int
) -> List[Tuple[DocumentChunk, float]]:
    """
    Simple cross-encoder-style rerank: re-score based on keyword overlap.
    Production: swap with Cohere Rerank or a cross-encoder model.
    """
    query_tokens = set(query.lower().split())
    reranked = []
    for chunk, score in hits:
        tokens = set(chunk.content.lower().split())
        overlap = len(query_tokens & tokens) / max(len(query_tokens), 1)
        combined = 0.7 * score + 0.3 * overlap
        reranked.append((chunk, combined))
    reranked.sort(key=lambda x: x[1], reverse=True)
    return reranked[:top_k]


class Retriever:
    async def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        rerank: bool = True,
    ) -> RetrievalResult:
        k = top_k or settings.retrieval_top_k
        rerank_k = settings.rerank_top_k

        embedder = get_embedder()
        store = get_vector_store()

        query_vec = await embedder.embed(query)
        hits = await store.search(query_vec, top_k=k)

        if not hits:
            logger.debug("Vector store returned no hits for query: %r", query)
            return RetrievalResult(
                chunks=[], query=query, similarity_scores=[]
            )

        if rerank:
            hits = _rerank(hits, query, rerank_k)

        # Filter below minimum similarity threshold
        above_threshold = [
            (chunk, score)
            for chunk, score in hits
            if score >= settings.min_citation_similarity
        ]
        # If nothing passes the threshold (common with mock embeddings),
        # fall back to returning the top results anyway so the system is usable.
        if not above_threshold and hits:
            above_threshold = hits[:settings.rerank_top_k]

        chunks = [c for c, _ in above_threshold]
        scores = [s for _, s in above_threshold]
        return RetrievalResult(chunks=chunks, query=query, similarity_scores=scores)

    @staticmethod
    def build_citations(result: RetrievalResult) -> List[Citation]:
        citations = []
        for chunk, score in zip(result.chunks, result.similarity_scores):
            citations.append(
                Citation(
                    chunk_id=chunk.id,
                    source_title=chunk.source_title,
                    source_url=chunk.source_url,
                    excerpt=chunk.content[:300],
                    similarity=round(score, 4),
                    confidence=_score_to_confidence(score),
                )
            )
        return citations

    @staticmethod
    def build_context(result: RetrievalResult, max_chars: int = 6000) -> str:
        """Format retrieved chunks as a context block for the LLM prompt."""
        parts = []
        total = 0
        for i, (chunk, score) in enumerate(zip(result.chunks, result.similarity_scores), 1):
            snippet = f"[Source {i}: {chunk.source_title}]\n{chunk.content}"
            if total + len(snippet) > max_chars:
                break
            parts.append(snippet)
            total += len(snippet)
        return "\n\n".join(parts)


_retriever: Retriever | None = None


def get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
    return _retriever
