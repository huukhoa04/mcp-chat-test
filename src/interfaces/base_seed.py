"""Abstract base class every seed must implement."""

from __future__ import annotations

from abc import ABC, abstractmethod

from sqlalchemy.orm import Session


class BaseSeed(ABC):
    # Unique, sortable identifier — match the file prefix, e.g. "001_init_seed".
    version: str

    @abstractmethod
    def run(self, db: Session) -> None:
        """Insert seed data. Must be idempotent (safe to run more than once)."""
        raise NotImplementedError
