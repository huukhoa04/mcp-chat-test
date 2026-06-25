"""The actual MCP server.

Exposes the tool catalog over the **Streamable HTTP** transport using the
official ``mcp`` SDK low-level ``Server``. ``list_tools`` / ``call_tool`` are
wired to :mod:`src.mcp_server.tools`, which reads the live catalog from the DB.

The exported ``app`` is a Starlette ASGI application mounting the MCP endpoint
at ``/mcp`` — run it on its own port (see :mod:`src.mcp_server.run`).
"""

from __future__ import annotations

import contextlib
import logging
from typing import Any, Dict

import mcp.types as mt
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.applications import Starlette
from starlette.routing import Mount

from src.mcp_server import tools

logger = logging.getLogger("mcp_chat.server")

server: Server = Server(
    "mcp-chat-tools",
    instructions="Read-only catalog and data tools for the MCP Chat demo.",
)


@server.list_tools()
async def list_tools() -> list[mt.Tool]:
    return [
        mt.Tool(
            name=spec.name,
            description=spec.description,
            inputSchema=spec.input_schema(),
            # Surface render hints to any MCP client that cares to read them.
            # The field is aliased to the protocol's ``_meta`` key.
            **{
                "_meta": {
                    "response_type": spec.response_type,
                    "chart_type": spec.chart_type,
                    "source": spec.source,
                }
            },
        )
        for spec in tools.list_tool_specs()
    ]


@server.call_tool()
async def call_tool(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """Return the tool envelope as structured content.

    The dict is delivered to the client as ``CallToolResult.structuredContent``
    (with a JSON-text mirror in ``content``).
    """
    try:
        result = tools.invoke(name, arguments)
    except KeyError as exc:
        return {"data": {"error": str(exc)}, "response_type": "text", "chart_type": None}
    except Exception as exc:  # noqa: BLE001 - surface tool errors to the model
        logger.exception("Tool '%s' failed", name)
        return {
            "data": {"error": str(exc)},
            "response_type": "text",
            "chart_type": None,
        }
    return result.to_envelope()


# --------------------------------------------------------------------------- #
# Streamable HTTP ASGI app
# --------------------------------------------------------------------------- #

session_manager = StreamableHTTPSessionManager(
    app=server,
    stateless=True,
    json_response=True,
)


async def _handle_mcp(scope, receive, send) -> None:
    await session_manager.handle_request(scope, receive, send)


@contextlib.asynccontextmanager
async def _lifespan(_app: Starlette):
    # Ensure schema exists even if this process starts before the web app.
    from src.db.mig_manager import run_migrations

    run_migrations()
    async with session_manager.run():
        logger.info("MCP server ready (Streamable HTTP at /mcp)")
        yield


app = Starlette(
    routes=[Mount("/mcp", app=_handle_mcp)],
    lifespan=_lifespan,
)
