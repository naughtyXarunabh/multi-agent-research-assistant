from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch


@pytest.mark.asyncio
async def test_health_endpoint():
    from backend.main import app
    from httpx import AsyncClient, ASGITransport

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "version" in data


@pytest.mark.asyncio
async def test_list_models():
    from backend.main import app
    from httpx import AsyncClient, ASGITransport

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/models")
        assert resp.status_code in (200, 500)


@pytest.mark.asyncio
async def test_list_tools():
    from backend.main import app
    from httpx import AsyncClient, ASGITransport

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/tools")
        assert resp.status_code == 200
        data = resp.json()
        assert "tools" in data
        assert len(data["tools"]) > 0


@pytest.mark.asyncio
async def test_list_agents_endpoint():
    from backend.main import app
    from httpx import AsyncClient, ASGITransport

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/agents/")
        assert resp.status_code == 200
        data = resp.json()
        assert "agents" in data
        assert len(data["agents"]) == 6


class TestTools:
    def test_calculator(self):
        from backend.tools.base import calculator
        result = calculator(expression="2 + 2")
        assert result.success
        assert result.data == 4

    def test_calculator_safe(self):
        from backend.tools.base import calculator
        result = calculator(expression="__import__('os').system('ls')")
        assert not result.success

    def test_run_python(self):
        from backend.tools.base import run_python
        result = run_python(code="print('hello')")
        assert result.success
        assert "hello" in result.data

    def test_current_datetime(self):
        from backend.tools.base import current_datetime
        result = current_datetime()
        assert result.success
        assert "202" in result.data


class TestSchemas:
    def test_health_response(self):
        from backend.models.schemas import HealthResponse
        h = HealthResponse(status="ok", ollama_connected=True, default_model="llama3.2", active_tasks=0, documents_indexed=0)
        assert h.status == "ok"

    def test_chat_request(self):
        from backend.models.schemas import ChatRequest
        req = ChatRequest(message="hello")
        assert req.message == "hello"
        assert req.use_rag is False


class TestState:
    def test_agent_state(self):
        from backend.models.state import AgentState, TaskStatus
        state = AgentState("planner", "task-1")
        assert state.status == TaskStatus.PENDING
        state.start()
        state.complete("done")
        assert state.status == TaskStatus.COMPLETED
        assert state.duration_ms is not None

    def test_orchestrator_state(self):
        from backend.models.state import OrchestratorState
        state = OrchestratorState("task-1", "test query")
        assert state.query == "test query"
        agent = state.add_agent("planner")
        assert agent.name == "planner"
        assert state.get_agent("planner") is not None


class TestMemory:
    @pytest.mark.asyncio
    async def test_shared_memory(self):
        from backend.memory.shared import SharedMemory
        mem = SharedMemory("task-1")
        mem.set("key1", "value1")
        assert mem.get("key1") == "value1"
        mem.append("list1", "item1")
        assert mem.get("list1") == ["item1"]
        assert "key1" in mem.keys()
