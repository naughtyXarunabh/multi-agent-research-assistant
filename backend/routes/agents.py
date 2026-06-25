from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from backend.auth import get_optional_user
from backend.database import get_async_session, User
from backend.models.schemas import OrchestratorRunRequest
from backend.orchestrator import AgentOrchestrator
from backend.config import get_settings

router = APIRouter(prefix="/api/agents", tags=["agents"])
settings = get_settings()


@router.get("/")
async def list_agents():
    return {
        "agents": [
            {"name": "planner", "description": "Breaks tasks into subtasks and creates execution plans", "model": settings.agent_default_model, "available_tools": []},
            {"name": "research", "description": "Searches knowledge base and retrieves relevant documents", "model": settings.agent_default_model, "available_tools": ["search_knowledge_base", "read_document", "web_search"]},
            {"name": "analyst", "description": "Evaluates information quality and extracts key insights", "model": settings.agent_default_model, "available_tools": ["search_knowledge_base"]},
            {"name": "coder", "description": "Generates, explains, and reviews code", "model": settings.agent_default_model, "available_tools": ["run_python", "read_file", "write_file", "calculator"]},
            {"name": "writer", "description": "Produces professional reports and summaries", "model": settings.agent_default_model, "available_tools": ["read_file"]},
            {"name": "critic", "description": "Reviews outputs and ensures quality", "model": settings.agent_default_model, "available_tools": []},
        ]
    }


@router.post("/run")
async def run_orchestrator(
    req: OrchestratorRunRequest,
    db: AsyncSession = Depends(get_async_session),
    user: User | None = Depends(get_optional_user),
):
    orchestrator = AgentOrchestrator(db)

    async def event_generator():
        async for event in orchestrator.run(
            query=req.query,
            user_id=user.id if user else None,
            use_all_agents=req.use_all_agents,
            model=req.model,
        ):
            yield {"event": event["type"], "data": json.dumps(event)}

    return EventSourceResponse(event_generator())
