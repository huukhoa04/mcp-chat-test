"""Abstract base class every migration must implement."""

from __future__ import annotations

from abc import ABC, abstractmethod

from sqlalchemy.orm import Session


class BaseMigration(ABC):
    # Unique, sortable identifier — match the file prefix, e.g. "001_init".
    version: str

    @abstractmethod
    def up(self, db: Session) -> None:
        """Apply this migration."""
        raise NotImplementedError

    @abstractmethod
    def down(self, db: Session) -> None:
        """Roll back this migration (best-effort; may be a no-op)."""
        raise NotImplementedError
