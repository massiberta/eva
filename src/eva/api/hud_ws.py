from typing import Any

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

logger = structlog.get_logger(__name__)

router = APIRouter()


def _get_broadcaster(websocket: WebSocket) -> Any | None:
    return getattr(websocket.app.state, "hud_broadcaster", None)


def _get_orchestrator(websocket: WebSocket) -> Any | None:
    return getattr(websocket.app.state, "orchestrator", None)


async def _send_ws(websocket: WebSocket, payload: dict[str, Any]) -> None:
    await websocket.send_json(payload)


async def _broadcast_or_send(websocket: WebSocket, payload: dict[str, Any]) -> None:
    broadcaster = _get_broadcaster(websocket)
    if broadcaster is not None:
        await broadcaster.broadcast(payload)
        return
    await _send_ws(websocket, payload)


@router.websocket("/ws/hud")
async def hud_websocket(websocket: WebSocket) -> None:
    await websocket.accept()

    broadcaster = _get_broadcaster(websocket)
    if broadcaster is not None:
        broadcaster.register(websocket)

    try:
        await _send_ws(websocket, {"type": "state", "state": "idle"})

        while True:
            raw = await websocket.receive_json()
            if not isinstance(raw, dict):
                await _send_ws(
                    websocket,
                    {"type": "assistant_message", "text": "Payload WebSocket non valido."},
                )
                continue

            msg_type = raw.get("type")

            if msg_type == "ptt_start":
                await _send_ws(websocket, {"type": "state", "state": "listening"})

            elif msg_type == "ptt_stop":
                await _send_ws(websocket, {"type": "state", "state": "idle"})

            elif msg_type == "user_text":
                text = str(raw.get("text") or "").strip()
                if not text:
                    continue

                await _send_ws(websocket, {"type": "state", "state": "thinking"})
                orchestrator = _get_orchestrator(websocket)

                try:
                    if orchestrator is None:
                        reply = f"(stub) Ricevuto: {text}"
                    else:
                        reply = await orchestrator.handle_text(text)
                except Exception as exc:
                    logger.warning("hud_ws_orchestrator_failed", error=str(exc))
                    await _send_ws(
                        websocket,
                        {
                            "type": "assistant_message",
                            "text": "Errore durante la generazione della risposta (verifica la configurazione LLM).",
                        },
                    )
                    await _send_ws(websocket, {"type": "state", "state": "idle"})
                    continue

                await _send_ws(websocket, {"type": "state", "state": "speaking"})
                await _send_ws(websocket, {"type": "assistant_message", "text": reply})
                await _send_ws(websocket, {"type": "state", "state": "idle"})

            elif msg_type == "confirm_action":
                action_id = str(raw.get("action_id") or "").strip()
                approved = bool(raw.get("approved", False))
                if not action_id:
                    continue

                orchestrator = _get_orchestrator(websocket)
                try:
                    if orchestrator is None:
                        result_status = "executed" if approved else "cancelled"
                    else:
                        resolved = await orchestrator.resolve_pending_action(action_id, approved)
                        result_status = str(
                            resolved.get("status") or ("executed" if approved else "cancelled")
                        )
                except Exception as exc:
                    logger.warning(
                        "hud_ws_confirm_action_failed",
                        action_id=action_id,
                        error=str(exc),
                    )
                    result_status = "error"

                await _broadcast_or_send(
                    websocket,
                    {
                        "type": "action_resolved",
                        "action_id": action_id,
                        "approved": approved,
                        "status": result_status,
                    },
                )

            else:
                logger.warning("hud_ws_unknown_message_type", msg_type=msg_type)

    except WebSocketDisconnect:
        logger.info("hud_ws_disconnected")
    except (RuntimeError, OSError, ValueError) as exc:
        logger.warning("hud_ws_error", error=str(exc))
    finally:
        if broadcaster is not None:
            broadcaster.unregister(websocket)