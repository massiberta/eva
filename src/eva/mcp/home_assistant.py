from dataclasses import dataclass
from typing import Any, Protocol


class McpSessionClient(Protocol):
    async def list_tools(self) -> list[dict[str, Any]]: ...
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]: ...


@dataclass
class HomeAssistantMcpClient:
    """Client MCP per Home Assistant con audit strutturato delle invocazioni."""

    session: McpSessionClient
    audit_repo: Any | None = None
    audit_prefix: str = "ha.mcp"

    async def list_tools(self) -> list[dict[str, Any]]:
        return await self.session.list_tools()

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        args = arguments or {}
        result = await self.session.call_tool(tool_name, args)
        if self.audit_repo is not None:
            await self.audit_repo.log(
                tool_name=f"{self.audit_prefix}.{tool_name}",
                input_data={"tool": tool_name, "arguments": args},
                output_data=result,
            )
        return result

    async def get_state(self, entity_id: str) -> dict[str, Any]:
        return await self.call_tool("get_state", {"entity_id": entity_id})

    async def call_service(
        self,
        domain: str,
        service: str,
        entity_id: str | None = None,
        service_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "domain": domain,
            "service": service,
        }
        if entity_id is not None:
            payload["entity_id"] = entity_id
        if service_data:
            payload["service_data"] = service_data
        return await self.call_tool("call_service", payload)
