"""Seed manager: discovers and runs seeds in version order."""

from __future__ import annotations

import importlib
import pkgutil
import logging
from pathlib import Path

from sqlalchemy import text

from src.db.sqlite import SessionLocal, engine
from src.interfaces.base_seed import BaseSeed

logger = logging.getLogger("mcp_chat.seeds")

_SEEDS_PKG = "src.db.seeds"
_SEEDS_DIR = Path(__file__).parent / "seeds"


def _ensure_tracking_table() -> None:
    with engine.connect() as conn:
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS seed_history (version TEXT PRIMARY KEY)"
        ))
        conn.commit()


# --------------------------------------------------------------------------- #
# Discovery
# --------------------------------------------------------------------------- #
def _discover() -> list[BaseSeed]:
    seeds: list[BaseSeed] = []
    for info in pkgutil.iter_modules([str(_SEEDS_DIR)]):
        if info.name.startswith("_"):
            continue
        mod = importlib.import_module(f"{_SEEDS_PKG}.{info.name}")
        for attr in vars(mod).values():
            if (
                isinstance(attr, type)
                and issubclass(attr, BaseSeed)
                and attr is not BaseSeed
                and hasattr(attr, "version")
            ):
                seeds.append(attr())
    return sorted(seeds, key=lambda s: s.version)


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def run_seeds() -> None:
    """Run every seed that hasn't been applied yet."""
    _ensure_tracking_table()
    pending = _discover()
    if not pending:
        return

    with SessionLocal() as db:
        applied: set[str] = {
            row[0] for row in db.execute(text("SELECT version FROM seed_history"))
        }
        for seed in pending:
            if seed.version in applied:
                continue
            logger.info("Running seed %s", seed.version)
            try:
                seed.run(db)
                db.execute(
                    text("INSERT INTO seed_history (version) VALUES (:v)"),
                    {"v": seed.version},
                )
                db.commit()
            except Exception:
                db.rollback()
                logger.exception("Seed %s failed — rolled back", seed.version)
                raise
