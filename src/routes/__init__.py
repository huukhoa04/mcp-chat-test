"""Aggregates all HTTP routers."""

from __future__ import annotations

from fastapi import APIRouter

from src.routes.api.chat_route import router as chat_router
from src.routes.api.mcp_func_route import router as mcp_func_router
from src.routes.api.system_route import router as system_router

api_router = APIRouter()
api_router.include_router(chat_router)
api_router.include_router(mcp_func_router)
api_router.include_router(system_router)
