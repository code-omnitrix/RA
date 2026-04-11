"""Abstract base class for all RA 1 Research Assistant One tools."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from pydantic import BaseModel


class ToolResult(BaseModel):
    tool_name: str
    success: bool
    output: Any
    error: Optional[str] = None
    metadata: Dict[str, Any] = {}


class BaseTool(ABC):
    name: str = "base"
    description: str = ""

    @abstractmethod
    async def run(self, **kwargs: Any) -> ToolResult:
        ...

    def __repr__(self) -> str:
        return f"<Tool name={self.name!r}>"
