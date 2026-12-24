from typing import Any

import pytest

from eva.api.main import HudBroadcaster, create_app
from eva.scheduler.engine import ProactiveScheduler


class FakeWebSocket:
    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.sent: list[dict[str, Any]] = []

    async def send_json(self, payload: dict[str, Any]) -> None:
        if self.should_fail:
            raise RuntimeError("socket closed")
        self.sent.append(payload)


@pytest.mark.asyncio
async def test_hud_broadcaster_prunes_stale_sockets() -> None:
    broadcaster = HudBroadcaster()
    healthy = FakeWebSocket(should_fail=False)
    broken = FakeWebSocket(should_fail=True)

    broadcaster.register(healthy)  # type: ignore[arg-type]
    broadcaster.register(broken)  # type: ignore[arg-type]

    event = {"type": "proactive_alert", "category": "alarm", "message": "Sveglia"}
    await broadcaster.broadcast(event)

    assert healthy.sent == [event]
    assert broken not in broadcaster.connections
    assert healthy in broadcaster.connections


@pytest.mark.asyncio
async def test_create_app_lifespan_starts_and_stops_scheduler() -> None:
    notifications: list[dict[str, Any]] = []

    async def on_notify(payload: dict[str, Any]) -> None:
        notifications.append(payload)

    scheduler = ProactiveScheduler(on_notify=on_notify)
    app = create_app(scheduler=scheduler)

    async with app.router.lifespan_context(app):
        assert app.state.scheduler is scheduler
        event = await scheduler.fire_alarm(job_id="boot-test", message="Pronta", channel="hud")
        assert event["job_id"] == "boot-test"

    assert len(notifications) == 1
