from dataclasses import dataclass
from typing import Any

import pytest

from eva.core.orchestrator import Orchestrator
from eva.llm.base import LLMProvider
from tests.conftest import FakeAuditRepo, FakePendingRepo


@dataclass
class FakeLLM(LLMProvider):
    last_prompt: str = ""
    last_system: str | None = None

    async def generate(self, prompt: str, system: str | None = None, **kwargs: Any) -> str:
        _ = kwargs
        self.last_prompt = prompt
        self.last_system = system
        return f"Risposta a: {prompt}"


@pytest.mark.asyncio
async def test_orchestrator_handle_text_and_resolve_action() -> None:
    llm = FakeLLM()
    pending = FakePendingRepo()
    audit = FakeAuditRepo()

    await pending.create(
        action_id="act-1",
        plugin_name="system",
        action_type="generic",
        summary="Azione di prova",
        payload={},
    )

    orch = Orchestrator(llm=llm, pending_repo=pending, audit_repo=audit)
    reply = await orch.handle_text("Che ore sono?")
    assert reply == "Risposta a: Che ore sono?"
    assert llm.last_system is not None

    resolved = await orch.resolve_pending_action("act-1", approved=True)
    assert resolved["status"] == "executed"
    assert pending.items["act-1"].status == "executed"
    assert len(audit.logs) == 1
    assert audit.logs[0]["tool"] == "pending_action.resolve"
