"""
Safe math expression evaluator using Python's ast module.
No exec/eval — only numeric literals and safe operators are allowed.
"""
from __future__ import annotations

import ast
import math
import operator
from typing import Any

from .base_tool import BaseTool, ToolResult

_SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_SAFE_FUNCTIONS = {
    "abs": abs,
    "round": round,
    "sqrt": math.sqrt,
    "log": math.log,
    "log2": math.log2,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "pi": math.pi,
    "e": math.e,
    "ceil": math.ceil,
    "floor": math.floor,
    "factorial": math.factorial,
}


def _safe_eval(node: ast.AST) -> Any:
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name) and node.id in _SAFE_FUNCTIONS:
        return _SAFE_FUNCTIONS[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPERATORS:
        left = _safe_eval(node.left)
        right = _safe_eval(node.right)
        return _SAFE_OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPERATORS:
        operand = _safe_eval(node.operand)
        return _SAFE_OPERATORS[type(node.op)](operand)
    if isinstance(node, ast.Call):
        func = _safe_eval(node.func)
        if callable(func):
            args = [_safe_eval(a) for a in node.args]
            return func(*args)
    raise ValueError(f"Unsafe expression node: {ast.dump(node)}")


class CalculatorTool(BaseTool):
    name = "calculator"
    description = "Evaluate safe mathematical expressions. Supports +,-,*,/,**,%, sqrt, log, sin, cos, etc."

    async def run(self, expression: str) -> ToolResult:  # type: ignore[override]
        try:
            tree = ast.parse(expression.strip(), mode="eval")
            result = _safe_eval(tree)
            return ToolResult(
                tool_name=self.name,
                success=True,
                output=result,
                metadata={"expression": expression},
            )
        except ZeroDivisionError:
            return ToolResult(tool_name=self.name, success=False, error="Division by zero", output=None)
        except Exception as exc:
            return ToolResult(tool_name=self.name, success=False, error=str(exc), output=None)
