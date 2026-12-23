"""MCP stdio client used by the LangGraph agent to talk to ``mcp_server.py``."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER_SCRIPT = str(Path(__file__).resolve().parent / "mcp_server.py")


def _unwrap_exception(exc: BaseException) -> str:
    """Extract real root-cause messages from anyio ExceptionGroup/TaskGroup errors."""
    if hasattr(exc, "exceptions"):
        parts = [_unwrap_exception(sub) for sub in exc.exceptions]  # type: ignore[attr-defined]
        return "; ".join(p for p in parts if p)
    return f"{type(exc).__name__}: {exc}"


def _build_server_params() -> StdioServerParameters:
    env = os.environ.copy()
    env.setdefault("PYTHONPATH", str(Path(__file__).resolve().parents[1]))
    env["PYTHONUNBUFFERED"] = "1"
    return StdioServerParameters(
        command=sys.executable,
        args=[SERVER_SCRIPT],
        env=env,
    )


async def call_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Spawn a short-lived stdio MCP session to execute a single Postgres tool.

    Using a clean stdio session per invocation avoids stale pipes and makes
    every MCP call deterministic, isolated, and easy to trace in the UI.
    """
    server_params = _build_server_params()

    started = time.perf_counter()
    try:
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments)
    except BaseException as exc:
        raise RuntimeError(_unwrap_exception(exc)) from exc

    latency_ms = round((time.perf_counter() - started) * 1000, 1)

    text_parts: list[str] = []
    for item in result.content:
        text = getattr(item, "text", None)
        if text is not None:
            text_parts.append(text)
    raw = "\n".join(text_parts)

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = {"raw": raw}

    return {
        "tool": tool_name,
        "arguments": arguments,
        "result": parsed,
        "is_error": bool(result.isError),
        "latency_ms": latency_ms,
    }


async def list_mcp_tools() -> list[dict[str, Any]]:
    """Discover available tools exposed by the Postgres MCP server."""
    server_params = _build_server_params()

    try:
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listing = await session.list_tools()
    except BaseException as exc:
        raise RuntimeError(_unwrap_exception(exc)) from exc

    return [
        {"name": t.name, "description": (t.description or "").strip()}
        for t in listing.tools
    ]
