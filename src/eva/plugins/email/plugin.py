from dataclasses import dataclass
from typing import Any, Protocol
from uuid import uuid4

from eva.plugins.loader import EvaPlugin, EvaTool


@dataclass
class EmailMessage:
    message_id: str
    provider: str
    sender: str
    subject: str
    body: str


class EmailAdapter(Protocol):
    async def fetch_recent(self, limit: int = 10) -> list[EmailMessage]: ...
    async def send(
        self, to: str, subject: str, body: str, account: str = "default"
    ) -> dict[str, Any]: ...


class EmailService:
    """Coordina provider multipli (Gmail/Outlook/IMAP-SMTP) e gate human-in-the-loop."""

    def __init__(
        self, adapters: dict[str, EmailAdapter], pending_repo: Any, audit_repo: Any
    ) -> None:
        self._adapters = adapters
        self._pending_repo = pending_repo
        self._audit_repo = audit_repo

    async def list_emails(self, provider: str = "default", limit: int = 10) -> dict[str, Any]:
        adapter = self._adapters[provider]
        messages = await adapter.fetch_recent(limit=limit)
        return {
            "provider": provider,
            "count": len(messages),
            "messages": [m.__dict__ for m in messages],
        }

    async def prepare_send_email(
        self,
        to: str,
        subject: str,
        body: str,
        provider: str = "default",
    ) -> dict[str, Any]:
        action_id = str(uuid4())
        payload = {"provider": provider, "to": to, "subject": subject, "body": body}
        summary = f"A: {to} | Oggetto: {subject} | Provider: {provider}"

        await self._pending_repo.create(
            action_id=action_id,
            plugin_name="email",
            action_type="send_email",
            summary=summary,
            payload=payload,
            status="awaiting_confirmation",
        )
        return {
            "status": "awaiting_confirmation",
            "action_id": action_id,
            "summary": summary,
            "preview": payload,
        }

    async def execute_pending_email(self, action_id: str, approved: bool) -> dict[str, Any]:
        record = await self._pending_repo.get(action_id)
        if record is None:
            return {"status": "not_found", "action_id": action_id}

        if not approved:
            await self._pending_repo.set_status(action_id, "cancelled")
            return {"status": "cancelled", "action_id": action_id}

        provider = record.payload["provider"]
        adapter = self._adapters[provider]
        result = await adapter.send(
            to=record.payload["to"],
            subject=record.payload["subject"],
            body=record.payload["body"],
            account=provider,
        )
        await self._pending_repo.set_status(action_id, "executed")
        await self._audit_repo.log(
            tool_name="email.send",
            input_data={
                "action_id": action_id,
                "to": record.payload["to"],
                "subject": record.payload["subject"],
            },
            output_data=result,
        )
        return {"status": "executed", "action_id": action_id, "result": result}


def register(service: EmailService | None = None) -> EvaPlugin:
    if service is None:
        return EvaPlugin(name="email", version="0.1.0", tools=[])
    return EvaPlugin(
        name="email",
        version="0.1.0",
        tools=[
            EvaTool(
                name="list_emails",
                description="Legge le email recenti da un provider configurato.",
                requires_confirmation=False,
                handler=service.list_emails,
            ),
            EvaTool(
                name="prepare_send_email",
                description="Prepara una bozza email e richiede conferma prima dell'invio.",
                requires_confirmation=True,
                handler=service.prepare_send_email,
            ),
        ],
    )
