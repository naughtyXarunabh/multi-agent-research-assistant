from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    ollama_connected: bool
    default_model: str
    active_tasks: int
    documents_indexed: int
    version: str = "2.0.0"


class ModelInfo(BaseModel):
    id: str
    name: str
    size: str = ""
    loaded: bool = False


class ModelsResponse(BaseModel):
    models: list[ModelInfo]


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    password: str = Field(min_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str
    model: str | None = None
    temperature: float | None = None
    use_rag: bool = False
    agent_mode: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    message: str


class SessionCreate(BaseModel):
    title: str = "New Conversation"


class SessionInfo(BaseModel):
    id: str
    title: str
    created_at: str
    message_count: int = 0


class TaskCreate(BaseModel):
    title: str
    description: str = ""


class TaskInfo(BaseModel):
    id: str
    title: str
    description: str
    status: str
    result: str | None = None
    error: str | None = None
    created_at: str
    updated_at: str


class AgentInfo(BaseModel):
    name: str
    description: str
    model: str
    available_tools: list[str]


class AgentRunRequest(BaseModel):
    task_id: str
    agent_name: str
    input_text: str


class OrchestratorRunRequest(BaseModel):
    query: str
    model: str | None = None
    use_all_agents: bool = True


class DocumentUploadResponse(BaseModel):
    id: str
    filename: str
    chunk_count: int
    message: str


class DocumentInfo(BaseModel):
    id: str
    filename: str
    filetype: str | None = None
    size_bytes: int | None = None
    chunk_count: int
    uploaded_at: str


class EvalRunRequest(BaseModel):
    model: str | None = None
    num_questions: int = 10


class EvalRunResponse(BaseModel):
    id: str
    model: str
    num_questions: int
    hit_rate: float | None = None
    mrr: float | None = None
    avg_term_overlap: float | None = None
    passed: int
    failed: int
    duration_s: float | None = None


class RAGQueryRequest(BaseModel):
    query: str
    top_k: int = 4


class RAGQueryResponse(BaseModel):
    results: list[dict]
    sources: list[str]


class SettingsUpdate(BaseModel):
    default_model: str | None = None
    temperature: float | None = None
    system_prompt: str | None = None
    top_k: int | None = None
    chunk_size: int | None = None
    max_tokens: int | None = None


class ErrorResponse(BaseModel):
    detail: str
