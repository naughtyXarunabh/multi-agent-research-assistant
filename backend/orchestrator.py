from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Any

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.database import Task, AgentLog
from backend.models.state import TaskStatus, OrchestratorState, AgentState
from backend.agents.base import AgentContext
from backend.agents import (
    PlannerAgent,
    ResearchAgent,
    AnalystAgent,
    CodingAgent,
    WriterAgent,
    CriticAgent,
)
from backend.tools.base import ToolRegistry, register_default_tools
from backend.memory.shared import SharedMemory

settings = get_settings()


class AgentOrchestrator:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.tool_registry = ToolRegistry()
        register_default_tools(self.tool_registry)

        self.agents = {
            "planner": PlannerAgent(),
            "research": ResearchAgent(),
            "analyst": AnalystAgent(),
            "coder": CodingAgent(),
            "writer": WriterAgent(),
            "critic": CriticAgent(),
        }

    async def run(
        self,
        query: str,
        user_id: str | None = None,
        use_all_agents: bool = True,
        model: str | None = None,
    ) -> AsyncGenerator[dict, None]:
        task_id = str(uuid.uuid4())
        task = Task(
            id=task_id,
            user_id=user_id,
            title=query[:80],
            description=query,
            status=TaskStatus.PENDING.value,
        )
        self.db.add(task)
        await self.db.commit()

        state = OrchestratorState(task_id, query)
        if model:
            for agent in self.agents.values():
                agent.model = model

        shared = SharedMemory(task_id)
        ctx = AgentContext(task_id, query)

        yield {"type": "task_created", "task_id": task_id, "query": query}

        # Phase 1: Plan
        yield {"type": "phase", "phase": "planning", "task_id": task_id}
        state.status = TaskStatus.PLANNING
        await self._update_task(task_id, "planning")

        planner_state = state.add_agent("planner")
        planner_state.start()
        tools = self.tool_registry.get_tools_for_agents(["planner"])
        try:
            await self.agents["planner"].run(ctx, query, tools)
            plan = ctx.read_from_shared("plan_steps", [])
            if not plan:
                plan = [{"id": 1, "agent": "research", "task": query, "depends_on": []},
                        {"id": 2, "agent": "analyst", "task": f"Analyze findings about: {query}", "depends_on": [1]},
                        {"id": 3, "agent": "writer", "task": f"Write report about: {query}", "depends_on": [2]}]
                ctx.write_to_shared("plan_steps", plan)
            planner_state.complete(json.dumps(plan, indent=2))
            await self._log_agent(planner_state)
            yield {"type": "plan", "task_id": task_id, "plan": plan}
        except Exception as e:
            planner_state.fail(str(e))
            await self._log_agent(planner_state)
            yield {"type": "error", "task_id": task_id, "error": str(e)}
            return

        # Phase 2: Execute plan steps
        state.status = TaskStatus.RESEARCHING
        plan_steps = ctx.read_from_shared("plan_steps", [])

        for step_idx, step in enumerate(plan_steps):
            state.current_step = step_idx
            state.total_steps = len(plan_steps)
            agent_name = step.get("agent", "research")
            task_text = step.get("task", query)

            if agent_name not in self.agents:
                logger.warning(f"Unknown agent {agent_name}, using research")
                agent_name = "research"

            yield {"type": "step", "task_id": task_id, "step": step_idx + 1, "total": len(plan_steps),
                   "agent": agent_name, "task": task_text}

            agent_state = state.add_agent(agent_name)
            agent_state.start()
            agent_tools = self.tool_registry.get_tools_for_agents([agent_name])

            try:
                result = await self.agents[agent_name].run_sync(ctx, task_text, agent_tools)
                agent_state.complete(result)
                await self._log_agent(agent_state)
                ctx.write_to_shared("all_agent_outputs", {
                    **(ctx.read_from_shared("all_agent_outputs", {})),
                    agent_name: result,
                })
                yield {"type": "agent_result", "task_id": task_id, "agent": agent_name, "output_preview": result[:300]}
            except Exception as e:
                agent_state.fail(str(e))
                await self._log_agent(agent_state)
                yield {"type": "agent_error", "task_id": task_id, "agent": agent_name, "error": str(e)}

            state.round += 1

        # Phase 3: Critic review
        if settings.require_critic_approval:
            yield {"type": "phase", "phase": "reviewing", "task_id": task_id}
            state.status = TaskStatus.REVIEWING
            await self._update_task(task_id, "reviewing")

            for review_round in range(3):
                critic_state = state.add_agent("critic")
                critic_state.start()
                critic_tools = self.tool_registry.get_tools_for_agents(["critic"])

                all_outputs = ctx.read_from_shared("all_agent_outputs", {})
                review_prompt = (
                    f"Review the following work for the query: '{query}'\n\n"
                    + json.dumps(all_outputs, indent=2)
                )

                try:
                    result = await self.agents["critic"].run_sync(ctx, review_prompt, critic_tools)
                    critic_state.complete(result)
                    await self._log_agent(critic_state)
                    decision = ctx.read_from_shared("critic_decision", {})
                    if decision.get("name") == "approve":
                        state.critic_approved = True
                        yield {"type": "critic_approved", "task_id": task_id, "feedback": decision.get("arguments", {}).get("feedback", "")}
                        break
                    else:
                        issues = decision.get("arguments", {}).get("issues", ["Quality issues found"])
                        yield {"type": "critic_revise", "task_id": task_id, "round": review_round + 1, "issues": issues}
                        await self._handle_revision(ctx, issues)
                except Exception as e:
                    critic_state.fail(str(e))
                    await self._log_agent(critic_state)
                    break

        # Phase 4: Generate final output
        state.status = TaskStatus.COMPLETED
        final = ctx.read_from_shared("final_report") or ctx.read_from_shared("last_output_writer") or query
        state.final_output = final
        await self._update_task(task_id, "completed", result=final)
        yield {"type": "completed", "task_id": task_id, "output": final, "state": state.snapshot()}

    async def _update_task(self, task_id: str, status: str, result: str | None = None):
        from sqlalchemy import update
        stmt = update(Task).where(Task.id == task_id).values(
            status=status,
            result=result,
            updated_at=datetime.now(timezone.utc),
        )
        await self.db.execute(stmt)
        await self.db.commit()

    async def _log_agent(self, state: AgentState):
        log = AgentLog(
            task_id=state.task_id,
            agent_name=state.name,
            action=state.status.value,
            input_data={},
            output_data={"output": state.output_text[:500], "error": state.error},
            duration_ms=state.duration_ms,
            status=state.status.value,
            error=state.error,
        )
        self.db.add(log)
        await self.db.commit()

    async def _handle_revision(self, ctx: AgentContext, issues: list[str]):
        revision_prompt = "Revise the following based on critic feedback:\n" + "\n".join(f"- {i}" for i in issues)
        for agent_name in ("writer", "coder", "research"):
            existing = ctx.read_from_shared(f"last_output_{agent_name}")
            if existing:
                try:
                    result = await self.agents[agent_name].run_sync(ctx, revision_prompt)
                    ctx.write_to_shared("all_agent_outputs", {
                        **(ctx.read_from_shared("all_agent_outputs", {})),
                        f"{agent_name}_revised": result,
                    })
                except Exception as e:
                    logger.error(f"Revision failed for {agent_name}: {e}")
