from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from eva.db.models import MemoryItem, ScheduledTask
from eva.plugins.loader import EvaPlugin, EvaTool


class RemindersService:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def save_memo(
        self,
        content: str,
        title: str | None = None,
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        async with self._session_factory() as session:
            item = MemoryItem(
                kind="memo",
                title=title,
                content=content,
                meta={"tags": tags or []},
            )
            session.add(item)
            await session.commit()
            await session.refresh(item)
            return {
                "id": item.id,
                "kind": item.kind,
                "title": item.title,
                "content": item.content,
            }

    async def list_memos(self, limit: int = 20) -> dict[str, Any]:
        async with self._session_factory() as session:
            stmt = (
                select(MemoryItem)
                .where(MemoryItem.kind == "memo")
                .order_by(MemoryItem.created_at.desc())
                .limit(limit)
            )
            rows = (await session.execute(stmt)).scalars().all()
            return {
                "items": [
                    {"id": r.id, "title": r.title, "content": r.content, "meta": r.meta}
                    for r in rows
                ]
            }

    async def schedule_task(
        self,
        task_type: str,  # "alarm" | "reminder"
        message: str,
        due_at: datetime,
        channel: str = "hud+voice",
    ) -> dict[str, Any]:
        async with self._session_factory() as session:
            task = ScheduledTask(
                task_type=task_type,
                message=message,
                due_at=due_at,
                status="pending",
                payload={"channel": channel},
            )
            session.add(task)
            await session.commit()
            await session.refresh(task)
            return {
                "id": task.id,
                "task_type": task.task_type,
                "message": task.message,
                "due_at": task.due_at.isoformat(),
                "status": task.status,
            }


def register(service: RemindersService | None = None) -> EvaPlugin:
    if service is None:
        return EvaPlugin(name="reminders", version="0.1.0", tools=[])
    return EvaPlugin(
        name="reminders",
        version="0.1.0",
        tools=[
            EvaTool(
                name="save_memo",
                description="Salva un memo o appunto rapido su PostgreSQL.",
                requires_confirmation=False,
                handler=service.save_memo,
            ),
            EvaTool(
                name="list_memos",
                description="Elenca i memo salvati più recenti.",
                requires_confirmation=False,
                handler=service.list_memos,
            ),
            EvaTool(
                name="schedule_task",
                description="Imposta una sveglia o un promemoria con messaggio personalizzato.",
                requires_confirmation=False,
                handler=service.schedule_task,
            ),
        ],
    )
