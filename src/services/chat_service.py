"""Chat orchestration: history + LLM tool-calling + persistence."""

from __future__ import annotations

from typing import Any, Dict, List

from src.db.sqlite import session_scope
from src.llm import get_llm
from src.llm.base import SYSTEM_PROMPT
from src.mcp_server import ToolCallResult
from src.repos.chat_repo import ChatRepo


def list_sessions() -> List[Dict[str, Any]]:
    with session_scope() as db:
        return [
            {"id": s.id, "title": s.title, "created_at": s.created_at.isoformat()}
            for s in ChatRepo(db).list_sessions()
        ]


def get_history(session_id: int) -> List[Dict[str, Any]]:
    with session_scope() as db:
        return [
            {"role": m.role, "content": m.content}
            for m in ChatRepo(db).get_messages(session_id)
        ]


def _serialize_tool_call(tc) -> Dict[str, Any]:
    r = tc.result
    if isinstance(r, ToolCallResult):
        return {
            "name": tc.name,
            "arguments": tc.arguments,
            "result": r.data,
            "response_type": r.response_type,
            "chart_type": r.chart_type,
        }
    # Fallback for any non-envelope result (error dicts, etc.)
    return {
        "name": tc.name,
        "arguments": tc.arguments,
        "result": r,
        "response_type": "text",
        "chart_type": None,
    }


def send_message(session_id: int | None, text: str) -> Dict[str, Any]:
    """Persist the user message, run the LLM with the live tool registry, persist
    and return the assistant reply."""
    with session_scope() as db:
        repo = ChatRepo(db)
        if session_id is None or repo.get_session(session_id) is None:
            session = repo.create_session(title=text[:50] or "New chat")
            session_id = session.id
        repo.add_message(session_id, "user", text)
        history = [
            {"role": m.role, "content": m.content}
            for m in repo.get_messages(session_id)
            if m.role in ("user", "assistant")
        ]

    llm = get_llm()
    result = llm.chat(history, system_prompt=SYSTEM_PROMPT)

    with session_scope() as db:
        ChatRepo(db).add_message(session_id, "assistant", result.text)

    return {
        "session_id": session_id,
        "reply": result.text,
        "tool_calls": [_serialize_tool_call(tc) for tc in result.tool_calls],
    }
