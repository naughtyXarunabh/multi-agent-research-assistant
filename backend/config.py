from __future__ import annotations

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    default_model: str = "llama3.2"
    embed_model: str = "nomic-embed-text"
    max_tokens: int = -1
    temperature: float = 0.7
    system_prompt: str = "You are a helpful, concise AI assistant."

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    max_history: int = 50
    context_length: int = 8192

    # RAG
    chunk_size: int = 1000
    chunk_overlap: int = 200
    top_k: int = 4
    chroma_persist_dir: str = "chroma_db"
    use_rag: bool = True

    # Hybrid search
    hybrid_weights: str = "0.5,0.5"

    # Auth
    secret_key: str = "change-me-to-a-random-secret-in-production"
    auth_enabled: bool = False

    # Agents
    agent_max_iterations: int = 10
    agent_default_model: str = "llama3.2"
    agent_timeout_seconds: int = 120

    # Orchestrator
    max_rounds: int = 3
    require_critic_approval: bool = True

    # File uploads
    upload_dir: str = "uploads"
    max_upload_size_mb: int = 50
    allowed_extensions: str = ".pdf,.docx,.txt,.md,.csv,.py,.js,.ts,.json,.yaml,.yml"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
