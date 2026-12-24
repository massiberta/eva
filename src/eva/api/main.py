from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import structlog
from fastapi import FastAPI, WebSocket
from starlette.websockets import WebSocketDisconnect

from eva.api.hud_ws import router as hud_router
from eva.mcp.home_assistant import HomeAssistantMcpClient
from eva.scheduler.engine import ProactiveScheduler

logger = structlog.get_logger(__name__)


@dataclass
class HudBroadcaster:
    """Gestisce le connessioni WebSocket HUD attive per il broadcast proattivo."""

    connections: set[WebSocket] = field(default_factory=set)

    def register(self, ws: WebSocket) -> None:
        self.connections.add(ws)

    def unregister(self, ws: WebSocket) -> None:
        self.connections.discard(ws)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        stale: list[WebSocket] = []
        for ws in list(self.connections):
            try:
                await ws.send_json(payload)
            except (WebSocketDisconnect, RuntimeError, OSError) as exc:
                logger.warning("hud_ws_send_failed", error=str(exc))
                stale.append(ws)
        for ws in stale:
            self.unregister(ws)


def create_app(
    scheduler: ProactiveScheduler | None = None,
    ha_mcp_client: HomeAssistantMcpClient | None = None,
    orchestrator: Any | None = None,
) -> FastAPI:
    broadcaster = HudBroadcaster()
    active_scheduler = scheduler or ProactiveScheduler(on_notify=broadcaster.broadcast)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.hud_broadcaster = broadcaster
        app.state.scheduler = active_scheduler
        app.state.ha_mcp_client = ha_mcp_client
        app.state.orchestrator = orchestrator

        active_scheduler.start()
        try:
            yield
        finally:
            active_scheduler.shutdown(wait=False)

    app = FastAPI(title="Eva Orchestrator", version="0.1.0", lifespan=lifespan)
    app.include_router(hud_router)

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "hud_connections": len(broadcaster.connections),
            "ha_mcp_configured": ha_mcp_client is not None,
            "orchestrator_configured": orchestrator is not None,
        }

    return app


app = create_app()
