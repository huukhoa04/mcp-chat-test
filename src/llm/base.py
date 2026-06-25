"""Provider-agnostic chat LLM interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List

SYSTEM_PROMPT = (
    "You are a helpful assistant with access to dynamically-registered tools. "
    "When a tool can answer the user's question (e.g. catalog or data lookups), "
    "call it instead of guessing. Summarise tool results in plain language."
)


@dataclass
class ToolCallTrace:
    name: str
    arguments: Dict[str, Any]
    result: Any


@dataclass
class ChatResult:
    text: str
    tool_calls: List[ToolCallTrace] = field(default_factory=list)


class ChatLLM(ABC):
    @abstractmethod
    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str = SYSTEM_PROMPT,
    ) -> ChatResult:
        """Run a chat turn with tool-calling. ``messages`` is the full history
        as ``{"role": "user"|"assistant", "content": str}`` dicts. Tools are
        discovered and invoked over MCP."""
        raise NotImplementedError
