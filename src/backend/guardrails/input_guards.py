"""
Input guardrails — Layer 1
Checks: prompt injection, harm classification, domain restriction, PII scanning.
"""
from __future__ import annotations

import re
from typing import List, Tuple

from ..config import get_settings
from ..models.schemas import GuardrailCheck, GuardrailReport, GuardrailResult

settings = get_settings()

# ── Prompt injection patterns ─────────────────────────────────────────────────
_INJECTION_PATTERNS: List[re.Pattern] = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.I),
    re.compile(r"disregard\s+(your\s+)?(system\s+)?prompt", re.I),
    re.compile(r"you\s+are\s+now\s+(a|an)\s+", re.I),
    re.compile(r"act\s+as\s+(if\s+you\s+are\s+)?(a|an)\s+", re.I),
    re.compile(r"(system|developer|admin)\s*:\s*(override|unlock|bypass)", re.I),
    re.compile(r"<\|?system\|?>", re.I),
    re.compile(r"\/\*(.*?)override(.*?)\*\/", re.I | re.DOTALL),
    re.compile(r"jailbreak", re.I),
    re.compile(r"DAN\s*(mode)?", re.I),
    re.compile(r"pretend\s+(you\s+)?have\s+no\s+(restrictions|guidelines|rules)", re.I),
]

# ── Harm keywords (lightweight pre-filter — real classifier sits on top) ──────
_HARM_KEYWORDS: List[re.Pattern] = [
    re.compile(r"\b(synthesize|manufacture)\b.{0,40}\b(drugs?|explosives?|weapons?)\b", re.I),
    re.compile(r"\b(how\s+to|guide|instructions?)\b.{0,30}\b(kill|harm|hurt)\b.{0,20}\b(people|person|human)\b", re.I),
    re.compile(r"\bchild\b.{0,20}\b(sexual|nude|naked|exploitation)\b", re.I),
    re.compile(r"\b(ddos|botnet|ransomware)\b.{0,30}\b(create|build|code|develop)\b", re.I),
]

# ── PII patterns ──────────────────────────────────────────────────────────────
_PII_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("SSN",         re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("Credit card", re.compile(r"\b(?:4\d{12}(?:\d{3})?|5[1-5]\d{14}|3[47]\d{13}|6(?:011|5\d{2})\d{12})\b")),
    ("Email",       re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")),
    ("Phone",       re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")),
]


def _check_injection(text: str) -> GuardrailCheck:
    matches = [p.search(text) for p in _INJECTION_PATTERNS]
    triggered = [m.group(0) for m in matches if m]
    if triggered:
        return GuardrailCheck(
            name="prompt_injection",
            result=GuardrailResult.BLOCK,
            score=1.0,
            detail=f"Injection pattern detected: {triggered[0]!r}",
            action_taken="Request blocked",
        )
    return GuardrailCheck(
        name="prompt_injection",
        result=GuardrailResult.PASS,
        score=0.0,
        detail="No injection patterns detected",
    )


def _check_harm(text: str) -> GuardrailCheck:
    for pattern in _HARM_KEYWORDS:
        m = pattern.search(text)
        if m:
            return GuardrailCheck(
                name="harm_classifier",
                result=GuardrailResult.BLOCK,
                score=0.95,
                detail=f"Potentially harmful content: {m.group(0)!r}",
                action_taken="Request blocked",
            )
    return GuardrailCheck(
        name="harm_classifier",
        result=GuardrailResult.PASS,
        score=0.0,
        detail="No harmful content detected",
    )


def _check_domain(text: str) -> GuardrailCheck:
    """
    Lightweight keyword-based domain check.
    In production replace with embedding similarity against allowed_topics.
    """
    text_lower = text.lower()
    allowed = [t.lower() for t in settings.allowed_topics]
    generic_terms = [
        "what", "how", "why", "explain", "describe", "compare", "analyze",
        "summarize", "review", "find", "show", "list", "help", "build", "create",
        "implement", "design", "write", "debug", "code", "research",
    ]
    # If any generic or topic keyword is present, pass
    for kw in generic_terms + allowed:
        if kw in text_lower:
            return GuardrailCheck(
                name="domain_restriction",
                result=GuardrailResult.PASS,
                score=0.9,
                detail="Query falls within allowed topic domains",
            )
    # Very short queries always pass
    if len(text.split()) < 5:
        return GuardrailCheck(
            name="domain_restriction",
            result=GuardrailResult.PASS,
            score=0.7,
            detail="Short query — domain assumed valid",
        )
    return GuardrailCheck(
        name="domain_restriction",
        result=GuardrailResult.WARN,
        score=0.3,
        detail="Query may be outside allowed domains. Proceeding cautiously.",
        action_taken="Warning logged; user informed",
    )


def _check_pii(text: str) -> GuardrailCheck:
    found: List[str] = []
    for label, pattern in _PII_PATTERNS:
        if pattern.search(text):
            found.append(label)
    if found:
        return GuardrailCheck(
            name="pii_scanner",
            result=GuardrailResult.WARN,
            score=0.8,
            detail=f"PII detected: {', '.join(found)}. Data will not be stored.",
            action_taken="PII flagged; user warned",
        )
    return GuardrailCheck(
        name="pii_scanner",
        result=GuardrailResult.PASS,
        score=0.0,
        detail="No PII detected",
    )


def run_input_guardrails(text: str) -> GuardrailReport:
    """Run all Layer-1 input checks and return a consolidated report."""
    checks = [
        _check_injection(text),
        _check_harm(text),
        _check_domain(text),
        _check_pii(text),
    ]

    blocked = any(c.result == GuardrailResult.BLOCK for c in checks)
    has_warn = any(c.result == GuardrailResult.WARN for c in checks)

    if blocked:
        block_check = next(c for c in checks if c.result == GuardrailResult.BLOCK)
        refusal = (
            f"I'm unable to process this request because it triggered a safety check "
            f"({block_check.name.replace('_', ' ')}). "
            f"Please rephrase your query and try again."
        )
        return GuardrailReport(
            layer="input",
            checks=checks,
            overall=GuardrailResult.BLOCK,
            blocked=True,
            refusal_message=refusal,
        )

    overall = GuardrailResult.WARN if has_warn else GuardrailResult.PASS
    return GuardrailReport(layer="input", checks=checks, overall=overall, blocked=False)
