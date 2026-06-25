from __future__ import annotations

import json
import uuid
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, desc, func
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from backend.auth import get_optional_user
from backend.database import get_async_session, User, ChatSession, Message
from backend.models.schemas import ChatRequest, SessionCreate, SessionInfo
from backend.ollama_client import ollama
from backend.config import get_settings
from backend.memory.conversation import ConversationMemory
from backend.rag import hybrid_search, rerank_documents

router = APIRouter(prefix="/api", tags=["chat"])
settings = get_settings()


@router.get("/models")
async def list_models():
    models = await ollama.list_models()
    return {"models": [{"id": m["name"], "name": m["name"], "size": _fmt_size(m.get("size", 0))} for m in models]}


@router.get("/sessions")
async def list_sessions(db: AsyncSession = Depends(get_async_session), user: User | None = Depends(get_optional_user)):
    query = select(ChatSession).order_by(desc(ChatSession.updated_at))
    if user:
        query = query.where(ChatSession.user_id == user.id)
    else:
        query = query.where(ChatSession.user_id.is_(None))
    result = await db.execute(query)
    sessions = result.scalars().all()
    return {
        "sessions": [
            SessionInfo(
                id=s.id,
                title=s.title,
                created_at=s.created_at.isoformat(),
                message_count=len(s.messages) if s.messages else 0,
            )
            for s in sessions
        ]
    }


@router.post("/sessions")
async def create_session(req: SessionCreate, db: AsyncSession = Depends(get_async_session), user: User | None = Depends(get_optional_user)):
    session = ChatSession(title=req.title, user_id=user.id if user else None)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return SessionInfo(id=session.id, title=session.title, created_at=session.created_at.isoformat())


@router.get("/sessions/{session_id}/messages")
async def get_messages(session_id: str, db: AsyncSession = Depends(get_async_session)):
    result = await db.execute(
        select(Message).where(Message.session_id == session_id).order_by(Message.created_at)
    )
    messages = result.scalars().all()
    return {
        "messages": [
            {"id": m.id, "role": m.role, "content": m.content, "agent_name": m.agent_name, "created_at": m.created_at.isoformat()}
            for m in messages
        ]
    }


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, db: AsyncSession = Depends(get_async_session)):
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    await db.delete(session)
    await db.commit()
    return {"ok": True}


@router.post("/chat")
async def chat(req: ChatRequest, db: AsyncSession = Depends(get_async_session), user: User | None = Depends(get_optional_user)):
    session_id = req.session_id or str(uuid.uuid4())

    if not req.session_id:
        session = ChatSession(id=session_id, title=req.message[:50], user_id=user.id if user else None)
        db.add(session)
        await db.commit()

    memory = ConversationMemory(session_id, db)
    await memory.add_message("user", req.message)

    history = await memory.get_formatted_history(limit=settings.max_history)

    async def event_generator():
        if req.use_rag:
            yield {"event": "rag_start", "data": json.dumps({"query": req.message})}
            results = await hybrid_search(req.message)
            if results:
                results = rerank_documents(req.message, results, top_k=settings.top_k)
                context = "\n\n".join(f"Source ({r['source']}):\n{r['content']}" for r in results)
                history.append({"role": "system", "content": f"Context from knowledge base:\n{context}"})
                yield {"event": "rag_context", "data": json.dumps({"sources": [r["source"] for r in results], "result_count": len(results)})}

        full = ""
        async for chunk in ollama.chat_stream(
            model=req.model or settings.default_model,
            messages=history,
            temperature=req.temperature,
            system=settings.system_prompt,
        ):
            if chunk.startswith("\n<|METADATA|>"):
                yield {"event": "metadata", "data": chunk[len("\n<|METADATA|>"):]}
            else:
                full += chunk
                yield {"event": "token", "data": json.dumps({"token": chunk})}

        await memory.add_message("assistant", full)
        yield {"event": "done", "data": json.dumps({"session_id": session_id, "full": full})}

    return EventSourceResponse(event_generator())


def _fmt_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    elif size < 1024 ** 2:
        return f"{size / 1024:.1f} KB"
    else:
        return f"{size / 1024 ** 2:.1f} MB"
