"""Tool catalog backing the MCP server.

The SQLite database is the single source of truth shared between the web app
(which registers / toggles dynamic tools) and this MCP server process. Tool
*specs* are therefore (re)built from the DB on every ``list_tools`` so the live
catalog always reflects the current set of enabled functions — no cross-process
registry syncing required.

Two tool sources:
  * builtin   - defined in code here, always available
  * dynamic   - user-submitted ``McpFunction`` rows, compiled on demand
"""

from __future__ import annotations

import datetime as dt
import json
from typing import Any, Dict, List

from sqlalchemy import select

from src.db.models import Product
from src.db.sqlite import readonly_session, session_scope
from src.mcp_server.types import Tool, ToolCallResult
from src.repos.mcp_func_repo import McpFuncRepo
from src.services.mcp_func import build_handler

# --------------------------------------------------------------------------- #
# Builtin tools
# --------------------------------------------------------------------------- #


def _current_time(_args: Dict[str, Any]) -> Dict[str, Any]:
    now = dt.datetime.now(dt.timezone.utc)
    return {"utc": now.isoformat(), "epoch": int(now.timestamp())}


def _list_products(args: Dict[str, Any]) -> Dict[str, Any]:
    category = args.get("category")
    with readonly_session() as db:
        stmt = select(Product)
        if category:
            stmt = stmt.where(Product.category == category)
        rows = db.scalars(stmt).all()
        return {
            "products": [
                {
                    "id": p.id,
                    "name": p.name,
                    "category": p.category,
                    "price": p.price,
                    "stock": p.stock,
                }
                for p in rows
            ]
        }


BUILTIN_TOOLS: List[Tool] = [
    Tool(
        name="current_time",
        description="Get the current UTC date and time.",
        parameters={"type": "object", "properties": {}},
        handler=_current_time,
        source="builtin",
        response_type="text",
    ),
    Tool(
        name="list_products",
        description="List products in the catalog, optionally filtered by category.",
        parameters={
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "description": "Optional category filter, e.g. 'peripherals'.",
                }
            },
        },
        handler=_list_products,
        source="builtin",
        response_type="table",
    ),
]

_BUILTIN_BY_NAME = {t.name: t for t in BUILTIN_TOOLS}


# --------------------------------------------------------------------------- #
# Catalog assembly
# --------------------------------------------------------------------------- #


def _dynamic_specs() -> List[Tool]:
    """Build lightweight specs (no handler) for enabled DB functions."""
    specs: List[Tool] = []
    with session_scope() as db:
        for fn in McpFuncRepo(db).list():
            if not fn.enabled:
                continue
            try:
                parameters = json.loads(fn.parameters or "{}")
            except json.JSONDecodeError:
                parameters = {"type": "object", "properties": {}}
            specs.append(
                Tool(
                    name=fn.name,
                    description=fn.description or "",
                    parameters=parameters,
                    handler=None,
                    source="dynamic",
                    response_type=fn.response_type or "text",
                    chart_type=fn.chart_type or None,
                )
            )
    return specs


def list_tool_specs() -> List[Tool]:
    """All currently-exposed tools: builtins first, then enabled dynamic ones."""
    return list(BUILTIN_TOOLS) + _dynamic_specs()


def _envelope(raw: Any, response_type: str, chart_type: str | None) -> ToolCallResult:
    # Force JSON-serialisability so the payload survives transport to the LLM/UI.
    data = json.loads(json.dumps(raw, default=str))
    return ToolCallResult(
        data=data,
        response_type=response_type,  # type: ignore[arg-type]
        chart_type=chart_type,  # type: ignore[arg-type]
    )


def invoke(name: str, arguments: Dict[str, Any] | None = None) -> ToolCallResult:
    """Execute a tool by name and return its envelope.

    Builtins run their in-code handler; dynamic tools are compiled from their
    stored (validated) code on demand. Raises ``KeyError`` for unknown tools.
    """
    args = arguments or {}

    builtin = _BUILTIN_BY_NAME.get(name)
    if builtin is not None:
        raw = builtin.handler(args)  # type: ignore[misc]
        return _envelope(raw, builtin.response_type, builtin.chart_type)

    # Dynamic: read the row, then build + run the handler outside the read txn.
    with session_scope() as db:
        fn = McpFuncRepo(db).get_by_name(name)
        if fn is None or not fn.enabled:
            raise KeyError(f"Unknown tool '{name}'")
        code = fn.code
        response_type = fn.response_type or "text"
        chart_type = fn.chart_type or None

    handler = build_handler(name, code)
    raw = handler(args)
    return _envelope(raw, response_type, chart_type)
