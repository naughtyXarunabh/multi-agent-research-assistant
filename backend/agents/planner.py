from __future__ import annotations

import json
from typing import Any

from backend.agents.base import BaseAgent, AgentContext


class PlannerAgent(BaseAgent):
    name = "planner"
    description = "Understands user goals, breaks tasks into subtasks, creates execution plans"
    system_prompt = """You are a Planner Agent. Your role is to:

1. Understand the user's goal deeply
2. Break complex questions into clear subtasks
3. Create an execution plan with ordered steps
4. Assign each subtask to the right agent (research, coder, analyst, writer)
5. Identify dependencies between subtasks

Output a structured plan as a JSON array of steps:
<tool_call>{"name": "submit_plan", "arguments": {"steps": [{"id": 1, "agent": "research", "task": "...", "depends_on": []}]}}</tool_call>

Be thorough but practical. Avoid over-planning. 3-7 steps is ideal."""

    async def run(self, context: AgentContext, input_text: str, tools: list[dict] | None = None) -> Any:
        context.write_to_shared("original_query", input_text)
        result = await self.run_sync(context, input_text, tools)

        plan = self._extract_plan(result)
        if plan:
            context.write_to_shared("plan", plan)
            context.write_to_shared("plan_steps", plan)
            context.write_to_shared("current_step", 0)
            context.write_to_shared("total_steps", len(plan))
        return result

    def _extract_plan(self, text: str) -> list[dict]:
        import re
        pattern = r"<tool_call>\s*(\{.*?\})\s*</tool_call>"
        match = re.search(pattern, text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                return data.get("arguments", {}).get("steps", [])
            except (json.JSONDecodeError, AttributeError):
                pass
        return []
