"""Backfill response_type and chart_type on MCP functions created before 002 migration."""

from __future__ import annotations

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from src.interfaces.base_seed import BaseSeed

# Maps existing function names → (response_type, chart_type)
RESPONSE_TYPES: dict[str, tuple[str, str | None]] = {
    "out_of_stock": ("table", None),
    "avg_price_by_category": ("chart", "bar"),
    "search_products": ("table", None),
    "products_by_category": ("table", None),
    "low_stock_alert": ("chart", "bar"),
    "price_range": ("table", None),
    # list_products is a builtin (not stored), but guard in case someone seeded it
    "list_products": ("table", None),
}


class ResponseTypeSeed(BaseSeed):
    version = "002_response_type_seed"

    def run(self, db: Session) -> None:
        for name, (rt, ct) in RESPONSE_TYPES.items():
            db.execute(
                text(
                    "UPDATE mcp_functions SET response_type = :rt, chart_type = :ct"
                    " WHERE name = :name"
                ),
                {"rt": rt, "ct": ct, "name": name},
            )
        db.flush()
