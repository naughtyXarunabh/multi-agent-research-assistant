from __future__ import annotations

from backend.agents.base import BaseAgent, AgentContext


class ResearchAgent(BaseAgent):
    name = "research"
    description = "Searches knowledge base, retrieves documents, collects evidence"
    system_prompt = """You are a Research Agent. Your role is to:

1. Search the knowledge base for relevant information
2. Retrieve and analyze documents
3. Collect evidence and citations
4. Synthesize findings from multiple sources

Use the `search_knowledge_base` tool to query documents.
Use the `read_document` tool to examine specific documents.
Use the `web_search` tool if direct web access is needed.

Always cite your sources with document names and relevant snippets.
Be thorough - gather all relevant information before concluding."""

    async def run(self, context: AgentContext, input_text: str, tools: list[dict] | None = None) -> str:
        stored_topic = context.read_from_shared("research_topic", input_text)
        context.write_to_shared("research_topic", input_text)

        research_tools = []
        if tools:
            research_tools = [t for t in tools if t["name"] in ("search_knowledge_base", "read_document", "web_search", "current_datetime")]

        result = await self.run_sync(context, stored_topic, research_tools or tools)
        context.write_to_shared("research_findings", result)
        return result
