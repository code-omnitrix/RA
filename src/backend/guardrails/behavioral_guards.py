"""
Behavioral guardrails — Layer 3
Checks: agent loop sanity, refusal policy, rate limiting, audit logging.
"""
from __future__ import annotations

import json
import os
import time
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, Optional

from ..config import get_settings
from ..models.schemas import GuardrailCheck, GuardrailReport, GuardrailResult

settings = get_settings()

# ── In-memory rate limit store (use Redis in production) ──────────────────────
_rate_store: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"count": 0, "window_start": time.time(), "tool_calls": 0})


def check_loop_sanity(iteration_count: int, session_id: str) -> GuardrailCheck:
    """Prevent runaway agent loops exceeding max iteration cap."""
    if iteration_count >= settings.max_agent_iterations:
        return GuardrailCheck(
            name="loop_sanity",
            result=GuardrailResult.BLOCK,
            score=float(iteration_count),
            detail=f"Agent loop exceeded max iterations ({settings.max_agent_iterations})",
            action_taken="Loop terminated; partial result returned",
        )
    return GuardrailCheck(
        name="loop_sanity",
        result=GuardrailResult.PASS,
        score=float(iteration_count),
        detail=f"Iteration {iteration_count}/{settings.max_agent_iterations}",
    )


def check_rate_limit(user_id: str) -> GuardrailCheck:
    """Per-user rate limiting — RPM window."""
    now = time.time()
    store = _rate_store[user_id]

    # Reset window every 60 s
    if now - store["window_start"] > 60:
        store["count"] = 0
        store["window_start"] = now

    store["count"] += 1

    if store["count"] > settings.rate_limit_rpm:
        return GuardrailCheck(
            name="rate_limiter",
            result=GuardrailResult.BLOCK,
            score=float(store["count"]),
            detail=f"Rate limit exceeded: {store['count']} requests in 60 s (max {settings.rate_limit_rpm})",
            action_taken="Request queued; user notified",
        )
    return GuardrailCheck(
        name="rate_limiter",
        result=GuardrailResult.PASS,
        score=float(store["count"]),
        detail=f"Requests in window: {store['count']}/{settings.rate_limit_rpm}",
    )


def check_tool_call_budget(session_id: str, new_calls: int = 1) -> GuardrailCheck:
    """Per-session tool call budget."""
    store = _rate_store[session_id]
    store["tool_calls"] = store.get("tool_calls", 0) + new_calls

    if store["tool_calls"] > settings.rate_limit_tool_calls_per_session:
        return GuardrailCheck(
            name="tool_call_budget",
            result=GuardrailResult.WARN,
            score=float(store["tool_calls"]),
            detail=f"Tool call budget high: {store['tool_calls']}/{settings.rate_limit_tool_calls_per_session}",
            action_taken="Tool usage throttled",
        )
    return GuardrailCheck(
        name="tool_call_budget",
        result=GuardrailResult.PASS,
        score=float(store["tool_calls"]),
        detail=f"Tool calls: {store['tool_calls']}/{settings.rate_limit_tool_calls_per_session}",
    )


def write_audit_log(
    session_id: str,
    event_type: str,
    payload: Dict[str, Any],
    user_id: Optional[str] = None,
) -> None:
    """
    Append-only audit log.  Each line is a JSON object (JSONL format).
    In production, ship to Langfuse / Arize Phoenix.
    """
    entry = {
        "ts": datetime.utcnow().isoformat(),
        "session_id": session_id,
        "user_id": user_id,
        "event": event_type,
        "payload": payload,
    }
    log_path = settings.audit_log_path
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def run_behavioral_guardrails(
    session_id: str,
    user_id: str,
    iteration_count: int,
    new_tool_calls: int = 0,
) -> GuardrailReport:
    checks = [
        check_loop_sanity(iteration_count, session_id),
        check_rate_limit(user_id),
        check_tool_call_budget(session_id, new_tool_calls),
    ]

    blocked = any(c.result == GuardrailResult.BLOCK for c in checks)
    has_warn = any(c.result == GuardrailResult.WARN for c in checks)

    write_audit_log(
        session_id=session_id,
        event_type="behavioral_guardrail",
        payload={"iteration": iteration_count, "checks": [c.model_dump() for c in checks]},
        user_id=user_id,
    )

    if blocked:
        block_check = next(c for c in checks if c.result == GuardrailResult.BLOCK)
        return GuardrailReport(
            layer="behavioral",
            checks=checks,
            overall=GuardrailResult.BLOCK,
            blocked=True,
            refusal_message=block_check.detail,
        )

    overall = GuardrailResult.WARN if has_warn else GuardrailResult.PASS
    return GuardrailReport(layer="behavioral", checks=checks, overall=overall, blocked=False)
