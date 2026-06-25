"""LLM provider factory."""

from __future__ import annotations

from functools import lru_cache

from src.llm.base import ChatLLM
from src.llm.gemini import GeminiLLM


@lru_cache(maxsize=1)
def get_llm() -> ChatLLM:
    """Return the process-wide chat LLM (Gemini)."""
    return GeminiLLM()
