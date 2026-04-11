"""
LLM Client — Universal provider via LangChain, Mock as fallback.
Supports any OpenAI-compatible provider (OpenRouter, LM Studio, vLLM, etc.) by 
setting the LLM_API_BASE and LLM_API_KEY environment variables.

Set LLM_API_KEY in .env to talk to real models.
Leave it blank to use the deterministic mock (no API key needed).
"""
from __future__ import annotations

import asyncio
import logging
from typing import AsyncIterator, List, Optional

from ..config import get_settings
from .schemas import ChatMessage

logger = logging.getLogger(__name__)
settings = get_settings()


# ── Backoff helper ────────────────────────────────────────────────────────────

async def _backoff(attempt: int, base: float = 1.0, cap: float = 16.0) -> None:
    await asyncio.sleep(min(base * (2 ** attempt), cap))


# ── Helpers ───────────────────────────────────────────────────────────────────

def _to_lc_messages(system: str, messages: List[dict]):
    """Convert system prompt + dict history into LangChain message objects."""
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage  # type: ignore
    out = [SystemMessage(content=system)]
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if role == "user":
            out.append(HumanMessage(content=content))
        elif role in ("assistant", "ai"):
            out.append(AIMessage(content=content))
    return out


def _extract_content(raw) -> str:
    """Normalise LangChain response content (str or list of blocks)."""
    if isinstance(raw, str):
        return raw
    if isinstance(raw, list):
        return "".join(
            c.get("text", "") if isinstance(c, dict) else str(c)
            for c in raw
        )
    return str(raw)


# ── Universal OpenAI-Compatible adapter (OpenRouter, LM Studio, etc.) ─────────

class _UniversalAPIClient:
    """
    LangChain wrapper for any OpenAI-compatible API endpoint.
    Configurable via LLM_API_BASE and LLM_API_KEY.
    """

    def __init__(self) -> None:
        from langchain_openai import ChatOpenAI  # type: ignore
        
        # Use provided key or fall back to deprecated one
        api_key = settings.llm_api_key or settings.openrouter_api_key
        api_base = settings.llm_api_base or settings.openrouter_base_url
        model = settings.llm_model or settings.openrouter_model

        headers = {}
        if "openrouter.ai" in api_base.lower():
            headers = {
                "HTTP-Referer": "http://localhost:3000",
                "X-Title": "RA 1 Research Assistant One",
            }

        self._llm = ChatOpenAI(
            model=model,
            openai_api_key=api_key,
            openai_api_base=api_base,
            max_tokens=settings.llm_max_tokens,
            temperature=settings.llm_temperature,
            default_headers=headers,
            streaming=True,
        )

    def _llm_for(self, max_tokens: int, temperature: float):
        """Return a (possibly re-bound) LLM instance with overridden params."""
        if (
            max_tokens == settings.llm_max_tokens
            and temperature == settings.llm_temperature
        ):
            return self._llm
        return self._llm.bind(max_tokens=max_tokens, temperature=temperature)

    async def complete(
        self,
        system: str,
        messages: List[dict],
        max_tokens: int = settings.llm_max_tokens,
        temperature: float = settings.llm_temperature,
    ) -> str:
        llm = self._llm_for(max_tokens, temperature)
        lc_msgs = _to_lc_messages(system, messages)
        for attempt in range(3):
            try:
                resp = await llm.ainvoke(lc_msgs)
                return _extract_content(resp.content)
            except Exception as exc:
                logger.warning("API Attempt %d failed: %s", attempt + 1, exc)
                if attempt < 2:
                    await _backoff(attempt)
        raise RuntimeError("LLM Provider unavailable after 3 retries")

    async def stream(
        self,
        system: str,
        messages: List[dict],
        max_tokens: int = settings.llm_max_tokens,
        temperature: float = settings.llm_temperature,
    ) -> AsyncIterator[str]:
        llm = self._llm_for(max_tokens, temperature)
        lc_msgs = _to_lc_messages(system, messages)
        async for chunk in llm.astream(lc_msgs):
            text = _extract_content(chunk.content)
            if text:
                yield text


# ── Mock adapter (no API key required) ───────────────────────────────────────

class _MockClient:
    """Deterministic mock for development / CI — zero external calls."""

    _RESPONSES = {
        "plan": (
            '{"steps": [{"id": 1, "title": "Define requirements", "description": '
            '"Gather and clarify all project requirements", "tools": ["retrieval"], '
            '"dependencies": [], "estimated_minutes": 10}]}'
        ),
        "default": (
            "This is a mock response from RA 1 Research Assistant One. "
            "Set LLM_API_KEY and LLM_API_BASE in your .env to use real models."
        ),
    }

    async def complete(self, system: str, messages: List[dict], **_kw) -> str:
        last = messages[-1]["content"] if messages else ""
        if "plan" in system.lower() or "steps" in last.lower():
            return self._RESPONSES["plan"]
        return self._RESPONSES["default"]

    async def stream(self, system: str, messages: List[dict], **_kw) -> AsyncIterator[str]:
        text = await self.complete(system, messages)
        for word in text.split():
            yield word + " "
            await asyncio.sleep(0.02)


# ── Public LLM client ─────────────────────────────────────────────────────────

class LLMClient:
    """
    Routes to configured provider (OpenAI-compatible) when API key is set,
    otherwise falls back to the deterministic mock automatically.
    """

    def __init__(self) -> None:
        self._primary = self._build()

    def _build(self):
        has_key = settings.llm_api_key or settings.openrouter_api_key
        if settings.llm_provider != "mock" and has_key:
            try:
                return _UniversalAPIClient()
            except Exception as exc:
                logger.warning("Provider client init failed (%s) — using mock", exc)
        return _MockClient()

    async def complete(
        self,
        system: str,
        messages: List[dict],
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str:
        kw: dict = {}
        if max_tokens is not None:
            kw["max_tokens"] = max_tokens
        if temperature is not None:
            kw["temperature"] = temperature
        try:
            return await self._primary.complete(system, messages, **kw)
        except Exception as exc:
            logger.error("Primary LLM failed, falling back to mock: %s", exc)
            return await _MockClient().complete(system, messages, **kw)

    async def stream(
        self,
        system: str,
        messages: List[dict],
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> AsyncIterator[str]:
        kw: dict = {}
        if max_tokens is not None:
            kw["max_tokens"] = max_tokens
        if temperature is not None:
            kw["temperature"] = temperature
        try:
            async for chunk in self._primary.stream(system, messages, **kw):
                yield chunk
        except Exception as exc:
            logger.error("Primary LLM stream failed, falling back to mock: %s", exc)
            async for chunk in _MockClient().stream(system, messages, **kw):
                yield chunk

    @staticmethod
    def format_history(messages: List[ChatMessage], include_system: bool = False) -> List[dict]:
        out = []
        for m in messages:
            if m.role == "system" and not include_system:
                continue
            out.append({"role": m.role, "content": m.content})
        return out


# ── Singleton ─────────────────────────────────────────────────────────────────

_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    global _client
    if _client is None:
        _client = LLMClient()
    return _client
