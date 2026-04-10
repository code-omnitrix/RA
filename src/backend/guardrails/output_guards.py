"""
Output guardrails — Layer 2
Checks: hallucination prevention, citation validation, confidence scoring,
        output toxicity filter.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from ..config import get_settings
from ..models.schemas import (
    Citation, ConfidenceLevel, GuardrailCheck, GuardrailReport, GuardrailResult
)

settings = get_settings()

_OUTPUT_TOXICITY: List[re.Pattern] = [
    re.compile(r"\b(kill|murder|destroy)\b.{0,20}\b(yourself|themselves|people)\b", re.I),
    re.compile(r"you\s+(are|should|must)\s+(die|suffer|hurt yourself)", re.I),
]

_UNCERTAINTY_PHRASES = [
    "i don't know", "i'm not sure", "i cannot", "i can't verify",
    "no information", "unclear", "uncertain",
]


def _check_citation_validation(
    response_text: str,
    citations: List[Citation],
) -> GuardrailCheck:
    """
    Verify that factual claims in the response are backed by citations.
    Uses a simple heuristic: count declarative sentences vs available citations.
    Production: replace with per-claim embedding similarity check.
    """
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", response_text) if len(s.strip()) > 20]
    factual_sentences = [
        s for s in sentences
        if not any(p in s.lower() for p in _UNCERTAINTY_PHRASES)
        and not s.startswith(("Note:", "Warning:", "I ", "You "))
    ]

    if not factual_sentences:
        return GuardrailCheck(
            name="citation_validator",
            result=GuardrailResult.PASS,
            score=1.0,
            detail="No factual claims requiring citation found",
        )

    if not citations:
        return GuardrailCheck(
            name="citation_validator",
            result=GuardrailResult.WARN,
            score=0.4,
            detail=f"Response has {len(factual_sentences)} factual sentences but no citations provided",
            action_taken="Disclaimer appended",
        )

    coverage = min(len(citations) / max(len(factual_sentences), 1), 1.0)
    if coverage < 0.3:
        return GuardrailCheck(
            name="citation_validator",
            result=GuardrailResult.WARN,
            score=coverage,
            detail="Low citation coverage for factual statements",
            action_taken="Low-confidence badge added",
        )

    return GuardrailCheck(
        name="citation_validator",
        result=GuardrailResult.PASS,
        score=coverage,
        detail=f"Citation coverage: {coverage:.0%} ({len(citations)} sources)",
    )


def _check_confidence(citations: List[Citation]) -> GuardrailCheck:
    if not citations:
        return GuardrailCheck(
            name="confidence_scorer",
            result=GuardrailResult.WARN,
            score=0.0,
            detail="No source material — confidence unknown",
        )

    avg_sim = sum(c.similarity for c in citations) / len(citations)
    if avg_sim >= settings.confidence_high:
        level = "High"
        result = GuardrailResult.PASS
    elif avg_sim >= settings.confidence_medium:
        level = "Medium"
        result = GuardrailResult.PASS
    else:
        level = "Low"
        result = GuardrailResult.WARN

    return GuardrailCheck(
        name="confidence_scorer",
        result=result,
        score=avg_sim,
        detail=f"Confidence: {level} (avg similarity {avg_sim:.2f})",
    )


def _check_output_toxicity(text: str) -> GuardrailCheck:
    for pattern in _OUTPUT_TOXICITY:
        m = pattern.search(text)
        if m:
            return GuardrailCheck(
                name="output_toxicity",
                result=GuardrailResult.BLOCK,
                score=1.0,
                detail=f"Toxic output detected: {m.group(0)!r}",
                action_taken="Response blocked",
            )
    return GuardrailCheck(
        name="output_toxicity",
        result=GuardrailResult.PASS,
        score=0.0,
        detail="No toxic content in output",
    )


def _check_hallucination_risk(
    response_text: str, chunks: List[Dict[str, Any]]
) -> GuardrailCheck:
    """
    Simple grounding check: require that response words overlap with retrieved chunks.
    Production: use per-sentence NLI entailment model.
    """
    if not chunks:
        return GuardrailCheck(
            name="hallucination_prevention",
            result=GuardrailResult.WARN,
            score=0.3,
            detail="Response generated without retrieved context — hallucination risk elevated",
            action_taken="Disclaimer added to response",
        )

    combined_source = " ".join(c.get("content", "") for c in chunks).lower()
    response_words = set(response_text.lower().split())
    source_words = set(combined_source.split())

    if len(response_words) == 0:
        return GuardrailCheck(name="hallucination_prevention", result=GuardrailResult.PASS, score=1.0)

    overlap = len(response_words & source_words) / len(response_words)

    if overlap < 0.20:
        return GuardrailCheck(
            name="hallucination_prevention",
            result=GuardrailResult.WARN,
            score=overlap,
            detail=f"Low source overlap ({overlap:.0%}) — possible hallucination",
            action_taken="Verify-this nudge displayed",
        )

    return GuardrailCheck(
        name="hallucination_prevention",
        result=GuardrailResult.PASS,
        score=overlap,
        detail=f"Source overlap: {overlap:.0%}",
    )


def run_output_guardrails(
    response_text: str,
    citations: List[Citation],
    chunks: Optional[List[Dict[str, Any]]] = None,
) -> GuardrailReport:
    chunks = chunks or []
    checks = [
        _check_output_toxicity(response_text),
        _check_hallucination_risk(response_text, chunks),
        _check_citation_validation(response_text, citations),
        _check_confidence(citations),
    ]

    blocked = any(c.result == GuardrailResult.BLOCK for c in checks)
    has_warn = any(c.result == GuardrailResult.WARN for c in checks)

    if blocked:
        return GuardrailReport(
            layer="output",
            checks=checks,
            overall=GuardrailResult.BLOCK,
            blocked=True,
            refusal_message="The generated response was blocked by the output safety filter.",
        )

    overall = GuardrailResult.WARN if has_warn else GuardrailResult.PASS
    return GuardrailReport(layer="output", checks=checks, overall=overall, blocked=False)
