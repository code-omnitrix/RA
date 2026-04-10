"""
Retrieval Agent — wraps the retriever as an agent so orchestrator can invoke it.
Also performs web search fallback when vector DB results are sparse.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from ..models.schemas import OrchestratorState
from ..retrieval import get_retriever
from ..tools import WebSearchTool
from .base_agent import BaseAgent

logger = logging.getLogger(__name__)

_web_search = WebSearchTool()



class RetrievalAgent(BaseAgent):
    name = "retrieval"

    async def run(self, state: OrchestratorState, **kwargs: Any) -> OrchestratorState:
        query = kwargs.get("query") or (
            state.messages[-1].content if state.messages else ""
        )

        activity = self._activity("running", f"Retrieving: {query[:60]}")
        activity.started_at = datetime.utcnow()
        state.active_agents.append(activity)

        retriever = get_retriever()
        result = await retriever.retrieve(query)

        # Supplement with web search if vector DB returns few results
        if len(result.chunks) < 2:
            logger.debug("Sparse vector results — augmenting with web search")
            web_result = await _web_search.run(query=query)
            if web_result.success:
                for item in web_result.output:
                    state.retrieved_chunks.append({
                        "id": f"web_{hash(item.get('url', ''))}",
                        "content": item.get("content", ""),
                        "source_title": item.get("title", "Web"),
                        "source_url": item.get("url"),
                        "similarity": item.get("score", 0.7),
                    })

        # Store chunks in orchestrator state
        for chunk, score in zip(result.chunks, result.similarity_scores):
            state.retrieved_chunks.append({
                "id": chunk.id,
                "content": chunk.content,
                "source_title": chunk.source_title,
                "source_url": chunk.source_url,
                "similarity": score,
            })

        citations = retriever.build_citations(result)
        context = retriever.build_context(result)

        # Attach to state
        if citations and state.messages:
            # Citations will be added to the final message in the orchestrator
            state.messages[-1].citations.extend(citations)

        state.active_agents[-1].status = "complete"
        state.active_agents[-1].finished_at = datetime.utcnow()

        return state, context  # type: ignore[return-value]
