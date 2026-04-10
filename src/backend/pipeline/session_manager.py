"""
Session manager — lightweight in-memory session store.
Production: back with Redis (TTL-based expiry).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Dict, Optional

from ..models.schemas import ChatMessage, IntentType, OrchestratorState

_SESSION_TTL_MINUTES = 60
_sessions: Dict[str, OrchestratorState] = {}
_last_access: Dict[str, datetime] = {}


def get_or_create_session(session_id: Optional[str] = None) -> OrchestratorState:
    sid = session_id or str(uuid.uuid4())
    _evict_stale()

    if sid in _sessions:
        _last_access[sid] = datetime.utcnow()
        return _sessions[sid]

    state = OrchestratorState(session_id=sid, turn=0, messages=[])
    _sessions[sid] = state
    _last_access[sid] = datetime.utcnow()
    return state


def save_session(state: OrchestratorState) -> None:
    _sessions[state.session_id] = state
    _last_access[state.session_id] = datetime.utcnow()


def get_session(session_id: str) -> Optional[OrchestratorState]:
    _evict_stale()
    state = _sessions.get(session_id)
    if state:
        _last_access[session_id] = datetime.utcnow()
    return state


def _evict_stale() -> None:
    now = datetime.utcnow()
    stale = [
        sid for sid, ts in _last_access.items()
        if now - ts > timedelta(minutes=_SESSION_TTL_MINUTES)
    ]
    for sid in stale:
        _sessions.pop(sid, None)
        _last_access.pop(sid, None)
