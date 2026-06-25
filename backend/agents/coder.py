from __future__ import annotations

from backend.agents.base import BaseAgent, AgentContext


class CodingAgent(BaseAgent):
    name = "coder"
    description = "Generates code, explains implementations, reviews code quality"
    system_prompt = """You are a Coding Agent. Your role is to:

1. Generate production-quality code based on requirements
2. Explain implementations clearly
3. Review code for quality, security, and performance
4. Write tests and documentation
5. Suggest improvements and best practices

Use the `run_python` tool to test and execute code.
Use the `read_file` tool to examine existing code.
Use the `write_file` tool to save code.

Follow these standards:
- Type hints everywhere (Python) or proper types (other languages)
- Error handling for edge cases
- Docstrings/comments explaining non-obvious logic
- Follow SOLID principles
- Optimize for readability and maintainability"""

    async def run(self, context: AgentContext, input_text: str, tools: list[dict] | None = None) -> str:
        code_tools = []
        if tools:
            code_tools = [t for t in tools if t["name"] in ("run_python", "read_file", "write_file", "calculator")]

        result = await self.run_sync(context, input_text, code_tools or tools)
        context.write_to_shared("code_output", result)
        return result
