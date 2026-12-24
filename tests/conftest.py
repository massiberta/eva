from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest

from eva.db.models import MemoryItem


@dataclass
class FakePendingRecord:
    action_id: str
    plugin_name: str
    action_type: str
    summary: str
    payload: dict[str, Any]
    status: str = "awaiting_confirmation"


class FakePendingRepo:
    def __init__(self) -> None:
        self.items: dict[str, FakePendingRecord] = {}

    async def create(
        self,
        action_id: str,
        plugin_name: str,
        action_type: str,
        summary: str,
        payload: dict[str, Any],
        status: str = "awaiting_confirmation",
    ) -> None:
        self.items[action_id] = FakePendingRecord(
            action_id=action_id,
            plugin_name=plugin_name,
            action_type=action_type,
            summary=summary,
            payload=payload,
            status=status,
        )

    async def get(self, action_id: str) -> FakePendingRecord | None:
        return self.items.get(action_id)

    async def set_status(self, action_id: str, status: str) -> None:
        self.items[action_id].status = status


@dataclass
class FakeAuditRepo:
    logs: list[dict[str, Any]] = field(default_factory=list)

    async def log(
        self, tool_name: str, input_data: dict[str, Any], output_data: dict[str, Any]
    ) -> None:
        self.logs.append({"tool": tool_name, "input": input_data, "output": output_data})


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


class FakeSessionFactory:
    def __init__(self, session: FakeAsyncSession) -> None:
        self.session = session

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[FakeAsyncSession]:
        yield self.session


@pytest.fixture
def fake_pending_repo() -> FakePendingRepo:
    return FakePendingRepo()


@pytest.fixture
def fake_audit_repo() -> FakeAuditRepo:
    return FakeAuditRepo()


@pytest.fixture
def fake_session_factory() -> Callable[[], Any]:
    return FakeSessionFactory(FakeAsyncSession())
