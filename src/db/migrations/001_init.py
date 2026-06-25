"""Initial schema: all domain tables."""

from __future__ import annotations

from src.db.models import Base
from src.db.sqlite import engine
from src.interfaces.base_mig import BaseMigration


class InitMigration(BaseMigration):
    version = "001_init"

    def up(self, _db) -> None:
        Base.metadata.create_all(engine)

    def down(self, _db) -> None:
        Base.metadata.drop_all(engine)
