"""MCP client helpers used by the chat LLM to wire in the remote tool server."""

from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from typing import Any, Dict, List

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from src.mcp_server.types import ToolCallResult


def mcp_url() -> str:
    return os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8765/mcp")


@asynccontextmanager
async def mcp_session():
    """Open an initialised MCP client session against the tool server."""
    async with streamablehttp_client(mcp_url()) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


def result_to_envelope(result: Any) -> ToolCallResult:
    """Extract our ``ToolCallResult`` envelope from an MCP ``CallToolResult``."""
    structured = getattr(result, "structuredContent", None)
    if structured:
        return ToolCallResult.from_envelope(structured)
    # Fallback: stitch any text content together as the payload.
    text_parts = [
        getattr(block, "text", "")
        for block in getattr(result, "content", []) or []
        if getattr(block, "type", None) == "text"
    ]
    return ToolCallResult(data="".join(text_parts), response_type="text")


async def _fetch_tools_async() -> List[Dict[str, Any]]:
    async with mcp_session() as session:
        listed = await session.list_tools()
        return [
            {
                "name": t.name,
                "description": t.description or "",
                "source": (t.meta or {}).get("source", "builtin") if t.meta else "builtin",
                "response_type": (t.meta or {}).get("response_type", "text") if t.meta else "text",
                "chart_type": (t.meta or {}).get("chart_type") if t.meta else None,
            }
            for t in listed.tools
        ]


def fetch_tools() -> List[Dict[str, Any]]:
    """Synchronous snapshot of the live MCP tool catalog (for the web API)."""
    return asyncio.run(_fetch_tools_async())
