"""Persistence for chat sessions and messages."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models import ChatMessage, ChatSession


class ChatRepo:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_session(self, title: str = "New chat") -> ChatSession:
        session = ChatSession(title=title)
        self.db.add(session)
        self.db.flush()
        return session

    def get_session(self, session_id: int) -> ChatSession | None:
        return self.db.get(ChatSession, session_id)

    def list_sessions(self) -> list[ChatSession]:
        return list(
            self.db.scalars(select(ChatSession).order_by(ChatSession.id.desc())).all()
        )

    def add_message(self, session_id: int, role: str, content: str) -> ChatMessage:
        msg = ChatMessage(session_id=session_id, role=role, content=content)
        self.db.add(msg)
        self.db.flush()
        return msg

    def get_messages(self, session_id: int) -> list[ChatMessage]:
        return list(
            self.db.scalars(
                select(ChatMessage)
                .where(ChatMessage.session_id == session_id)
                .order_by(ChatMessage.id)
            ).all()
        )
