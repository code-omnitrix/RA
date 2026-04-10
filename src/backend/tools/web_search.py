"""
Web search tool backed by Tavily.
Falls back to a mock response when the API key is absent.
"""
from __future__ import annotations

import logging
from typing import Any, List

from ..config import get_settings
from .base_tool import BaseTool, ToolResult

logger = logging.getLogger(__name__)
settings = get_settings()


class WebSearchTool(BaseTool):
    name = "web_search"
    description = "Search the web for up-to-date information on a topic."

    async def run(self, query: str, max_results: int | None = None) -> ToolResult:  # type: ignore[override]
        if not settings.web_search_enabled:
            return ToolResult(tool_name=self.name, success=False, error="Web search disabled", output=[])

        k = max_results or settings.search_max_results

        # ── Live Tavily search ────────────────────────────────────────────────
        if settings.tavily_api_key:
            try:
                from tavily import AsyncTavilyClient  # type: ignore
                client = AsyncTavilyClient(api_key=settings.tavily_api_key)
                resp = await client.search(query, max_results=k)
                results: List[dict] = resp.get("results", [])
                return ToolResult(
                    tool_name=self.name,
                    success=True,
                    output=results,
                    metadata={"query": query, "source": "tavily", "count": len(results)},
                )
            except Exception as exc:
                logger.warning("Tavily search failed: %s — falling back to mock", exc)

        # ── Mock fallback ─────────────────────────────────────────────────────
        mock_results = [
            {
                "title": f"[Mock] Search result {i + 1} for: {query}",
                "url": f"https://example.com/result-{i + 1}",
                "content": (
                    f"This is a mock search result for the query '{query}'. "
                    "Configure TAVILY_API_KEY to get real results."
                ),
                "score": 0.9 - i * 0.1,
            }
            for i in range(min(k, 3))
        ]
        return ToolResult(
            tool_name=self.name,
            success=True,
            output=mock_results,
            metadata={"query": query, "source": "mock", "count": len(mock_results)},
        )
