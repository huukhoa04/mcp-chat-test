"""FastAPI application: chat + dynamic MCP tool registration."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # populate env before importing modules that read it

from fastapi import FastAPI  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from src.db.mig_manager import run_migrations  # noqa: E402
from src.db.seed_manager import run_seeds  # noqa: E402
from src.routes import api_router  # noqa: E402

logger = logging.getLogger("mcp_chat")
STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tools are no longer registered in-process: they are served by the separate
    # MCP server (`python -m src.mcp_server.run`) which reads the same DB.
    run_migrations()
    run_seeds()
    yield


app = FastAPI(title="MCP Chat Test", lifespan=lifespan)
app.include_router(api_router)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
