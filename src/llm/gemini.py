"""Gemini chat implementation.

Tools are not held in-process: at chat time this connects to the MCP tool
server as a client, lists the available tools, converts them to Gemini function
declarations, and dispatches every function call over MCP.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, List

import mcp.types as mt
from google import genai
from google.genai import types

from src.llm.base import ChatLLM, ChatResult, ToolCallTrace
from src.mcp_server.client import mcp_session, result_to_envelope
from src.mcp_server.types import ToolCallResult

MAX_TOOL_ITERATIONS = 6


def _json_schema_to_gemini(schema: Dict[str, Any]) -> types.Schema | None:
    """Convert a (simple) JSON-schema object into a genai Schema."""
    if not schema:
        return None
    type_map = {
        "object": types.Type.OBJECT,
        "string": types.Type.STRING,
        "integer": types.Type.INTEGER,
        "number": types.Type.NUMBER,
        "boolean": types.Type.BOOLEAN,
        "array": types.Type.ARRAY,
    }
    json_type = schema.get("type", "object")
    gtype = type_map.get(json_type, types.Type.STRING)

    kwargs: Dict[str, Any] = {"type": gtype}
    if "description" in schema:
        kwargs["description"] = schema["description"]
    if json_type == "object":
        props = schema.get("properties", {}) or {}
        kwargs["properties"] = {k: _json_schema_to_gemini(v) for k, v in props.items()}
        if schema.get("required"):
            kwargs["required"] = schema["required"]
    elif json_type == "array":
        items = schema.get("items")
        if items:
            kwargs["items"] = _json_schema_to_gemini(items)
    return types.Schema(**kwargs)


class GeminiLLM(ChatLLM):
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        if not self.api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Add it to .env to enable chat."
            )
        self.client = genai.Client(api_key=self.api_key)

    @staticmethod
    def _tools_config(mcp_tools: List[mt.Tool]) -> List[types.Tool] | None:
        decls = [
            types.FunctionDeclaration(
                name=t.name,
                description=t.description or "",
                parameters=_json_schema_to_gemini(t.inputSchema or {}),
            )
            for t in mcp_tools
        ]
        if not decls:
            return None
        return [types.Tool(function_declarations=decls)]

    @staticmethod
    def _to_contents(messages: List[Dict[str, str]]) -> List[types.Content]:
        contents: List[types.Content] = []
        for m in messages:
            role = "model" if m["role"] == "assistant" else "user"
            contents.append(
                types.Content(role=role, parts=[types.Part.from_text(text=m["content"])])
            )
        return contents

    async def _chat_async(
        self, messages: List[Dict[str, str]], system_prompt: str
    ) -> ChatResult:
        contents = self._to_contents(messages)
        trace: List[ToolCallTrace] = []

        async with mcp_session() as session:
            listed = await session.list_tools()
            tools = self._tools_config(listed.tools)
            config = types.GenerateContentConfig(
                system_instruction=system_prompt or None,
                tools=tools,
            )

            for _ in range(MAX_TOOL_ITERATIONS):
                # Gemini's SDK call is blocking; run it off the event loop.
                response = await asyncio.to_thread(
                    self.client.models.generate_content,
                    model=self.model,
                    contents=contents,
                    config=config,
                )
                calls = getattr(response, "function_calls", None) or []
                if not calls:
                    return ChatResult(text=response.text or "", tool_calls=trace)

                contents.append(response.candidates[0].content)

                response_parts = []
                for call in calls:
                    args = dict(call.args or {})
                    try:
                        raw = await session.call_tool(call.name, args)
                        result = result_to_envelope(raw)
                    except Exception as exc:  # noqa: BLE001
                        result = ToolCallResult(
                            data={"error": str(exc)}, response_type="text"
                        )
                    trace.append(
                        ToolCallTrace(name=call.name, arguments=args, result=result)
                    )
                    # The LLM only receives the raw data payload, not render hints.
                    response_parts.append(
                        types.Part.from_function_response(
                            name=call.name, response={"result": result.data}
                        )
                    )
                contents.append(types.Content(role="user", parts=response_parts))

        return ChatResult(
            text="(stopped: reached max tool iterations)", tool_calls=trace
        )

    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str = "",
    ) -> ChatResult:
        return asyncio.run(self._chat_async(messages, system_prompt))
