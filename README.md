# mcp-chat-test

A small FastAPI playground: a Gemini-powered chat that calls tools exposed by a
**real MCP server** (Model Context Protocol, Streamable HTTP transport) running
as its own process. Users submit read-only Python from the UI; the code is
validated and persisted to SQLite, and the MCP server serves it live so the chat
model — acting as an **MCP client** — can call it.

## Architecture

```
┌─────────────┐   HTTP/JSON    ┌──────────────────┐
│  Web app    │  /api/chat     │  Browser UI      │
│  :8000      │◀──────────────▶│  (chat + tools)  │
│ (FastAPI)   │                └──────────────────┘
│             │
│  Gemini     │   MCP (Streamable HTTP)
│  MCP client │──────────────────────────┐
└──────┬──────┘                          ▼
       │                         ┌──────────────────┐
       │  shared SQLite          │  MCP tool server │
       └────────────────────────▶│  :8765  /mcp     │
                                 │  list_tools /    │
                                 │  call_tool       │
                                 └──────────────────┘
```

The SQLite DB is the single source of truth. The web app writes tool definitions;
the MCP server (re)reads them on every `list_tools`/`call_tool`, so there is no
cross-process registry to keep in sync.

## Run (two processes)

```bash
uv sync
echo "GEMINI_API_KEY=..." >> .env   # or edit .env

# Terminal 1 — MCP tool server (port 8765)
uv run python -m src.mcp_server.run

# Terminal 2 — web app (port 8000)
uv run python main.py
```

Open http://127.0.0.1:8000 — chat on the left, tool registration on the right.
Configure the wiring via `.env`: `MCP_HOST`, `MCP_PORT`, `MCP_SERVER_URL`.

## How dynamic tools work

1. **UI** submits `name`, `description`, JSON-schema `parameters`, and a Python
   function body (`src/static/index.html`).
2. **Validation pipeline** (`src/services/mcp_func.py`) does static AST analysis:
   rejects `import`, dunder access, sandbox-escape builtins
   (`eval`/`exec`/`open`/…), RCE vectors (`__builtins__[...]`, metaclass
   `__subclasses__` escapes, f-string calls) and any **mutation**
   (`add`/`commit`/`delete`/`execute`/…) so tools stay read-only.
3. Validated code is persisted to the `mcp_functions` table.
4. The **MCP server** (`src/mcp_server/`) exposes builtin + enabled dynamic tools
   over Streamable HTTP. On `call_tool` it compiles the stored body in a
   restricted namespace with the **DB model context** (`Product`, …) injected via
   a `readonly_session`, and returns a `{data, response_type, chart_type}`
   envelope as MCP `structuredContent`.
5. **Chat** (`src/llm/gemini.py`) connects as an MCP client, lists the tools as
   Gemini function declarations, and runs a tool-calling loop. The LLM only sees
   `data`; the UI uses `response_type`/`chart_type` to render tables/charts.

## Layout

| Path | Role |
|------|------|
| `src/app.py` | FastAPI web app (chat + tool management API) |
| `src/mcp_server/server.py` | the MCP server (lowlevel SDK + Streamable HTTP) |
| `src/mcp_server/tools.py` | builtin + DB-backed tool catalog and `invoke` |
| `src/mcp_server/client.py` | MCP client helpers used by the chat LLM |
| `src/mcp_server/run.py` | `python -m src.mcp_server.run` entrypoint |
| `src/mcp_server/types.py` | shared `Tool` / `ToolCallResult` types |
| `src/db/models.py` | SQLAlchemy models (also the tool context) |
| `src/services/mcp_func.py` | validation + compilation pipeline |
| `src/llm/gemini.py` | Gemini chat as an MCP client |
| `src/static/index.html` | inline chat + tool-builder UI |
| `tests/` | validation unit tests (`uv run pytest`) |

## API

- `POST /api/chat` — `{session_id?, message}` → reply + tool-call trace
- `GET  /api/functions` / `POST /api/functions` — list / create tools
- `POST /api/functions/validate` — dry-run the validator
- `POST /api/functions/{id}/toggle`, `DELETE /api/functions/{id}`
- `GET  /api/functions/registry` — tools the chat model currently sees
