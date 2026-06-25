from __future__ import annotations

from enum import Enum
from typing import Any, Optional
from datetime import datetime, timezone


class TaskStatus(str, Enum):
    PENDING = "pending"
    PLANNING = "planning"
    RESEARCHING = "researching"
    ANALYZING = "analyzing"
    CODING = "coding"
    WRITING = "writing"
    REVIEWING = "reviewing"
    REVISING = "revising"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentState:
    def __init__(self, name: str, task_id: str):
        self.name = name
        self.task_id = task_id
        self.status: TaskStatus = TaskStatus.PENDING
        self.input_text: str = ""
        self.output_text: str = ""
        self.error: str | None = None
        self.started_at: datetime | None = None
        self.completed_at: datetime | None = None
        self.duration_ms: int | None = None
        self.tool_calls: list[dict] = []
        self.iteration: int = 0

    def start(self):
        self.status = TaskStatus.PENDING
        self.started_at = datetime.now(timezone.utc)

    def complete(self, output: str):
        self.status = TaskStatus.COMPLETED
        self.output_text = output
        self.completed_at = datetime.now(timezone.utc)
        if self.started_at:
            self.duration_ms = int((self.completed_at - self.started_at).total_seconds() * 1000)

    def fail(self, error: str):
        self.status = TaskStatus.FAILED
        self.error = error
        self.completed_at = datetime.now(timezone.utc)

    def snapshot(self) -> dict:
        return {
            "name": self.name,
            "task_id": self.task_id,
            "status": self.status.value,
            "error": self.error,
            "duration_ms": self.duration_ms,
            "iteration": self.iteration,
            "tool_calls": self.tool_calls,
            "output_preview": self.output_text[:200] if self.output_text else "",
        }


class OrchestratorState:
    def __init__(self, task_id: str, query: str):
        self.task_id = task_id
        self.query = query
        self.status: TaskStatus = TaskStatus.PENDING
        self.plan: list[dict] = []
        self.current_step: int = 0
        self.total_steps: int = 0
        self.round: int = 0
        self.max_rounds: int = 3
        self.agent_states: dict[str, AgentState] = {}
        self.shared_memory: dict[str, Any] = {}
        self.critic_approved: bool = False
        self.final_output: str = ""
        self.error: str | None = None
        self.created_at: datetime = datetime.now(timezone.utc)

    def add_agent(self, name: str) -> AgentState:
        state = AgentState(name, self.task_id)
        self.agent_states[name] = state
        return state

    def get_agent(self, name: str) -> AgentState | None:
        return self.agent_states.get(name)

    def snapshot(self) -> dict:
        return {
            "task_id": self.task_id,
            "query": self.query[:100],
            "status": self.status.value,
            "round": self.round,
            "current_step": self.current_step,
            "total_steps": self.total_steps,
            "critic_approved": self.critic_approved,
            "agents": {k: v.snapshot() for k, v in self.agent_states.items()},
            "shared_keys": list(self.shared_memory.keys()),
        }
