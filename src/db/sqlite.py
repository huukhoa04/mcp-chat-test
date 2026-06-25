"""SQLite engine / session management + first-run seeding."""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base, Product

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./mcp_chat.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    Base.metadata.create_all(engine)
    _seed_products()


def _seed_products() -> None:
    sample = [
        ("Mechanical Keyboard", "peripherals", 89.99, 25),
        ("Wireless Mouse", "peripherals", 39.50, 120),
        ("27\" 4K Monitor", "displays", 329.00, 14),
        ("USB-C Hub", "accessories", 24.99, 0),
        ("Noise-cancelling Headphones", "audio", 199.00, 8),
    ]
    with SessionLocal() as db:
        if db.scalar(select(Product).limit(1)) is not None:
            return
        db.add_all(
            Product(name=n, category=c, price=p, stock=s) for n, c, p, s in sample
        )
        db.commit()


@contextmanager
def session_scope() -> Iterator[Session]:
    """A short-lived read/write session used by repos and request handlers."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@contextmanager
def readonly_session() -> Iterator[Session]:
    """A session that is never committed. Handed to dynamic tool code so any
    accidental writes are rolled back."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()
