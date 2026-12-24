from dataclasses import dataclass, field
from typing import Any

import pytest

from eva.mcp.home_assistant import HomeAssistantMcpClient
from tests.conftest import FakeAuditRepo


@dataclass
class FakeMcpSession:
    tools: list[dict[str, Any]] = field(default_factory=list)
    calls: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    async def list_tools(self) -> list[dict[str, Any]]:
        return self.tools

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((name, arguments))
        return {"ok": True, "tool": name, "arguments": arguments}


@pytest.mark.asyncio
async def test_ha_mcp_client_calls_service_and_logs_audit() -> None:
    session = FakeMcpSession(tools=[{"name": "call_service"}, {"name": "get_state"}])
    audit = FakeAuditRepo()
    client = HomeAssistantMcpClient(session=session, audit_repo=audit)

    tools = await client.list_tools()
    assert len(tools) == 2

    res = await client.call_service(
        domain="light",
        service="turn_on",
        entity_id="light.soggiorno",
        service_data={"brightness_pct": 60},
    )
    assert res["ok"] is True
    assert session.calls == [
        (
            "call_service",
            {
                "domain": "light",
                "service": "turn_on",
                "entity_id": "light.soggiorno",
                "service_data": {"brightness_pct": 60},
            },
        )
    ]
    assert len(audit.logs) == 1
    assert audit.logs[0]["tool"] == "ha.mcp.call_service"
