"""Persistence for user-submitted MCP functions."""

from __future__ import annotations

import json
from typing import Any, Dict

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models import McpFunction


class McpFuncRepo:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self) -> list[McpFunction]:
        return list(self.db.scalars(select(McpFunction).order_by(McpFunction.id)).all())

    def get(self, func_id: int) -> McpFunction | None:
        return self.db.get(McpFunction, func_id)

    def get_by_name(self, name: str) -> McpFunction | None:
        return self.db.scalar(select(McpFunction).where(McpFunction.name == name))

    def create(
        self,
        name: str,
        description: str,
        parameters: Dict[str, Any],
        code: str,
        response_type: str = "text",
        chart_type: str | None = None,
    ) -> McpFunction:
        fn = McpFunction(
            name=name,
            description=description,
            parameters=json.dumps(parameters),
            code=code,
            response_type=response_type,
            chart_type=chart_type,
        )
        self.db.add(fn)
        self.db.flush()
        return fn

    def set_enabled(self, fn: McpFunction, enabled: bool) -> McpFunction:
        fn.enabled = enabled
        self.db.flush()
        return fn

    def delete(self, fn: McpFunction) -> None:
        self.db.delete(fn)
        self.db.flush()
