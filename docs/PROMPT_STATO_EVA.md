# PROMPT_STATO_EVA

## 1. Architettura corrente e decisioni confermate
- Assistente cross-platform (Windows + macOS) con identità e wake word configurabili (default: "Eva").
- Orchestratore Python (`FastAPI` + `asyncio` + `Pydantic v2`) separato da HUD overlay (Tauri v2 / React + TypeScript) e motore vocale locale-first.
- Estensibilità ibrida: Plugin/Skill isolati caricati automaticamente da `src/eva/plugins/<nome>/plugin.py` + MCP Client (Home Assistant opzionale, attualmente non in uso / mantenuto come stub con audit).
- Persistenza unica su PostgreSQL 17 (`pgvector/pgvector:pg17` via Docker Compose) con accesso diretto Python (`SQLAlchemy 2` + `asyncpg`). **PostgREST definitivamente escluso.**
- Migrations Alembic rimandate: lo schema base resta in `src/eva/db/models.py` finché la struttura delle tabelle non si stabilizza.
- LLM Provider Layer agnostico: `LLMProvider` con `GeminiProvider` (Google AI Studio API) attivo e switch via `.env` verso Claude/Ollama. Resilienza lato provider con `system_instruction` e retry automatico con backoff esponenziale (`max_retries=3`, `base_delay_s=1.0`) sui codici temporanei `{429, 500, 503, 504}`.
- Vincolo dipendenze Python: `requires-python = ">=3.13"`, `sqlalchemy[asyncio]>=2.1.10` (`greenlet==3.5.6`) e `cryptography<45` per wheel precompilati su macOS Intel (`x86_64-apple-darwin`).
- Canale HUD <-> Orchestratore via WebSocket `/ws/hud` con stati (`idle`, `listening`, `thinking`, `speaking`), PTT, input testuale, card `pending_action` e `proactive_alert`.
- Frontend HUD in `hud/src/App.tsx` + `hud/src/styles.css` + `hud/src/vite-env.d.ts`: React 18 allineato (`@types/react-dom@^18.3.0`), `npm run typecheck` verde e suite Vitest (`hud/src/App.test.tsx`) verde (4/4 passati).
- Invio email sempre mediato da `pending_actions` con conferma esplicita (`approved: true/false`) e audit su `tool_audit_logs`.
- Notifiche proattive via `APScheduler` (`ProactiveScheduler`): sveglie parlanti (`hud+voice`) e avvisi imminenti call Teams con deduplicazione.
- Client MCP Home Assistant (`HomeAssistantMcpClient`) mantenuto come contratto/stub con audit automatico su `tool_audit_logs` (trasporto reale sospeso finché non sarà presente un'istanza Home Assistant).
- Entrypoint FastAPI (`src/eva/api/main.py`) con `lifespan`, `/health`, `HudBroadcaster`, iniezione esplicita di `orchestrator` in `create_app`, `_DEFAULT_SYSTEM_PROMPT` per fissare identità/lingua/uso fonti web e mount di `/ws/hud` collegato a `Orchestrator` in `src/eva/api/hud_ws.py`.
- Ricerca web locale fail-safe via `SearXNGTool` (`src/eva/tools/searxng.py`) su `/search?format=json` (`language=it-IT`), istanza Docker `searxng` su `http://127.0.0.1:8080` (`~/searxng/settings.yml` con `use_default_settings: true`, `server.limiter: false`, `search.formats: [html, json]`) e prefetch mirato in `Orchestrator` su trigger (`meteo`, `che tempo`, `notizie`, `news`, `oggi`, `prezzo`, `quotazione`, `orari`).
- Pipeline vocale (`src/eva/voice/pipeline.py`) con `AssistantState`, `VoiceConfig` (`faster_whisper`, `piper`/`edge_tts`, `models/it_IT-paola-medium.onnx`), protocolli `STTProvider` / `TTSProvider` e `VoicePipeline` (`matches_wake_word`, `handle_audio_turn`, `speak`), coperta da `tests/test_voice_pipeline.py` (4/4 passati).
- Sicurezza e storico Git: repository `https://github.com/massiberta/eva.git` ricreato su `main` con storico pulito (rimossi `node_modules/` e la chiave GCP da `.env.example`, `.env` escluso da `.gitignore`, `.pre-commit-config.yaml` presente nella root).
- Gate backend verificato: `ruff check`, `mypy` (28 file + verifica su `config.py`, `main.py`, `searxng.py`, `orchestrator.py`, `gemini.py`) e `pytest` verdi (13/13 suite precedente + 4/4 `tests/test_voice_pipeline.py`).
- Smoke test end-to-end reale verificato: `uvicorn` su `127.0.0.1:8000`, `GET /health` `200 OK`, WebSocket `/ws/hud` connesso, HUD su `http://localhost:5174` con identità **Eva** verificata, `503 UNAVAILABLE` gestiti con retry e query meteo su Cave (RM) arricchite tramite SearXNG JSON.
- Documentazione viva obbligatoria a fine step: aggiornare sia `docs/PROMPT_STATO_EVA.md` sia `docs/MANUALE_EVA.md` (includendo sempre la sezione 6.6 con i comandi `pytest` per i singoli test e lo stato dei test Vitest in `hud/`).

## 2. Stato moduli / plugin
- `repo & tooling` (`pyproject.toml`, `.pre-commit-config.yaml`, `.gitignore` puliti): `done`
- `core` (`config.py`, `orchestrator.py` + `tests/test_orchestrator.py`): `in_progress` (prefetch SearXNG + `str(response)` integrati; function calling nativo da valutare)
- `tools` (`src/eva/tools/searxng.py`): `done` (verificato con container Docker `searxng` su `127.0.0.1:8080`)
- `db` (`models.py` con JSONB + GIN): `done` (Alembic rimandato)
- `llm` (`base.py`, `factory.py`, `gemini.py`): `done` (`system_instruction` + retry/backoff su 429/500/503/504; `claude.py` e `ollama.py` predisposti)
- `plugins` (`loader.py` + `tests/test_plugin_loader.py`): `done`
- `plugins/web_search` (`plugin.py` + `tests/test_web_search_plugin.py`): `done`
- `plugins/email` (`plugin.py` + `imap_smtp.py` + `tests/test_email_plugin.py`): `done`
- `plugins/reminders` (`plugin.py` + `tests/test_reminders_plugin.py`): `done`
- `scheduler` (`src/eva/scheduler/engine.py` + `tests/test_scheduler_engine.py`): `done`
- `mcp` (`src/eva/mcp/home_assistant.py` + `tests/test_ha_mcp_client.py`): `deferred` (Home Assistant non presente; mantenuto come stub/mock con audit)
- `tests/conftest.py`: `done`
- `voice` (`src/eva/voice/pipeline.py` + `tests/test_voice_pipeline.py` - 4/4 passati): `done` (provider STT/TTS reali da collegare in seguito)
- `api` (`hud_ws.py` + `main.py` + `tests/test_api_main.py` + `tests/test_hud_ws.py`): `done` (wiring `Orchestrator` + `HudBroadcaster` + `_DEFAULT_SYSTEM_PROMPT` + `SearXNGTool` completato)
- `hud` (`hud/src/App.tsx`, `hud/vitest.config.ts`, `hud/src/test/setup.ts`, `hud/src/App.test.tsx` - 4/4 Vitest + `typecheck` verde): `done`
- `docs` (`PROMPT_STATO_EVA.md`, `MANUALE_EVA.md` incl. sez. 6.6 e stato Vitest): `done`

## 3. Struttura cartelle e file chiave
- `.gitignore`, `.pre-commit-config.yaml`, `.env.example`, `pyproject.toml`, `uv.lock`, `docker/docker-compose.yml`
- `~/searxng/settings.yml` (configurazione locale container SearXNG con formato `json` abilitato)
- `src/eva/core/config.py`, `src/eva/core/orchestrator.py`
- `src/eva/tools/searxng.py`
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
- `tests/conftest.py`, `tests/test_email_plugin.py`, `tests/test_reminders_plugin.py`, `tests/test_web_search_plugin.py`, `tests/test_plugin_loader.py`, `tests/test_scheduler_engine.py`, `tests/test_ha_mcp_client.py`, `tests/test_api_main.py`, `tests/test_hud_ws.py`, `tests/test_orchestrator.py`, `tests/test_voice_pipeline.py`
- `docs/PROMPT_STATO_EVA.md`, `docs/MANUALE_EVA.md`

## 4. Contratti / interfacce attivi
- `LLMProvider.generate(prompt, system, **kwargs) -> str`
- `GeminiProvider`: `system_instruction` + retry automatico con backoff esponenziale su `429`, `500`, `503`, `504`
- `SearXNGTool`: `search(query, num_results, language) -> list[SearchHit]`, `format_for_prompt(hits) -> str`
- `Orchestrator`: `handle_text(text) -> str` (con prefetch SearXNG su trigger web), `resolve_pending_action(action_id, approved) -> dict`
- `EvaPlugin` / `EvaTool` (`name`, `description`, `requires_confirmation`, `handler`)
- `EmailAdapter` (`fetch_recent`, `send`) implementato da `ImapSmtpAdapter`
- `EmailService`: `list_emails`, `prepare_send_email` -> `pending_actions`, `execute_pending_email(action_id, approved)`
- `RemindersService`: `save_memo`, `list_memos`, `schedule_task`
- `search_web(query, max_results, searxng_url)`
- `ProactiveScheduler`: `schedule_alarm`, `fire_alarm`, `enable_teams_polling`, `poll_teams_meetings`
- `HomeAssistantMcpClient`: `list_tools`, `call_tool`, `get_state`, `call_service` (stub/audit)
- `HudBroadcaster` / `create_app(scheduler, ha_mcp_client, orchestrator)` + `GET /health` + `WS /ws/hud`
- Tabelle DB: `memory_items`, `scheduled_tasks`, `pending_actions`, `tool_audit_logs`
- `VoicePipeline`: `matches_wake_word(transcript, require_wake_word) -> tuple[bool, str]`, `handle_audio_turn(pcm_bytes, require_wake_word) -> str | None`, `speak(text) -> bytes`
- `STTProvider.transcribe_pcm(pcm_bytes, sample_rate=16000) -> str` / `TTSProvider.synthesize_to_wav(text) -> bytes`

## 5. Stato Git, note operative e prossimo step
- Branch: `main` (storico pulito su `https://github.com/massiberta/eva.git`)
- Commit di chiusura tranche precedente: `test(voice): add unit tests for VoicePipeline and sync docs` (modifiche locali successive su `config.py`, `main.py`, `orchestrator.py`, `gemini.py` e `tools/searxng.py` da consolidare)
- Smoke test reale completato: `uvicorn eva.api.main:app --reload --host 127.0.0.1 --port 8000` + `GET /health` + `WS /ws/hud` + test HUD con `GEMINI_API_KEY` valida (attenzione nel `.env` a non avere prefissi duplicati `GEMINI_API_KEY=...` e a non esporre chiavi in chiaro nello storico shell) + SearXNG attivo su `127.0.0.1:8080`.
- Prossimo step: collegare/testare il flusso **PTT** reale con `VoicePipeline`, consolidare il commit delle modifiche (`searxng`, `orchestrator`, `gemini`, `main`, `docs`) e integrare le conferme azioni sensibili (`pending_actions` / `resolve_pending_action`) e la memoria persistente.
- Promemoria sicurezza: revocare/ruotare su Google Cloud / AI Studio la chiave GCP rimossa da `.env.example`.