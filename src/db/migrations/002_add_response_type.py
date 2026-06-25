"""Add response_type and chart_type columns to mcp_functions."""

from __future__ import annotations

from sqlalchemy import text

from src.interfaces.base_mig import BaseMigration


class AddResponseTypeMigration(BaseMigration):
    version = "002_add_response_type"

    def up(self, _db) -> None:
        from src.db.sqlite import engine

        with engine.connect() as conn:
            existing = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(mcp_functions)"))
            }
            if "response_type" not in existing:
                conn.execute(text(
                    "ALTER TABLE mcp_functions ADD COLUMN response_type TEXT NOT NULL DEFAULT 'text'"
                ))
            if "chart_type" not in existing:
                conn.execute(text(
                    "ALTER TABLE mcp_functions ADD COLUMN chart_type TEXT"
                ))
            conn.commit()

    def down(self, _db) -> None:
        pass
