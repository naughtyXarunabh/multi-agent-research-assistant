from __future__ import annotations

from typing import Optional
from datetime import datetime, timezone

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import Message, ChatSession


class ConversationMemory:
    def __init__(self, session_id: str, db: AsyncSession):
        self.session_id = session_id
        self.db = db

    async def add_message(
        self,
        role: str,
        content: str,
        agent_name: str | None = None,
        tool_calls: list[dict] | None = None,
    ) -> Message:
        msg = Message(
            session_id=self.session_id,
            role=role,
            content=content,
            agent_name=agent_name,
            tool_calls=tool_calls,
        )
        self.db.add(msg)
        await self.db.commit()
        await self.db.refresh(msg)
        return msg

    async def get_history(self, limit: int = 50) -> list[Message]:
        result = await self.db.execute(
            select(Message)
            .where(Message.session_id == self.session_id)
            .order_by(desc(Message.created_at))
            .limit(limit)
        )
        messages = list(reversed(result.scalars().all()))
        return messages

    async def get_formatted_history(self, limit: int = 20) -> list[dict]:
        messages = await self.get_history(limit)
        formatted = []
        for m in messages:
            entry = {"role": m.role, "content": m.content}
            if m.agent_name:
                entry["agent"] = m.agent_name
            formatted.append(entry)
        return formatted

    async def clear(self):
        await self.db.execute(
            Message.__table__.delete().where(Message.session_id == self.session_id)
        )
        await self.db.commit()
