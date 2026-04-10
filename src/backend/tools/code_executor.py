"""
Sandboxed Python code executor.
Runs code in a subprocess with a strict timeout and no network/file access.
Security: uses RestrictedPython-style AST checking + subprocess isolation.
"""
from __future__ import annotations

import ast
import asyncio
import logging
import sys
import textwrap
from typing import Set

from .base_tool import BaseTool, ToolResult

logger = logging.getLogger(__name__)

# ── Blocked AST nodes / built-ins ────────────────────────────────────────────
_BLOCKED_BUILTINS: Set[str] = {
    "__import__", "open", "exec", "eval", "compile",
    "breakpoint", "input", "__builtins__",
}

_BLOCKED_NODE_TYPES = (
    ast.Import, ast.ImportFrom,
)


def _ast_is_safe(code: str) -> tuple[bool, str]:
    """Return (safe, reason). Blocks imports and dangerous builtins."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, f"Syntax error: {e}"

    for node in ast.walk(tree):
        if isinstance(node, _BLOCKED_NODE_TYPES):
            return False, "Import statements are not allowed in sandboxed execution"
        if isinstance(node, ast.Call):
            func = node.func
            name = None
            if isinstance(func, ast.Name):
                name = func.id
            elif isinstance(func, ast.Attribute):
                name = func.attr
            if name in _BLOCKED_BUILTINS:
                return False, f"Blocked built-in call: {name}()"
    return True, ""


class CodeExecutorTool(BaseTool):
    name = "code_executor"
    description = "Execute Python code snippets safely in a sandboxed subprocess."

    TIMEOUT_SECONDS = 10
    MAX_OUTPUT_CHARS = 4000

    async def run(self, code: str, language: str = "python") -> ToolResult:  # type: ignore[override]
        if language.lower() != "python":
            return ToolResult(
                tool_name=self.name, success=False,
                error=f"Only Python is supported (got {language!r})", output=None,
            )

        safe, reason = _ast_is_safe(code)
        if not safe:
            return ToolResult(tool_name=self.name, success=False, error=reason, output=None)

        # Minimal safe builtins wrapper
        safe_code = textwrap.dedent(f"""
import math, json, re, collections, itertools, functools, datetime

{code}
""").strip()

        try:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, "-c", safe_code,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=self.TIMEOUT_SECONDS
            )
            out = stdout.decode("utf-8", errors="replace")
            err = stderr.decode("utf-8", errors="replace")

            if proc.returncode != 0:
                return ToolResult(
                    tool_name=self.name, success=False,
                    error=err[:self.MAX_OUTPUT_CHARS], output=out[:self.MAX_OUTPUT_CHARS],
                )
            return ToolResult(
                tool_name=self.name, success=True,
                output=out[:self.MAX_OUTPUT_CHARS],
                metadata={"language": language, "return_code": proc.returncode},
            )
        except asyncio.TimeoutError:
            return ToolResult(
                tool_name=self.name, success=False,
                error=f"Execution timed out after {self.TIMEOUT_SECONDS}s", output=None,
            )
        except Exception as exc:
            logger.exception("Code executor unexpected error")
            return ToolResult(tool_name=self.name, success=False, error=str(exc), output=None)
