"""SQLAlchemy models.

The domain models in this module double as the *context* that is exposed to
dynamically-registered MCP tools. When a user submits tool code from the UI, the
names declared here (e.g. ``Product``) are injected into the tool's namespace so
the tool can query them with a read-only session. See
``src/services/mcp_func.py`` for the validation/registration pipeline.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# --------------------------------------------------------------------------- #
# Sample domain data. Dynamic tools are meant to read from these tables.
# --------------------------------------------------------------------------- #
class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    category: Mapped[str] = mapped_column(String(60), index=True)
    price: Mapped[float] = mapped_column(Float, default=0.0)
    stock: Mapped[int] = mapped_column(Integer, default=0)


# --------------------------------------------------------------------------- #
# Chat persistence
# --------------------------------------------------------------------------- #
class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200), default="New chat")
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ChatMessage.id",
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(20))  # user | assistant | tool
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    session: Mapped[ChatSession] = relationship(back_populates="messages")


# --------------------------------------------------------------------------- #
# Dynamically-registered MCP tools (user-submitted)
# --------------------------------------------------------------------------- #
class McpFunction(Base):
    __tablename__ = "mcp_functions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    # JSON-schema (object) describing the tool parameters.
    parameters: Mapped[str] = mapped_column(Text, default='{"type": "object", "properties": {}}')
    # Raw python body submitted from the UI.
    code: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(default=True)
    # Render hint for the UI: "text" | "table" | "chart"
    response_type: Mapped[str] = mapped_column(String(16), default="text")
    # Only meaningful when response_type == "chart": "bar" | "line" | "pie" | "scatter"
    chart_type: Mapped[str | None] = mapped_column(String(16), nullable=True, default=None)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# Models exposed to dynamic tool code (read context).
MODEL_CONTEXT = {
    "Product": Product,
    "ChatSession": ChatSession,
    "ChatMessage": ChatMessage,
}
