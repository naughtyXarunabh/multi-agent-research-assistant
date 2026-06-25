from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Callable
from loguru import logger


class ToolResult:
    def __init__(self, success: bool, data: Any = None, error: str | None = None):
        self.success = success
        self.data = data
        self.error = error

    def __str__(self) -> str:
        if self.success:
            return str(self.data) if self.data is not None else "OK"
        return f"Error: {self.error}"


class Tool:
    def __init__(
        self,
        name: str,
        description: str,
        fn: Callable,
        parameters: dict | None = None,
    ):
        self.name = name
        self.description = description
        self.fn = fn
        self.parameters = parameters or {
            "type": "object",
            "properties": {},
        }

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool):
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def get_all(self) -> list[Tool]:
        return list(self._tools.values())

    def list_tools(self) -> list[dict]:
        return [t.to_dict() for t in self._tools.values()]

    def get_tools_for_agents(self, agent_names: list[str] | None = None) -> list[dict]:
        all_tools = self.list_tools()
        if not agent_names:
            return all_tools
        agent_tool_map = {
            "planner": [],
            "research": ["search_knowledge_base", "read_document", "web_search", "current_datetime"],
            "analyst": ["search_knowledge_base", "current_datetime"],
            "coder": ["run_python", "read_file", "write_file", "calculator", "current_datetime"],
            "writer": ["read_file", "current_datetime"],
            "critic": ["current_datetime"],
        }
        allowed = set()
        for name in agent_names:
            allowed.update(agent_tool_map.get(name, []))
        return [t for t in all_tools if t["name"] in allowed]


def calculator(expression: str, **kwargs) -> ToolResult:
    try:
        safe = expression.replace(" ", "")
        allowed = set("0123456789+-*/.()%")
        if not all(c in allowed for c in safe):
            return ToolResult(False, error="Invalid characters in expression")
        result = eval(safe, {"__builtins__": {}}, {})
        return ToolResult(True, data=result)
    except Exception as e:
        return ToolResult(False, error=str(e))


def current_datetime(format: str = "%Y-%m-%d %H:%M:%S", **kwargs) -> ToolResult:
    return ToolResult(True, data=datetime.now(timezone.utc).strftime(format))


def web_search(query: str, max_results: int = 5, **kwargs) -> ToolResult:
    import httpx
    try:
        resp = httpx.get(
            "https://api.duckduckgo.com",
            params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
            timeout=10.0,
        )
        data = resp.json()
        results = []
        for topic in data.get("RelatedTopics", [])[:max_results]:
            if "Text" in topic:
                results.append(topic["Text"])
        if not results:
            return ToolResult(True, data=f"No web results for '{query}'")
        return ToolResult(True, data="\n".join(results))
    except Exception as e:
        return ToolResult(True, data=f"Web search unavailable: {e}")


def run_python(code: str, **kwargs) -> ToolResult:
    import sys
    import io
    try:
        old_stdout = sys.stdout
        sys.stdout = buffer = io.StringIO()
        exec(code, {"__builtins__": __builtins__})
        sys.stdout = old_stdout
        output = buffer.getvalue()
        return ToolResult(True, data=output or "Code executed successfully (no output)")
    except Exception as e:
        return ToolResult(False, error=str(e))


def read_file(path: str, **kwargs) -> ToolResult:
    import os
    try:
        if not os.path.exists(path):
            return ToolResult(False, error=f"File not found: {path}")
        with open(path, "r") as f:
            content = f.read(10000)
        return ToolResult(True, data=content)
    except Exception as e:
        return ToolResult(False, error=str(e))


def write_file(path: str, content: str, **kwargs) -> ToolResult:
    import os
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w") as f:
            f.write(content)
        return ToolResult(True, data=f"Written to {path}")
    except Exception as e:
        return ToolResult(False, error=str(e))


def file_hash(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def register_default_tools(registry: ToolRegistry):
    registry.register(Tool("calculator", "Evaluate a mathematical expression", calculator, {
        "type": "object",
        "properties": {
            "expression": {"type": "string", "description": "Math expression"},
        },
        "required": ["expression"],
    }))
    registry.register(Tool("current_datetime", "Get the current date and time", current_datetime, {
        "type": "object",
        "properties": {
            "format": {"type": "string", "description": "strftime format"},
        },
    }))
    registry.register(Tool("web_search", "Search the web for information", web_search, {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query"},
            "max_results": {"type": "integer", "description": "Max results"},
        },
        "required": ["query"],
    }))
    registry.register(Tool("run_python", "Execute Python code and return output", run_python, {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Python code to execute"},
        },
        "required": ["code"],
    }))
    registry.register(Tool("read_file", "Read the contents of a file", read_file, {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "File path"},
        },
        "required": ["path"],
    }))
    registry.register(Tool("write_file", "Write content to a file", write_file, {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "File path"},
            "content": {"type": "string", "description": "Content to write"},
        },
        "required": ["path", "content"],
    }))
