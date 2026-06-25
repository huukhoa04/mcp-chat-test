"""Shared tool types used by both the MCP server and the chat client.

These are deliberately transport-agnostic: a ``Tool`` describes a callable tool
(name, description, JSON-schema parameters, render hints) and ``ToolCallResult``
is the envelope every invocation returns.

Render hints (``response_type`` / ``chart_type``) travel to the UI; only the
``data`` payload is forwarded to the LLM.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Literal, Optional

ResponseType = Literal["text", "table", "chart"]
ChartType = Literal["bar", "line", "pie", "scatter"]


@dataclass
class ToolCallResult:
    """Envelope returned by every tool call."""

    data: Any
    response_type: ResponseType = "text"
    chart_type: Optional[ChartType] = None

    def to_envelope(self) -> Dict[str, Any]:
        """Serialise to the dict shape carried as MCP ``structuredContent``."""
        return {
            "data": self.data,
            "response_type": self.response_type,
            "chart_type": self.chart_type,
        }

    @classmethod
    def from_envelope(cls, env: Dict[str, Any] | None) -> "ToolCallResult":
        env = env or {}
        return cls(
            data=env.get("data"),
            response_type=env.get("response_type", "text"),
            chart_type=env.get("chart_type"),
        )


@dataclass
class Tool:
    """Definition of a single callable tool."""

    name: str
    description: str
    parameters: Dict[str, Any]  # JSON schema (object)
    handler: Optional[Callable[[Dict[str, Any]], Any]] = None
    source: str = "builtin"  # "builtin" | "dynamic"
    response_type: ResponseType = "text"
    chart_type: Optional[ChartType] = None

    def input_schema(self) -> Dict[str, Any]:
        return self.parameters or {"type": "object", "properties": {}}
