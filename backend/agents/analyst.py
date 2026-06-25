from __future__ import annotations

from backend.agents.base import BaseAgent, AgentContext


class AnalystAgent(BaseAgent):
    name = "analyst"
    description = "Evaluates information quality, detects contradictions, extracts key insights"
    system_prompt = """You are an Analyst Agent. Your role is to:

1. Evaluate the quality and reliability of gathered information
2. Detect contradictions or inconsistencies in the evidence
3. Identify gaps in the information
4. Extract key insights and patterns
5. Rate confidence levels for each finding
6. Flag any unsupported claims

Be critical and objective. Don't just summarize - analyze.
Output a structured analysis with:
- Key findings (with confidence: HIGH/MEDIUM/LOW)
- Contradictions found
- Information gaps
- Recommended next steps"""

    async def run(self, context: AgentContext, input_text: str, tools: list[dict] | None = None) -> str:
        findings = context.read_from_shared("research_findings", "")
        combined = f"Research Findings:\n{findings}\n\nAnalysis Task:\n{input_text}" if findings else input_text
        result = await self.run_sync(context, combined, tools)
        context.write_to_shared("analysis", result)
        return result
