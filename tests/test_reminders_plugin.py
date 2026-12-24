from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest

from eva.db.models import MemoryItem, ScheduledTask
from eva.plugins.reminders.plugin import RemindersService


class FakeResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def scalars(self) -> "FakeResult":
        return self

    def all(self) -> list[Any]:
        return self._rows


@dataclass
class FakeAsyncSession:
    stored: list[Any] = field(default_factory=list)
    _next_id: int = 1

    def add(self, obj: Any) -> None:
        self.stored.append(obj)

    async def commit(self) -> None:
        for obj in self.stored:
            if getattr(obj, "id", None) is None:
                obj.id = self._next_id
                self._next_id += 1
            if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
                obj.created_at = datetime.now(UTC)

    async def refresh(self, obj: Any) -> None:
        return None

    async def execute(self, stmt: Any) -> FakeResult:
        _ = stmt
        memos = [obj for obj in self.stored if isinstance(obj, MemoryItem) and obj.kind == "memo"]
        memos.sort(key=lambda m: m.created_at, reverse=True)
        return FakeResult(memos)


def make_session_factory(session: FakeAsyncSession) -> Any:
    @asynccontextmanager
    async def _factory() -> Any:
        yield session

    return _factory


@pytest.mark.asyncio
async def test_reminders_service_memo_and_alarm() -> None:
    session = FakeAsyncSession()
    service = RemindersService(session_factory=make_session_factory(session))

    memo = await service.save_memo(
        content="Controllare preventivo ristrutturazione",
        title="Casa",
        tags=["lavori", "urgente"],
    )
    assert memo["id"] == 1
    assert memo["kind"] == "memo"
    assert memo["title"] == "Casa"

    listed = await service.list_memos(limit=10)
    assert len(listed["items"]) == 1
    assert listed["items"][0]["meta"]["tags"] == ["lavori", "urgente"]

    due_at = datetime(2026, 12, 25, 8, 30, tzinfo=UTC)
    task = await service.schedule_task(
        task_type="alarm",
        message="Buon Natale, sveglia attiva!",
        due_at=due_at,
        channel="hud+voice",
    )
    assert task["task_type"] == "alarm"
    assert task["status"] == "pending"
    assert task["due_at"] == due_at.isoformat()

    stored_tasks = [obj for obj in session.stored if isinstance(obj, ScheduledTask)]
    assert len(stored_tasks) == 1
    assert stored_tasks[0].payload == {"channel": "hud+voice"}
