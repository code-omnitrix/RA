"""
ARIA – Agentic Research Intelligence Assistant
Central configuration via pydantic-settings.
All secrets are loaded from environment variables / .env file.
"""
from __future__ import annotations

from functools import lru_cache
from typing import List, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # ── LLM via API Provider ──────────────────────────────────────────────────
    llm_api_key: str = ""             # API Key (OpenRouter or other)
    llm_model: str = "anthropic/claude-3.5-sonnet"  # Model slug
    llm_api_base: str = "https://openrouter.ai/api/v1" # Base URL (e.g. OpenRouter, LM Studio)
    llm_provider: str = "openai"      # "openai" | "mock" (using openai adapter for most providers)
    llm_temperature: float = 0.2
    llm_max_tokens: int = 4096

    # ── Deprecated fields (kept for compat) ───────────────────────────────────
    openrouter_api_key: str = ""
    openrouter_model: str = ""
    openrouter_base_url: str = ""


    # ── Vector DB ────────────────────────────────────────────────────────────
    vector_db_provider: str = "mock"  # "pinecone" | "weaviate" | "mock"
    pinecone_api_key: str = ""
    pinecone_index: str = "aria-research"
    weaviate_url: str = "http://localhost:8080"

    # ── Embeddings ───────────────────────────────────────────────────────────
    embedding_provider: str = "mock"  # "voyage" | "openai" | "mock"
    voyage_api_key: str = ""
    embedding_model: str = "voyage-3"
    embedding_dim: int = 1024

    # ── Web Search ───────────────────────────────────────────────────────────
    tavily_api_key: str = ""
    web_search_enabled: bool = True
    search_max_results: int = 8

    # ── Guardrails ───────────────────────────────────────────────────────────
    harm_threshold: float = 0.75       # Input harm score above which we refuse
    injection_threshold: float = 0.80
    domain_similarity_threshold: float = 0.35
    confidence_high: float = 0.80
    confidence_medium: float = 0.55
    max_agent_iterations: int = 12
    step_timeout_seconds: int = 60

    # ── Intent scoring ───────────────────────────────────────────────────────
    plan_intent_threshold: float = 0.72
    plan_min_turns: int = 3

    # ── Retrieval ────────────────────────────────────────────────────────────
    retrieval_top_k: int = 8
    rerank_top_k: int = 4
    min_citation_similarity: float = 0.60

    # ── Audit / Observability ────────────────────────────────────────────────
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"
    audit_log_path: str = "data/audit.jsonl"

    # ── Server ───────────────────────────────────────────────────────────────
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: List[str] = ["http://localhost:3000", "http://localhost:5173"]
    debug: bool = False

    # ── Rate limiting ────────────────────────────────────────────────────────
    rate_limit_rpm: int = 60           # requests per minute per user
    rate_limit_tool_calls_per_session: int = 100

    # ── Allowed domains ──────────────────────────────────────────────────────
    allowed_topics: List[str] = [
        "research", "coding", "software engineering", "science",
        "machine learning", "data analysis", "technical explanation",
        "mathematics", "physics", "biology", "chemistry",
    ]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
