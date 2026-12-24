from dataclasses import dataclass, field
from typing import Any

import pytest

from eva.plugins.email.imap_smtp import ImapSmtpAdapter, ImapSmtpConfig
from eva.plugins.email.plugin import EmailMessage, EmailService


@dataclass
class PendingRecord:
    action_id: str
    plugin_name: str
    action_type: str
    summary: str
    payload: dict[str, Any]
    status: str = "awaiting_confirmation"


class InMemoryPendingRepo:
    def __init__(self) -> None:
        self.items: dict[str, PendingRecord] = {}

    async def create(
        self,
        action_id: str,
        plugin_name: str,
        action_type: str,
        summary: str,
        payload: dict[str, Any],
        status: str = "awaiting_confirmation",
    ) -> None:
        self.items[action_id] = PendingRecord(
            action_id=action_id,
            plugin_name=plugin_name,
            action_type=action_type,
            summary=summary,
            payload=payload,
            status=status,
        )

    async def get(self, action_id: str) -> PendingRecord | None:
        return self.items.get(action_id)

    async def set_status(self, action_id: str, status: str) -> None:
        self.items[action_id].status = status


@dataclass
class InMemoryAuditRepo:
    logs: list[dict[str, Any]] = field(default_factory=list)

    async def log(
        self, tool_name: str, input_data: dict[str, Any], output_data: dict[str, Any]
    ) -> None:
        self.logs.append({"tool": tool_name, "input": input_data, "output": output_data})


@pytest.mark.asyncio
async def test_imap_smtp_adapter_mocked_fetch_and_send(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cfg = ImapSmtpConfig(
        account_name="personal",
        imap_host="imap.example.test",
        imap_port=993,
        smtp_host="smtp.example.test",
        smtp_port=587,
        username="eva@example.test",
        password="secret-not-real",
    )
    adapter = ImapSmtpAdapter(cfg)

    sent_calls: list[tuple[str, str, str]] = []

    def fake_fetch_sync(limit: int) -> list[EmailMessage]:
        return [
            EmailMessage(
                message_id="1",
                provider="personal",
                sender="mario@example.test",
                subject="Aggiornamento",
                body="Ciao Eva, tutto ok.",
            )
        ][:limit]

    def fake_send_sync(to: str, subject: str, body: str) -> dict[str, Any]:
        sent_calls.append((to, subject, body))
        return {"sent": True, "provider": "personal", "to": to, "subject": subject}

    monkeypatch.setattr(adapter, "_fetch_sync", fake_fetch_sync)
    monkeypatch.setattr(adapter, "_send_sync", fake_send_sync)

    msgs = await adapter.fetch_recent(limit=5)
    assert len(msgs) == 1
    assert msgs[0].sender == "mario@example.test"

    res = await adapter.send("luigi@example.test", "Re: Ciao", "Ricevuto!")
    assert res["sent"] is True
    assert sent_calls == [("luigi@example.test", "Re: Ciao", "Ricevuto!")]


@pytest.mark.asyncio
async def test_email_service_human_in_the_loop_approve_and_cancel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cfg = ImapSmtpConfig(
        account_name="default",
        imap_host="imap.example.test",
        imap_port=993,
        smtp_host="smtp.example.test",
        smtp_port=587,
        username="eva@example.test",
        password="secret-not-real",
    )
    adapter = ImapSmtpAdapter(cfg)
    send_count = 0

    def fake_send_sync(to: str, subject: str, body: str) -> dict[str, Any]:
        nonlocal send_count
        send_count += 1
        return {"sent": True, "to": to, "subject": subject}

    monkeypatch.setattr(adapter, "_send_sync", fake_send_sync)

    pending_repo = InMemoryPendingRepo()
    audit_repo = InMemoryAuditRepo()
    service = EmailService(
        adapters={"default": adapter}, pending_repo=pending_repo, audit_repo=audit_repo
    )

    # 1) Prepara bozza: NON deve inviare l'email
    draft = await service.prepare_send_email(
        to="cliente@example.test",
        subject="Preventivo",
        body="In allegato i dettagli.",
    )
    assert draft["status"] == "awaiting_confirmation"
    assert send_count == 0
    action_id = draft["action_id"]

    # 2) Annulla una seconda bozza: NON deve inviare
    draft_cancel = await service.prepare_send_email(
        to="spam@example.test",
        subject="Test",
        body="Da annullare.",
    )
    cancel_res = await service.execute_pending_email(draft_cancel["action_id"], approved=False)
    assert cancel_res["status"] == "cancelled"
    assert send_count == 0

    # 3) Approva la prima bozza: ORA invia e scrive audit log
    exec_res = await service.execute_pending_email(action_id, approved=True)
    assert exec_res["status"] == "executed"
    assert send_count == 1
    assert pending_repo.items[action_id].status == "executed"
    assert len(audit_repo.logs) == 1
    assert audit_repo.logs[0]["tool"] == "email.send"
