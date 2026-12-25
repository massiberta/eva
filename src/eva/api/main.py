from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import structlog
from fastapi import FastAPI, WebSocket
from starlette.websockets import WebSocketDisconnect

from eva.api.hud_ws import router as hud_router
from eva.core.config import settings
from eva.mcp.home_assistant import HomeAssistantMcpClient
from eva.scheduler.engine import ProactiveScheduler

logger = structlog.get_logger(__name__)

_DEFAULT_SYSTEM_PROMPT = (
    f"Ti chiami {settings.eva_name}. Sei l'assistente personale vocale e testuale "
    "dell'utente, progettata per essere chiara, concisa e utile.\n"
    "- Rispondi sempre in italiano naturale e diretto.\n"
    "- Quando ti chiedono come ti chiami o chi sei, presentati come Eva.\n"
    "- Non presentarti come un'intelligenza artificiale generica creata da Google.\n"
    "- Quando nel prompt sono presenti 'Risultati web (SearXNG)', usali come fonte "
    "principale per rispondere con dati aggiornati (meteo, notizie, orari, prezzi) "
    "e cita brevemente la fonte se utile.\n"
    "- Se non hai risultati web aggiornati per una domanda in tempo reale, dillo "
    "con onestà senza inventare."
)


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


def _build_default_orchestrator() -> Any | None:
    provider_name = settings.llm_provider.strip().lower()

    if provider_name == "gemini":
        if not settings.gemini_api_key:
            logger.warning(
                "orchestrator_not_configured",
                provider="gemini",
                reason="missing_api_key",
            )
            return None
        try:
            from eva.core.orchestrator import Orchestrator
            from eva.llm.gemini import GeminiProvider
            from eva.tools.searxng import SearXNGTool

            provider = GeminiProvider(
                api_key=settings.gemini_api_key,
                model=settings.gemini_model,
            )
            searxng_tool = (
                SearXNGTool(
                    base_url=settings.searxng_url,
                    timeout_s=settings.searxng_timeout_s,
                )
                if settings.searxng_url
                else None
            )
            return Orchestrator(
                llm=provider,
                system_prompt=_DEFAULT_SYSTEM_PROMPT,
                searxng=searxng_tool,
            )
        except (ImportError, ValueError, RuntimeError, OSError) as exc:  # pragma: no cover
            logger.warning("orchestrator_init_failed", provider="gemini", error=str(exc))
            return None

    logger.warning(
        "orchestrator_not_configured",
        provider=provider_name,
        reason="unsupported_provider",
    )
    return None


def create_app(
    scheduler: ProactiveScheduler | None = None,
    ha_mcp_client: HomeAssistantMcpClient | None = None,
    orchestrator: Any | None = None,
) -> FastAPI:
    broadcaster = HudBroadcaster()
    active_scheduler = scheduler or ProactiveScheduler(on_notify=broadcaster.broadcast)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        active_orchestrator = (
            orchestrator if orchestrator is not None else _build_default_orchestrator()
        )
        app.state.hud_broadcaster = broadcaster
        app.state.scheduler = active_scheduler
        app.state.ha_mcp_client = ha_mcp_client
        app.state.orchestrator = active_orchestrator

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
            "orchestrator_configured": getattr(app.state, "orchestrator", None) is not None,
        }

    return app


app = create_app()