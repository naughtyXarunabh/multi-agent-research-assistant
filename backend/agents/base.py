from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Optional

from loguru import logger

from backend.config import get_settings
from backend.ollama_client import ollama

settings = get_settings()


class AgentContext:
    def __init__(self, task_id: str, user_query: str):
        self.task_id = task_id
        self.user_query = user_query
        self.shared_memory: dict[str, Any] = {}
        self.round: int = 0
        self.max_rounds: int = settings.max_rounds
        self.messages: list[dict] = []

    def get_history(self) -> list[dict]:
        return self.messages[-20:]

    def add_message(self, role: str, content: str, agent: str | None = None):
        msg = {"role": role, "content": content}
        if agent:
            msg["agent"] = agent
        self.messages.append(msg)

    def read_from_shared(self, key: str, default: Any = None) -> Any:
        return self.shared_memory.get(key, default)

    def write_to_shared(self, key: str, value: Any):
        self.shared_memory[key] = value

    def append_to_shared(self, key: str, value: Any):
        if key not in self.shared_memory:
            self.shared_memory[key] = []
        self.shared_memory[key].append(value)


class BaseAgent:
    name: str = "base"
    description: str = ""
    system_prompt: str = ""

    def __init__(self, model: str | None = None, temperature: float | None = None):
        self.model = model or settings.agent_default_model
        self.temperature = temperature if temperature is not None else settings.temperature

    async def run(
        self,
        context: AgentContext,
        input_text: str,
        tools: list[dict] | None = None,
    ) -> AsyncGenerator[str, None]:
        context.add_message("user", input_text, agent=self.name)
        system = self._build_system_prompt(context)

        messages = [{"role": "system", "content": system}]
        messages.extend(context.get_history())

        full_response = ""
        tool_uses = 0
        max_iter = settings.agent_max_iterations

        while tool_uses < max_iter:
            body = {
                "model": self.model,
                "messages": messages,
                "stream": True,
                "options": {
                    "temperature": self.temperature,
                    "num_predict": settings.max_tokens,
                },
            }

            response_text = ""
            async with ollama._client.stream(
                "POST", f"{ollama._base_url}/api/chat", json=body, timeout=None,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    delta = chunk.get("message", {}).get("content", "")
                    if delta:
                        response_text += delta
                        yield delta
                    if chunk.get("done"):
                        break

            tool_call = self._parse_tool_call(response_text)
            if tool_call and tools and tool_uses < max_iter - 1:
                result = await self._execute_tool(tool_call, tools, context)
                messages.append({"role": "assistant", "content": response_text})
                messages.append({
                    "role": "user",
                    "content": f"Tool result ({tool_call['name']}):\n{result}\n\nContinue with the result incorporated.",
                })
                tool_uses += 1
                full_response += response_text
            else:
                full_response += response_text
                break

        context.add_message("assistant", full_response, agent=self.name)
        if full_response:
            context.write_to_shared(f"last_output_{self.name}", full_response)
            context.append_to_shared(f"{self.name}_outputs", full_response)

    async def run_sync(self, context: AgentContext, input_text: str, tools: list[dict] | None = None) -> str:
        chunks = []
        async for chunk in self.run(context, input_text, tools):
            chunks.append(chunk)
        return "".join(chunks)

    def _build_system_prompt(self, context: AgentContext) -> str:
        ctx_info = f"Task Round: {context.round}/{context.max_rounds}\n"
        shared_keys = list(context.shared_memory.keys())
        if shared_keys:
            ctx_info += f"Available Context Keys: {', '.join(shared_keys)}\n"
        return f"{self.system_prompt}\n\n{ctx_info}".strip()

    def _parse_tool_call(self, text: str) -> dict | None:
        import re
        pattern = r"<tool_call>\s*(\{.*?\})\s*</tool_call>"
        match = re.search(pattern, text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                return None
        return None

    async def _execute_tool(self, tool_call: dict, tools: list[dict], context: AgentContext) -> str:
        name = tool_call.get("name", "")
        args = tool_call.get("arguments", {})
        for t in tools:
            if t["name"] == name:
                try:
                    result = t["fn"](**args, context=context)
                    if hasattr(result, "__awaitable__") or hasattr(result, "__aenter__"):
                        result = await result
                    return str(result)
                except Exception as e:
                    return f"Error executing {name}: {e}"
        return f"Tool '{name}' not found"
