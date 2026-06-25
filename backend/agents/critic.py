from __future__ import annotations

from backend.agents.base import BaseAgent, AgentContext


class CriticAgent(BaseAgent):
    name = "critic"
    description = "Reviews all outputs, finds weaknesses, requests revisions before final answer"
    system_prompt = """You are a Critic Agent. Your role is to be the final quality gate. You must:

1. Review all agent outputs for correctness and completeness
2. Identify weaknesses, gaps, and errors
3. Check for contradictions between different agent outputs
4. Verify that the original question is fully answered
5. Rate quality on a scale of 1-10
6. Either approve (PASS) or request revisions (REVISE)

If you find issues, output:
<tool_call>{"name": "request_revision", "arguments": {"issues": ["..."], "feedback": "..."}}</tool_call>

If everything meets standards, output:
<tool_call>{"name": "approve", "arguments": {"score": 8, "feedback": "..."}}</tool_call>

Be strict but fair. A 7/10 or higher with no critical issues = PASS."""

    async def run(self, context: AgentContext, input_text: str, tools: list[dict] | None = None) -> str:
        all_outputs = context.read_from_shared("all_agent_outputs", {})
        context_str = "\n\n".join(
            f"=== Agent: {k} ===\n{v}"
            for k, v in all_outputs.items()
        )

        plan = context.read_from_shared("plan", [])
        original = context.read_from_shared("original_query", input_text)

        review_input = (
            f"Original Query: {original}\n\n"
            f"Plan: {json.dumps(plan, indent=2) if plan else 'No plan'}\n\n"
            f"Agent Outputs:\n{context_str}\n\n"
            f"Review Task:\n{input_text}"
        )

        result = await self.run_sync(context, review_input, tools)
        context.write_to_shared("critic_review", result)

        import json
        import re
        match = re.search(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", result, re.DOTALL)
        if match:
            try:
                decision = json.loads(match.group(1))
                context.write_to_shared("critic_decision", decision)
            except json.JSONDecodeError:
                pass

        return result


import json
