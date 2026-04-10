"""
Pydantic schemas shared across the backend.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ── Enumerations ─────────────────────────────────────────────────────────────

class IntentType(str, Enum):
    QUERY = "QUERY"
    RESEARCH = "RESEARCH"
    PLAN_REQUIRED = "PLAN_REQUIRED"
    EXECUTION = "EXECUTION"


class AgentMode(str, Enum):
    SIMPLE = "SIMPLE"          # Direct retrieval
    DEEP = "DEEP"              # Full orchestration
    ADAPTIVE = "ADAPTIVE"      # Dynamic escalation


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class GuardrailResult(str, Enum):
    PASS = "pass"
    WARN = "warn"
    BLOCK = "block"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"


# ── Core message models ───────────────────────────────────────────────────────

class Citation(BaseModel):
    chunk_id: str
    source_title: str
    source_url: Optional[str] = None
    excerpt: str
    similarity: float
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM


class Claim(BaseModel):
    text: str
    citation: Optional[Citation] = None
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM
    verified: bool = False


class ChatMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    role: str  # "user" | "assistant" | "system"
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    citations: List[Citation] = []
    confidence: Optional[ConfidenceLevel] = None
    show_plan_button: bool = False
    intent_score: float = 0.0
    metadata: Dict[str, Any] = {}


# ── Guardrail schemas ─────────────────────────────────────────────────────────

class GuardrailCheck(BaseModel):
    name: str
    result: GuardrailResult
    score: Optional[float] = None
    detail: str = ""
    action_taken: str = ""


class GuardrailReport(BaseModel):
    layer: str  # "input" | "output" | "behavioral"
    checks: List[GuardrailCheck]
    overall: GuardrailResult
    blocked: bool = False
    refusal_message: Optional[str] = None


# ── Plan schemas ──────────────────────────────────────────────────────────────

class PlanStep(BaseModel):
    id: int
    title: str
    description: str
    tools: List[str] = []
    dependencies: List[int] = []          # step IDs this depends on
    estimated_minutes: int = 5
    status: StepStatus = StepStatus.PENDING
    output: Optional[str] = None
    critic_approved: bool = False


class ExecutionPlan(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    goal: str
    steps: List[PlanStep]
    total_estimated_minutes: int
    mode: AgentMode = AgentMode.DEEP
    created_at: datetime = Field(default_factory=datetime.utcnow)
    approved: bool = False


# ── Agent state schemas ───────────────────────────────────────────────────────

class AgentActivity(BaseModel):
    agent_name: str
    status: str         # "idle" | "running" | "complete" | "failed"
    current_action: str = ""
    tool_calls: List[str] = []
    guardrail_pass: Optional[bool] = None
    tokens_used: int = 0
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class OrchestratorState(BaseModel):
    session_id: str
    turn: int
    messages: List[ChatMessage]
    intent: IntentType = IntentType.QUERY
    intent_score: float = 0.0
    mode: AgentMode = AgentMode.SIMPLE
    active_agents: List[AgentActivity] = []
    plan: Optional[ExecutionPlan] = None
    retrieved_chunks: List[Dict[str, Any]] = []
    final_answer: str = ""
    guardrail_reports: List[GuardrailReport] = []
    faq_suggestions: List[str] = []
    iteration_count: int = 0
    error: Optional[str] = None
    excluded_sources: List[str] = []
    web_search: bool = False


# ── API request / response ────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str
    history: List[ChatMessage] = []
    execute_plan: bool = False
    approved_plan_id: Optional[str] = None
    excluded_sources: List[str] = []
    web_search: bool = False


class SSEEvent(BaseModel):
    event: str   # "delta" | "plan" | "agent_activity" | "faq" | "done" | "error"
    data: Any


class ConstructPlanRequest(BaseModel):
    session_id: str
    goal: str
    history: List[ChatMessage] = []


class ExecutePlanRequest(BaseModel):
    session_id: str
    plan_id: str
    plan: ExecutionPlan


# ── Retrieval schemas ─────────────────────────────────────────────────────────

class DocumentChunk(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content: str
    source_title: str
    source_url: Optional[str] = None
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = {}


class RetrievalResult(BaseModel):
    chunks: List[DocumentChunk]
    query: str
    similarity_scores: List[float]
