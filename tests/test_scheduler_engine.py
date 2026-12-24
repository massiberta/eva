from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from eva.scheduler.engine import ProactiveScheduler, TeamsMeeting


@dataclass
class FakeTeamsProvider:
    meetings: list[TeamsMeeting]

    async def list_upcoming_meetings(self, window_minutes: int = 30) -> list[TeamsMeeting]:
        _ = window_minutes
        return self.meetings


@pytest.mark.asyncio
async def test_fire_alarm_notifies_hud_and_speaks() -> None:
    notifications: list[dict[str, Any]] = []
    spoken: list[str] = []

    async def on_notify(event: dict[str, Any]) -> None:
        notifications.append(event)

    async def on_speak(text: str) -> None:
        spoken.append(text)

    scheduler = ProactiveScheduler(on_notify=on_notify, on_speak=on_speak)
    event = await scheduler.fire_alarm(
        job_id="alarm-1",
        message="Sveglia: riunione architettura.",
        channel="hud+voice",
    )

    assert event["category"] == "alarm"
    assert len(notifications) == 1
    assert spoken == ["Sveglia: riunione architettura."]


@pytest.mark.asyncio
async def test_poll_teams_meetings_deduplicates_and_filters_window() -> None:
    now = datetime(2026, 12, 24, 14, 0, tzinfo=UTC)
    provider = FakeTeamsProvider(
        meetings=[
            TeamsMeeting(
                event_id="m-soon",
                title="Sync Enablit",
                starts_at=now + timedelta(minutes=7),
                join_url="https://teams.microsoft.com/l/meetup-join/test",
            ),
            TeamsMeeting(
                event_id="m-later",
                title="Retro Sprint",
                starts_at=now + timedelta(minutes=45),
            ),
        ]
    )

    notifications: list[dict[str, Any]] = []

    async def on_notify(event: dict[str, Any]) -> None:
        notifications.append(event)

    scheduler = ProactiveScheduler(
        on_notify=on_notify,
        teams_provider=provider,
        lead_minutes=10,
    )

    first_batch = await scheduler.poll_teams_meetings(now=now)
    assert len(first_batch) == 1
    assert first_batch[0]["event_id"] == "m-soon"
    assert len(notifications) == 1

    # Second poll at same time must deduplicate
    second_batch = await scheduler.poll_teams_meetings(now=now)
    assert second_batch == []
    assert len(notifications) == 1
