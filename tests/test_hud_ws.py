from dataclasses import dataclass, field
from typing import Any

from fastapi.testclient import TestClient

from eva.api.main import create_app


@dataclass
class FakeOrchestrator:
    prompts: list[str] = field(default_factory=list)
    resolutions: list[tuple[str, bool]] = field(default_factory=list)

    async def handle_text(self, text: str) -> str:
        self.prompts.append(text)
        return f"Eva ha elaborato: {text}"

    async def resolve_pending_action(self, action_id: str, approved: bool) -> dict[str, Any]:
        self.resolutions.append((action_id, approved))
        return {"status": "executed" if approved else "cancelled"}


def test_hud_ws_user_text_and_confirm_action_flow() -> None:
    fake_orch = FakeOrchestrator()
    app = create_app(orchestrator=fake_orch)

    with TestClient(app) as client, client.websocket_connect("/ws/hud") as ws:
        initial = ws.receive_json()
        assert initial == {"type": "state", "state": "idle"}

        ws.send_json({"type": "user_text", "text": "Ciao Eva"})
        assert ws.receive_json() == {"type": "state", "state": "thinking"}
        assert ws.receive_json() == {"type": "state", "state": "speaking"}
        assert ws.receive_json() == {
            "type": "assistant_message",
            "text": "Eva ha elaborato: Ciao Eva",
        }
        assert ws.receive_json() == {"type": "state", "state": "idle"}
        assert fake_orch.prompts == ["Ciao Eva"]

        ws.send_json({"type": "confirm_action", "action_id": "act-99", "approved": True})
        assert ws.receive_json() == {
            "type": "action_resolved",
            "action_id": "act-99",
            "approved": True,
            "status": "executed",
        }
        assert fake_orch.resolutions == [("act-99", True)]
