"""Migration manager: discovers, tracks, and runs migrations in version order."""

from __future__ import annotations

import importlib
import pkgutil
import logging
from pathlib import Path

from sqlalchemy import text

from src.db.sqlite import SessionLocal, engine
from src.interfaces.base_mig import BaseMigration

logger = logging.getLogger("mcp_chat.migrations")

_MIGRATIONS_PKG = "src.db.migrations"
_MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def _ensure_tracking_table() -> None:
    with engine.connect() as conn:
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY)"
        ))
        conn.commit()


# --------------------------------------------------------------------------- #
# Discovery
# --------------------------------------------------------------------------- #
def _discover() -> list[BaseMigration]:
    """Import every module in src/db/migrations/ and collect BaseMigration subclasses."""
    migrations: list[BaseMigration] = []
    for info in pkgutil.iter_modules([str(_MIGRATIONS_DIR)]):
        mod = importlib.import_module(f"{_MIGRATIONS_PKG}.{info.name}")
        for attr in vars(mod).values():
            if (
                isinstance(attr, type)
                and issubclass(attr, BaseMigration)
                and attr is not BaseMigration
                and hasattr(attr, "version")
            ):
                migrations.append(attr())
    return sorted(migrations, key=lambda m: m.version)


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def run_migrations() -> None:
    """Apply any pending migrations (idempotent — skips already-applied ones)."""
    _ensure_tracking_table()
    pending = _discover()
    if not pending:
        return

    with SessionLocal() as db:
        applied: set[str] = {
            row[0] for row in db.execute(text("SELECT version FROM schema_migrations"))
        }
        for mig in pending:
            if mig.version in applied:
                continue
            logger.info("Applying migration %s", mig.version)
            try:
                mig.up(db)
                db.execute(
                    text("INSERT INTO schema_migrations (version) VALUES (:v)"),
                    {"v": mig.version},
                )
                db.commit()
            except Exception:
                db.rollback()
                logger.exception("Migration %s failed — rolled back", mig.version)
                raise
