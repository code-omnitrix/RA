"""Abstract base for all RA 1 Research Assistant One agents."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, AsyncIterator, Dict, Optional

from ..models.schemas import AgentActivity, OrchestratorState


class BaseAgent(ABC):
    name: str = "base"

    def _activity(self, status: str, action: str = "") -> AgentActivity:
        return AgentActivity(
            agent_name=self.name,
            status=status,
            current_action=action,
            started_at=datetime.utcnow(),
        )

    @abstractmethod
    async def run(self, state: OrchestratorState, **kwargs: Any) -> OrchestratorState:
        """Execute agent logic and return updated state."""
        ...

    async def stream(
        self, state: OrchestratorState, **kwargs: Any
    ) -> AsyncIterator[str]:
        """Optional streaming variant — yields text deltas."""
        updated = await self.run(state, **kwargs)
        yield updated.final_answer
