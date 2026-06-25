"""Management API for dynamic MCP tools: validate, create, list, toggle, delete."""

from __future__ import annotations

import json
from typing import Any, Dict, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.db.sqlite import session_scope
from src.mcp_server.client import fetch_tools
from src.repos.mcp_func_repo import McpFuncRepo
from src.services.mcp_func import CodeValidationError, validate_code

router = APIRouter(prefix="/api/functions", tags=["mcp-functions"])

ResponseType = Literal["text", "table", "chart"]
ChartType = Literal["bar", "line", "pie", "scatter"]


class FunctionPayload(BaseModel):
    name: str = Field(pattern=r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$")
    description: str = ""
    parameters: Dict[str, Any] = Field(
        default_factory=lambda: {"type": "object", "properties": {}}
    )
    code: str
    response_type: ResponseType = "text"
    chart_type: ChartType | None = None


class ValidatePayload(BaseModel):
    code: str


def _serialize(fn) -> dict:
    return {
        "id": fn.id,
        "name": fn.name,
        "description": fn.description,
        "parameters": json.loads(fn.parameters or "{}"),
        "code": fn.code,
        "enabled": fn.enabled,
        "response_type": fn.response_type or "text",
        "chart_type": fn.chart_type,
        # Enabled dynamic tools are served live by the MCP server (DB-backed).
        "registered": bool(fn.enabled),
    }


@router.get("")
def list_functions() -> dict:
    with session_scope() as db:
        return {"functions": [_serialize(f) for f in McpFuncRepo(db).list()]}


@router.get("/registry")
def list_registry() -> dict:
    """Everything the chat model currently sees as callable tools.

    Queried live from the MCP server over the MCP protocol.
    """
    try:
        return {"tools": fetch_tools()}
    except Exception as exc:  # noqa: BLE001 - MCP server may be down
        raise HTTPException(
            status_code=503, detail=f"MCP server unreachable: {exc}"
        ) from exc


@router.post("/validate")
def validate(payload: ValidatePayload) -> dict:
    try:
        validate_code(payload.code)
    except CodeValidationError as exc:
        return {"valid": False, "error": str(exc)}
    return {"valid": True}


@router.post("")
def create_function(payload: FunctionPayload) -> dict:
    try:
        validate_code(payload.code)
    except CodeValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    with session_scope() as db:
        repo = McpFuncRepo(db)
        if repo.get_by_name(payload.name):
            raise HTTPException(status_code=409, detail="A function with that name exists")
        fn = repo.create(
            name=payload.name,
            description=payload.description,
            parameters=payload.parameters,
            code=payload.code,
            response_type=payload.response_type,
            chart_type=payload.chart_type,
        )
        db.flush()
        # No in-process registration: the MCP server serves this tool live
        # from the DB on its next list_tools/call_tool.
        return _serialize(fn)


@router.post("/{func_id}/toggle")
def toggle_function(func_id: int) -> dict:
    with session_scope() as db:
        repo = McpFuncRepo(db)
        fn = repo.get(func_id)
        if not fn:
            raise HTTPException(status_code=404, detail="not found")
        repo.set_enabled(fn, not fn.enabled)
        return _serialize(fn)


@router.delete("/{func_id}")
def delete_function(func_id: int) -> dict:
    with session_scope() as db:
        repo = McpFuncRepo(db)
        fn = repo.get(func_id)
        if not fn:
            raise HTTPException(status_code=404, detail="not found")
        repo.delete(fn)
        return {"deleted": func_id}
