from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from apscheduler.schedulers.asyncio import AsyncIOScheduler

NotificationCallback = Callable[[dict[str, Any]], Awaitable[None]]
SpeakCallback = Callable[[str], Awaitable[Any]]


@dataclass(frozen=True)
class TeamsMeeting:
    event_id: str
    title: str
    starts_at: datetime
    join_url: str | None = None
    organizer: str | None = None


class TeamsCalendarProvider(Protocol):
    async def list_upcoming_meetings(self, window_minutes: int = 30) -> list[TeamsMeeting]: ...


@dataclass
class ProactiveScheduler:
    """Motore di notifiche proattive basato su APScheduler."""

    on_notify: NotificationCallback
    on_speak: SpeakCallback | None = None
    teams_provider: TeamsCalendarProvider | None = None
    lead_minutes: int = 10
    timezone: Any = UTC
    _notified_teams_events: set[str] = field(default_factory=set, init=False)
    _scheduler: AsyncIOScheduler = field(init=False)

    def __post_init__(self) -> None:
        self._scheduler = AsyncIOScheduler(timezone=self.timezone)

    def start(self) -> None:
        if not self._scheduler.running:
            self._scheduler.start()

    def shutdown(self, wait: bool = False) -> None:
        if self._scheduler.running:
            self._scheduler.shutdown(wait=wait)

    def schedule_alarm(
        self,
        job_id: str,
        message: str,
        run_at: datetime,
        channel: str = "hud+voice",
    ) -> None:
        self._scheduler.add_job(
            self.fire_alarm,
            trigger="date",
            run_date=run_at,
            id=job_id,
            replace_existing=True,
            kwargs={"job_id": job_id, "message": message, "channel": channel},
        )

    async def fire_alarm(
        self,
        job_id: str,
        message: str,
        channel: str = "hud+voice",
    ) -> dict[str, Any]:
        event = {
            "type": "proactive_alert",
            "category": "alarm",
            "job_id": job_id,
            "message": message,
            "channel": channel,
            "fired_at": datetime.now(UTC).isoformat(),
        }
        await self.on_notify(event)
        if "voice" in channel and self.on_speak is not None:
            await self.on_speak(message)
        return event

    def enable_teams_polling(
        self,
        interval_seconds: int = 60,
        job_id: str = "teams_upcoming_poll",
    ) -> None:
        if self.teams_provider is None:
            return
        self._scheduler.add_job(
            self.poll_teams_meetings,
            trigger="interval",
            seconds=interval_seconds,
            id=job_id,
            replace_existing=True,
        )

    async def poll_teams_meetings(self, now: datetime | None = None) -> list[dict[str, Any]]:
        if self.teams_provider is None:
            return []

        current = now or datetime.now(UTC)
        meetings = await self.teams_provider.list_upcoming_meetings(
            window_minutes=max(self.lead_minutes * 2, 30)
        )
        threshold = current + timedelta(minutes=self.lead_minutes)
        dispatched: list[dict[str, Any]] = []

        for meeting in meetings:
            if meeting.event_id in self._notified_teams_events:
                continue
            if current <= meeting.starts_at <= threshold:
                self._notified_teams_events.add(meeting.event_id)
                minutes_left = max(0, int((meeting.starts_at - current).total_seconds() // 60))
                msg = f"Call Teams '{meeting.title}' tra {minutes_left} minuti."
                event = {
                    "type": "proactive_alert",
                    "category": "teams_meeting",
                    "event_id": meeting.event_id,
                    "title": meeting.title,
                    "starts_at": meeting.starts_at.isoformat(),
                    "join_url": meeting.join_url,
                    "message": msg,
                }
                await self.on_notify(event)
                dispatched.append(event)

        return dispatched
