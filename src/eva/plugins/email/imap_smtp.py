import asyncio
import email
import imaplib
import logging
import smtplib
from dataclasses import dataclass
from email.header import decode_header
from email.message import EmailMessage as MimeEmailMessage
from email.message import Message
from typing import Any

from eva.plugins.email.plugin import EmailMessage

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ImapSmtpConfig:
    account_name: str
    imap_host: str
    imap_port: int
    smtp_host: str
    smtp_port: int
    username: str
    password: str  # Da caricare esclusivamente da .env (mai hardcodare o committare)
    use_ssl_imap: bool = True
    use_starttls_smtp: bool = True


def _decode_mime_header(raw_value: str | None) -> str:
    if not raw_value:
        return ""
    parts = decode_header(raw_value)
    decoded: list[str] = []
    for content, charset in parts:
        if isinstance(content, bytes):
            decoded.append(content.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(content)
    return "".join(decoded)


def _extract_plain_text(msg: Message, max_chars: int = 2000) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition") or "")
            if content_type == "text/plain" and "attachment" not in disposition:
                raw_payload = part.get_payload(decode=True)
                if isinstance(raw_payload, bytes):
                    charset = part.get_content_charset() or "utf-8"
                    return raw_payload.decode(charset, errors="replace")[:max_chars]
        return ""

    raw_payload = msg.get_payload(decode=True)
    if not isinstance(raw_payload, bytes):
        return ""
    charset = msg.get_content_charset() or "utf-8"
    return raw_payload.decode(charset, errors="replace")[:max_chars]


class ImapSmtpAdapter:
    """Adapter concreto riutilizzabile che soddisfa il Protocol EmailAdapter."""

    def __init__(self, config: ImapSmtpConfig) -> None:
        self._cfg = config

    def _fetch_sync(self, limit: int) -> list[EmailMessage]:
        imap = (
            imaplib.IMAP4_SSL(self._cfg.imap_host, self._cfg.imap_port)
            if self._cfg.use_ssl_imap
            else imaplib.IMAP4(self._cfg.imap_host, self._cfg.imap_port)
        )
        try:
            imap.login(self._cfg.username, self._cfg.password)
            imap.select("INBOX", readonly=True)
            status, data = imap.search(None, "ALL")
            if status != "OK" or not data or not data[0]:
                return []

            msg_ids = data[0].split()[-limit:]
            results: list[EmailMessage] = []
            for msg_id in reversed(msg_ids):
                f_status, msg_data = imap.fetch(msg_id, "(RFC822)")
                if f_status != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                    continue
                parsed = email.message_from_bytes(msg_data[0][1])
                results.append(
                    EmailMessage(
                        message_id=msg_id.decode("utf-8", errors="ignore"),
                        provider=self._cfg.account_name,
                        sender=_decode_mime_header(parsed.get("From")),
                        subject=_decode_mime_header(parsed.get("Subject")),
                        body=_extract_plain_text(parsed),
                    )
                )
            return results
        finally:
            try:
                imap.logout()
            except (imaplib.IMAP4.error, OSError) as exc:
                logger.debug("imap_logout_failed", extra={"error": str(exc)})

    def _send_sync(self, to: str, subject: str, body: str) -> dict[str, Any]:
        mime = MimeEmailMessage()
        mime["From"] = self._cfg.username
        mime["To"] = to
        mime["Subject"] = subject
        mime.set_content(body)

        with smtplib.SMTP(self._cfg.smtp_host, self._cfg.smtp_port, timeout=15) as smtp:
            if self._cfg.use_starttls_smtp:
                smtp.starttls()
            smtp.login(self._cfg.username, self._cfg.password)
            smtp.send_message(mime)

        return {
            "sent": True,
            "provider": self._cfg.account_name,
            "to": to,
            "subject": subject,
        }

    async def fetch_recent(self, limit: int = 10) -> list[EmailMessage]:
        return await asyncio.to_thread(self._fetch_sync, limit)

    async def send(
        self, to: str, subject: str, body: str, account: str = "default"
    ) -> dict[str, Any]:
        return await asyncio.to_thread(self._send_sync, to, subject, body)
