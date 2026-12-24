from dataclasses import dataclass
from typing import Any

from eva.llm.base import LLMProvider
from eva.plugins.email.plugin import EmailService


@dataclass
class Orchestrator:
    """Coordina input testuali, conferma azioni sensibili e audit."""

    llm: LLMProvider
    email_service: EmailService | None = None
    pending_repo: Any | None = None
    audit_repo: Any | None = None
    system_prompt: str = (
        "Sei Eva, un assistente personale italiano conciso, affidabile e orientato all'azione."
    )

    async def handle_text(self, text: str) -> str:
        cleaned = text.strip()
        if not cleaned:
            return "Non ho ricevuto alcun testo."
        return await self.llm.generate(prompt=cleaned, system=self.system_prompt)

    async def resolve_pending_action(
        self,
        action_id: str,
        approved: bool,
    ) -> dict[str, Any]:
        if self.email_service is not None:
            record = await self.email_service._pending_repo.get(action_id)
            if record is not None and record.action_type == "send_email":
                return await self.email_service.execute_pending_email(
                    action_id=action_id,
                    approved=approved,
                )

        status = "executed" if approved else "cancelled"
        if self.pending_repo is not None:
            await self.pending_repo.set_status(action_id, status)
        if self.audit_repo is not None:
            await self.audit_repo.log(
                tool_name="pending_action.resolve",
                input_data={"action_id": action_id, "approved": approved},
                output_data={"status": status},
            )
        return {"status": status, "action_id": action_id, "approved": approved}
