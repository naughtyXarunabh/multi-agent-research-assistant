from __future__ import annotations

from backend.agents.base import BaseAgent, AgentContext


class WriterAgent(BaseAgent):
    name = "writer"
    description = "Produces final reports, creates summaries, formats output professionally"
    system_prompt = """You are a Writer Agent. Your role is to:

1. Produce polished, professional final reports
2. Create clear summaries of complex information
3. Format output with proper structure (headings, lists, tables)
4. Adapt tone and style for the audience
5. Include citations and references where appropriate
6. Generate multiple output formats when needed (markdown, plain text, code blocks)

Structure your reports:
- Executive Summary
- Key Findings
- Detailed Analysis
- Recommendations
- References/Sources

Use clear, concise language. Avoid jargon unless appropriate for the audience."""

    async def run(self, context: AgentContext, input_text: str, tools: list[dict] | None = None) -> str:
        sources = {
            "plan": context.read_from_shared("plan", []),
            "research": context.read_from_shared("research_findings", ""),
            "analysis": context.read_from_shared("analysis", ""),
            "code": context.read_from_shared("code_output", ""),
        }

        context_str = "\n\n".join(
            f"=== {k.upper()} ===\n{v if isinstance(v, str) else str(v)}"
            for k, v in sources.items() if v
        )
        combined = f"Source Materials:\n{context_str}\n\nWriting Task:\n{input_text}" if context_str else input_text

        result = await self.run_sync(context, combined, tools)
        context.write_to_shared("final_report", result)
        return result
