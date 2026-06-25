from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from loguru import logger

from backend.config import get_settings
from backend.database import init_db
from backend.ollama_client import ollama
from backend.tools.base import register_default_tools, ToolRegistry
from backend.routes import (
    auth_router, chat_router, agents_router,
    documents_router, tasks_router, evaluation_router,
)

settings = get_settings()
tool_registry = ToolRegistry()
register_default_tools(tool_registry)


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs("data", exist_ok=True)
    os.makedirs("chroma_db", exist_ok=True)
    os.makedirs("uploads", exist_ok=True)
    os.makedirs("logs", exist_ok=True)

    await init_db()
    logger.info("Database initialized")

    healthy = await ollama.health()
    logger.info(f"Ollama connected: {healthy}")

    if healthy:
        models = await ollama.list_models()
        model_names = [m["name"] for m in models]
        logger.info(f"Available models: {model_names}")
    else:
        logger.warning("Ollama not reachable. Start it: ollama serve")

    await _pre_ingest_knowledge()

    yield


app = FastAPI(
    title="Multi-Agent Research Assistant",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(agents_router)
app.include_router(documents_router)
app.include_router(tasks_router)
app.include_router(evaluation_router)


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "ollama_connected": await ollama.health(),
        "default_model": settings.default_model,
        "active_tasks": 0,
        "documents_indexed": 0,
        "version": "2.0.0",
    }


@app.get("/api/tools")
async def list_tools():
    return {"tools": tool_registry.list_tools()}


@app.get("/api/config")
async def get_config(user=None):
    return {
        "default_model": settings.default_model,
        "temperature": settings.temperature,
        "system_prompt": settings.system_prompt,
        "top_k": settings.top_k,
        "chunk_size": settings.chunk_size,
        "max_tokens": settings.max_tokens,
        "auth_enabled": settings.auth_enabled,
        "agent_max_iterations": settings.agent_max_iterations,
        "agent_default_model": settings.agent_default_model,
        "max_rounds": settings.max_rounds,
        "require_critic_approval": settings.require_critic_approval,
    }


@app.put("/api/config")
async def update_config(body: dict):
    import os
    env_path = ".env"
    env_updates = {
        "DEFAULT_MODEL": body.get("default_model"),
        "TEMPERATURE": body.get("temperature"),
        "SYSTEM_PROMPT": body.get("system_prompt"),
        "TOP_K": body.get("top_k"),
        "CHUNK_SIZE": body.get("chunk_size"),
        "MAX_TOKENS": body.get("max_tokens"),
    }
    env_updates = {k: v for k, v in env_updates.items() if v is not None}
    if env_updates:
        lines = []
        if os.path.exists(env_path):
            with open(env_path) as f:
                lines = f.readlines()
        for key, val in env_updates.items():
            found = False
            for i, line in enumerate(lines):
                if line.startswith(f"{key}="):
                    lines[i] = f"{key}={val}\n"
                    found = True
                    break
            if not found:
                lines.append(f"{key}={val}\n")
        with open(env_path, "w") as f:
            f.writelines(lines)
        import importlib
        importlib.reload(settings.__class__)

    return {"ok": True, "updated": list(env_updates.keys())}


@app.get("/{catch_all:path}")
async def serve_frontend(catch_all: str):
    frontend_path = Path("frontend") / "index.html"
    if frontend_path.exists():
        return FileResponse(str(frontend_path))
    return {"message": "Multi-Agent Research Assistant API", "docs": "/docs"}


async def _pre_ingest_knowledge():
    knowledge_dir = Path("knowledge")
    if not knowledge_dir.exists():
        knowledge_dir.mkdir(exist_ok=True)
        return

    from backend.rag import ingest_document
    from backend.database import Document

    for f in knowledge_dir.iterdir():
        if f.is_file() and f.suffix.lower() in (".txt", ".md", ".pdf", ".csv", ".py", ".js", ".ts"):
            try:
                result = await ingest_document(str(f))
                logger.info(f"Pre-ingested: {f.name} ({result.get('chunk_count', 0)} chunks)")
            except Exception as e:
                logger.error(f"Failed to ingest {f.name}: {e}")
