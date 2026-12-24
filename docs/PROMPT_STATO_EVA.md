# PROMPT_STATO_EVA

## 1. Architettura corrente e decisioni confermate
- Assistente cross-platform (Windows + macOS) con identità e wake word configurabili (default: "Eva").
- Orchestratore Python (`FastAPI` + `asyncio` + `Pydantic v2`) separato da HUD overlay (Tauri v2 / React + TypeScript) e motore vocale locale-first.
- Estensibilità ibrida: Plugin/Skill isolati caricati automaticamente da `src/eva/plugins/<nome>/plugin.py` + MCP Client (Home Assistant).
- Persistenza unica su PostgreSQL 17 (`pgvector/pgvector:pg17` via Docker Compose) con accesso diretto Python (`SQLAlchemy 2` + `asyncpg`). **PostgREST definitivamente escluso.**
- LLM Provider Layer agnostico: `LLMProvider` con `GeminiProvider` (Google AI Studio API) attivo e switch via `.env` verso Claude/Ollama.
- Vincolo dipendenze Python: `requires-python = ">=3.13"`, `sqlalchemy[asyncio]>=2.1.10` (`greenlet==3.5.6`) e `cryptography<45` per wheel precompilati su macOS Intel (`x86_64-apple-darwin`).
- Canale HUD <-> Orchestratore via WebSocket `/ws/hud` con stati (`idle`, `listening`, `thinking`, `speaking`), PTT, input testuale, card `pending_action` e `proactive_alert`.
- Frontend HUD in `hud/src/App.tsx` + `hud/src/styles.css` + `hud/src/vite-env.d.ts`: React 18 allineato (`@types/react-dom@^18.3.0`), `npm run typecheck` verde e suite Vitest (`hud/src/App.test.tsx`) verde (4/4 passati).
- Invio email sempre mediato da `pending_actions` con conferma esplicita (`approved: true/false`) e audit su `tool_audit_logs`.
- Notifiche proattive via `APScheduler` (`ProactiveScheduler`): sveglie parlanti (`hud+voice`) e avvisi imminenti call Teams con deduplicazione.
- Client MCP Home Assistant (`HomeAssistantMcpClient`) con audit automatico su `tool_audit_logs`.
- Entrypoint FastAPI (`src/eva/api/main.py`) con `lifespan`, `/health`, `HudBroadcaster`, iniezione esplicita di `orchestrator` e mount di `/ws/hud` collegato a `Orchestrator` in `src/eva/api/hud_ws.py`.
- Gate backend verificato: `ruff format`, `ruff check`, `mypy` (27 file) e `pytest` verde (incluso `tests/test_hud_ws.py`).
- Documentazione viva obbligatoria a fine step: aggiornare sia `docs/PROMPT_STATO_EVA.md` sia `docs/MANUALE_EVA.md` (includendo sempre la sezione 6.6 con i comandi `pytest` per i singoli test e lo stato dei test Vitest in `hud/`).

## 2. Stato moduli / plugin
- `repo & tooling` (`pyproject.toml` con ruff/mypy/pytest): `done`
- `core` (`config.py`, `orchestrator.py` + `tests/test_orchestrator.py`): `in_progress`
- `db` (`models.py` con JSONB + GIN): `done` (migrations Alembic da inizializzare)
- `llm` (`base.py`, `factory.py`, `gemini.py`): `done` (`claude.py` e `ollama.py` predisposti)
- `plugins` (`loader.py` + `tests/test_plugin_loader.py`): `done`
- `plugins/web_search` (`plugin.py` + `tests/test_web_search_plugin.py`): `done`
- `plugins/email` (`plugin.py` + `imap_smtp.py` + `tests/test_email_plugin.py`): `done`
- `plugins/reminders` (`plugin.py` + `tests/test_reminders_plugin.py`): `done`
- `scheduler` (`src/eva/scheduler/engine.py` + `tests/test_scheduler_engine.py`): `done`
- `mcp` (`src/eva/mcp/home_assistant.py` + `tests/test_ha_mcp_client.py`): `in_progress` (trasporto MCP reale da collegare)
- `tests/conftest.py`: `done`
- `voice` (`pipeline.py`, contratti STT/TTS IT + wake word): `in_progress`
- `api` (`hud_ws.py` + `main.py` + `tests/test_api_main.py` + `tests/test_hud_ws.py`): `done` (wiring `Orchestrator` + `HudBroadcaster` completato)
- `hud` (`hud/src/App.tsx`, `hud/vitest.config.ts`, `hud/src/test/setup.ts`, `hud/src/App.test.tsx` - 4/4 Vitest + `typecheck` verde): `done`
- `docs` (`PROMPT_STATO_EVA.md`, `MANUALE_EVA.md` incl. sez. 6.6 e stato Vitest): `done`

## 3. Struttura cartelle e file chiave
- `.gitignore`, `.pre-commit-config.yaml`, `.env.example`, `pyproject.toml`, `uv.lock`, `docker/docker-compose.yml`
- `src/eva/core/config.py`, `src/eva/core/orchestrator.py`
- `src/eva/db/models.py`
- `src/eva/llm/{base,factory,gemini}.py`
- `src/eva/plugins/loader.py`
- `src/eva/plugins/web_search/plugin.py`
- `src/eva/plugins/email/plugin.py`, `src/eva/plugins/email/imap_smtp.py`
- `src/eva/plugins/reminders/plugin.py`
- `src/eva/scheduler/engine.py`
- `src/eva/mcp/home_assistant.py`
- `src/eva/voice/pipeline.py`
- `src/eva/api/hud_ws.py`, `src/eva/api/main.py`
- `hud/package.json`, `hud/tsconfig.json`, `hud/vitest.config.ts`, `hud/src/App.tsx`, `hud/src/App.test.tsx`, `hud/src/test/setup.ts`, `hud/src/styles.css`, `hud/src/vite-env.d.ts`
- `tests/conftest.py`, `tests/test_email_plugin.py`, `tests/test_reminders_plugin.py`, `tests/test_web_search_plugin.py`, `tests/test_plugin_loader.py`, `tests/test_scheduler_engine.py`, `tests/test_ha_mcp_client.py`, `tests/test_api_main.py`, `tests/test_hud_ws.py`, `tests/test_orchestrator.py`
- `docs/PROMPT_STATO_EVA.md`, `docs/MANUALE_EVA.md`

## 4. Contratti / interfacce attivi
- `LLMProvider.generate(prompt, system, **kwargs) -> str`
- `Orchestrator`: `handle_text(text) -> str`, `resolve_pending_action(action_id, approved) -> dict`
- `EvaPlugin` / `EvaTool` (`name`, `description`, `requires_confirmation`, `handler`)
- `EmailAdapter` (`fetch_recent`, `send`) implementato da `ImapSmtpAdapter`
- `EmailService`: `list_emails`, `prepare_send_email` -> `pending_actions`, `execute_pending_email(action_id, approved)`
- `RemindersService`: `save_memo`, `list_memos`, `schedule_task`
- `search_web(query, max_results, searxng_url)`
- `ProactiveScheduler`: `schedule_alarm`, `fire_alarm`, `enable_teams_polling`, `poll_teams_meetings`
- `HomeAssistantMcpClient`: `list_tools`, `call_tool`, `get_state`, `call_service`
- `HudBroadcaster` / `create_app(scheduler, ha_mcp_client, orchestrator)` + `GET /health` + `WS /ws/hud`
- Tabelle DB: `memory_items`, `scheduled_tasks`, `pending_actions`, `tool_audit_logs`
- `VoicePipeline.matches_wake_word(transcript, require_wake_word) -> tuple[bool, str]`

## 5. Stato Git e prossimo step
- Branch: `feat/orchestrator-core`
- Ultimo commit suggerito: `feat(api): wire orchestrator into hud_ws and create_app, update docs`
- Prossimo step: eseguire la suite completa backend (`uv run pytest -v`) e frontend (`cd hud && npm run typecheck && npm test`), poi avviare il wiring del trasporto MCP reale o la pipeline vocale.
- Prerequisiti aperti: `npm run typecheck && npm test` verde in `hud/` (4/4); gate backend `uv run ruff format . && uv run ruff check . && uv run mypy && uv run pytest -v` verde.