"""Chat HTTP API."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.services import chat_service

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    session_id: int | None = None
    message: str


@router.post("")
def post_message(req: ChatRequest) -> dict:
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="message must not be empty")
    try:
        return chat_service.send_message(req.session_id, req.message)
    except RuntimeError as exc:  # e.g. missing API key
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/sessions")
def get_sessions() -> dict:
    return {"sessions": chat_service.list_sessions()}


@router.get("/sessions/{session_id}")
def get_session(session_id: int) -> dict:
    return {"messages": chat_service.get_history(session_id)}
