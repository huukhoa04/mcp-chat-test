"""Entrypoint to run the MCP tool server on its own port.

    python -m src.mcp_server.run

Configurable via env: ``MCP_HOST`` (default 127.0.0.1), ``MCP_PORT`` (8765).
"""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

import uvicorn  # noqa: E402


def main() -> None:
    host = os.getenv("MCP_HOST", "127.0.0.1")
    port = int(os.getenv("MCP_PORT", "8765"))
    uvicorn.run("src.mcp_server.server:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
