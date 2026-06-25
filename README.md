# Multi-Agent Research Assistant

A production-grade multi-agent research system that runs locally. Six specialized AI agents collaborate to answer complex questions, perform research, analyze documents, and generate professional reports.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    User Interface                         │
│              (Web Dashboard / API)                        │
└──────────────────────┬──────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────┐
│              Agent Orchestrator                           │
│  ┌────────┐ ┌──────────┐ ┌────────┐ ┌──────┐ ┌──────┐  │
│  │Planner │ │Research  │ │Analyst │ │Coder │ │Writer│  │
│  └────────┘ └──────────┘ └────────┘ └──────┘ └──────┘  │
│  ┌────────────────────────────────────────────────────┐  │
│  │                  Critic Agent                       │  │
│  └────────────────────────────────────────────────────┘  │
└──────────────────────┬──────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────┐
│  Tool Registry  │  Shared Memory  │  RAG Engine          │
│  (search, calc, │  (agent state,  │  (hybrid search,     │
│   code, files)  │   conversation) │   reranking, ingest) │
└──────────────────────┬──────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────┐
│  Ollama LLM  │  SQLite DB  │  File Storage               │
└─────────────────────────────────────────────────────────┘
```

## Agents

| Agent | Role |
|-------|------|
| **Planner** | Understands goals, breaks tasks into subtasks, creates execution plans |
| **Research** | Searches knowledge base, retrieves documents, collects evidence |
| **Analyst** | Evaluates information quality, detects contradictions, extracts insights |
| **Coder** | Generates code, explains implementations, reviews code quality |
| **Writer** | Produces final reports, creates summaries, formats output |
| **Critic** | Reviews all outputs, finds weaknesses, requests revisions |

## Quick Start

```bash
# Install
make install

# Start backend
make run

# Open browser
open http://localhost:8000
```

## Features

- **Multi-Agent Orchestration**: Six agents collaborate with shared memory
- **Tool-Calling Framework**: Calculator, web search, code execution, file I/O
- **RAG Knowledge Base**: Hybrid search (BM25 + vector) with cross-encoder reranking
- **Streaming Responses**: Real-time SSE streaming for all agent outputs
- **File Uploads**: PDF, DOCX, TXT ingestion with automatic chunking
- **JWT Authentication**: Optional auth with bcrypt password hashing
- **Evaluation Suite**: 50-question benchmark with hit rate, MRR, term overlap
- **Docker Deployment**: One-command deployment with docker-compose
- **Conversation Memory**: Persistent SQLite-backed chat history
- **Agent Execution Logs**: Full traceability of every agent action

## API Routes

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | System health check |
| GET | `/api/models` | List available Ollama models |
| GET/PUT | `/api/config` | Get/update system configuration |
| GET | `/api/tools` | List available tools |
| POST | `/api/chat` | Chat with streaming (supports RAG) |
| POST | `/api/agents/run` | Run multi-agent orchestration |
| GET | `/api/agents/` | List agents |
| GET | `/api/sessions` | List chat sessions |
| POST | `/api/sessions` | Create session |
| GET | `/api/tasks` | List tasks |
| GET | `/api/tasks/{id}/logs` | Get agent execution logs |
| POST | `/api/documents/upload` | Upload document |
| POST | `/api/eval/run` | Run evaluation |
| POST | `/api/auth/register` | Register user |
| POST | `/api/auth/login` | Login |

## Tech Stack

- **Backend**: FastAPI, SQLAlchemy, SQLite, Pydantic
- **AI**: Ollama (llama3.2, Qwen, Mistral)
- **RAG**: LangChain, ChromaDB, BM25, Cross-Encoder
- **Auth**: JWT, bcrypt, python-jose
- **Frontend**: Vanilla JS SPA (no build step)
- **Deploy**: Docker, docker-compose
- **Quality**: pytest, ruff, mypy, type hints everywhere

## Development

```bash
# Install with dev dependencies
make install

# Run tests
make test

# Run evaluation
make eval

# Type check
make typecheck

# Lint
make lint

# Docker
make docker
```

## Project Structure

```
backend/
├── main.py              # FastAPI entrypoint
├── config.py            # Pydantic settings
├── database.py          # SQLAlchemy models
├── auth.py              # JWT authentication
├── orchestrator.py      # Agent orchestration layer
├── ollama_client.py     # Ollama API client
├── agents/              # Six specialized agents
│   ├── base.py          # Base agent class
│   ├── planner.py
│   ├── research.py
│   ├── analyst.py
│   ├── coder.py
│   ├── writer.py
│   └── critic.py
├── tools/               # Tool-calling framework
│   └── base.py           # Tool registry + implementations
├── memory/              # Memory systems
│   ├── shared.py        # Agent shared memory
│   └── conversation.py  # Conversation history
├── rag/                 # RAG engine
│   └── __init__.py       # Hybrid search, reranking, ingestion
├── models/              # Pydantic schemas + state
│   ├── schemas.py
│   └── state.py
└── routes/              # API routes
    ├── auth.py, chat.py, agents.py
    ├── documents.py, tasks.py
    └── evaluation.py

frontend/                # Vanilla JS SPA
├── index.html, app.js
eval/                    # Evaluation suite
├── questions.json, runner.py
docker/                  # Docker setup
├── Dockerfile, docker-compose.yml
tests/                   # Test suite
scripts/                 # Utility scripts
```
