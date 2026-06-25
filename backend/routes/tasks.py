from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import get_optional_user
from backend.database import get_async_session, User, Task, AgentLog
from backend.models.schemas import TaskInfo

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("/")
async def list_tasks(db: AsyncSession = Depends(get_async_session), user: User | None = Depends(get_optional_user)):
    query = select(Task).order_by(desc(Task.created_at))
    if user:
        query = query.where(Task.user_id == user.id)
    result = await db.execute(query)
    tasks = result.scalars().all()
    return {
        "tasks": [
            TaskInfo(
                id=t.id, title=t.title, description=t.description,
                status=t.status, result=t.result, error=t.error,
                created_at=t.created_at.isoformat(), updated_at=t.updated_at.isoformat(),
            )
            for t in tasks
        ]
    }


@router.get("/{task_id}")
async def get_task(task_id: str, db: AsyncSession = Depends(get_async_session)):
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskInfo(
        id=task.id, title=task.title, description=task.description,
        status=task.status, result=task.result, error=task.error,
        created_at=task.created_at.isoformat(), updated_at=task.updated_at.isoformat(),
    )


@router.get("/{task_id}/logs")
async def get_task_logs(task_id: str, db: AsyncSession = Depends(get_async_session)):
    result = await db.execute(
        select(AgentLog).where(AgentLog.task_id == task_id).order_by(AgentLog.created_at)
    )
    logs = result.scalars().all()
    return {
        "logs": [
            {
                "id": log.id, "agent_name": log.agent_name, "action": log.action,
                "duration_ms": log.duration_ms, "status": log.status, "error": log.error,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ]
    }
