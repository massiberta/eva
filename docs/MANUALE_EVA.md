# MANUALE_EVA

## 1. Panoramica architetturale
Eva è un assistente AI personale cross-platform (Windows e macOS) basato su:
- **Orchestratore Python** (`FastAPI`, `asyncio`, `Pydantic v2`) con routing verso `LLMProvider`, plugin locali e client MCP (Home Assistant mantenuto come stub/audit opzionale).
- **Persistenza PostgreSQL 17** (`pgvector/pgvector:pg17`) tramite `SQLAlchemy 2` (`asyncpg`), senza PostgREST. Migrations Alembic rimandate finché lo schema base non si stabilizza.
- **Canale real-time HUD** su WebSocket `/ws/hud` (`HudBroadcaster`) per stati (`idle`, `listening`, `thinking`, `speaking`), PTT, conferme human-in-the-loop e `proactive_alert`.
- **Pipeline vocale locale-first** (`src/eva/voice/pipeline.py`) con wake word configurabile, stati `AssistantState` e contratti `STTProvider` / `TTSProvider` per `faster_whisper`, `piper` (`models/it_IT-paola-medium.onnx`) ed `edge_tts`.
- **Frontend HUD** in React + TypeScript (`hud/src/App.tsx`, `hud/src/styles.css`, `hud/src/vite-env.d.ts`), progettato per integrazione Tauri v2.

## 2. Struttura del repository
- `src/eva/core/`: `config.py`, `orchestrator.py`
- `src/eva/db/`: `models.py` (`memory_items`, `scheduled_tasks`, `pending_actions`, `tool_audit_logs`)
- `src/eva/llm/`: `base.py`, `factory.py`, `gemini.py` (predisposizioni per Claude/Ollama)
- `src/eva/plugins/`: `loader.py`, `web_search/plugin.py`, `email/{plugin,imap_smtp}.py`, `reminders/plugin.py`
- `src/eva/scheduler/engine.py`: `ProactiveScheduler` (`APScheduler`, sveglie parlanti, polling Teams con deduplicazione)
- `src/eva/mcp/home_assistant.py`: `HomeAssistantMcpClient` con audit su `tool_audit_logs` (stub/opzionale)
- `src/eva/voice/pipeline.py`: `AssistantState`, `VoiceConfig`, `STTProvider`, `TTSProvider`, `VoicePipeline`
- `src/eva/api/`: `main.py` (`create_app`, `lifespan`, `/health`, `HudBroadcaster`), `hud_ws.py` (`/ws/hud`)
- `hud/`: `package.json`, `tsconfig.json`, `vitest.config.ts`, `src/App.tsx`, `src/App.test.tsx`, `src/test/setup.ts`, `src/styles.css`, `src/vite-env.d.ts`
- `tests/`: suite unitaria e di integrazione con `conftest.py` (17 test totali con `test_voice_pipeline.py`)

## 3. Contratti e flussi principali
- **Routing testuale e conferme**: `Orchestrator.handle_text(text)` e `Orchestrator.resolve_pending_action(action_id, approved)`, collegati a `/ws/hud` tramite `app.state.orchestrator` (iniettato da `create_app`) e `HudBroadcaster`.
- **Pipeline vocale**: `VoicePipeline.handle_audio_turn(pcm_bytes, require_wake_word)` transiziona su `LISTENING`, trascrive con `STTProvider`, verifica la wake word e inoltra il comando via `on_transcript` (oppure torna su `IDLE` se vuoto/non accettato). `VoicePipeline.speak(text)` transiziona su `SPEAKING`, sintetizza con `TTSProvider` e ripristina `IDLE`.
- **Email human-in-the-loop**: `EmailService.prepare_send_email` crea un record in `pending_actions`; l'invio avviene solo dopo conferma esplicita via `execute_pending_email`.
- **Notifiche proattive**: `ProactiveScheduler` invia payload `proactive_alert` (`alarm` o `teams_meeting` con `join_url` validato `https:` in HUD).

## 4. Configurazione, Git e tooling
- Python `>=3.13` gestito con `uv`.
- In `pyproject.toml`:
  - `[tool.mypy]` usa `mypy_path = "src"` ed `explicit_package_bases = true`.
  - `[tool.pytest.ini_options]` imposta `pythonpath = ["."]` e `asyncio_mode = "auto"`.
- `.pre-commit-config.yaml` nella root esegue `uv run ruff format --check` e `uv run ruff check` sui file Python.
- `.gitignore` esclude `.env`, `node_modules/`, `hud/node_modules/`, `hud/dist/`, `.venv/` e cache locali.
- Repository GitHub: `https://github.com/massiberta/eva.git` (branch `main`, storico ripulito da `node_modules` e segreti).
- Frontend `hud/`: React 18 (`@types/react-dom@^18.3.0`), Vitest + React Testing Library (`jsdom`). Stato attuale: `npm run typecheck` verde e `npm test` **4/4 passati** (`hud/src/App.test.tsx`).

## 5. Gate di qualità completo
```bash
uv run ruff format . && uv run ruff check . && uv run mypy && uv run pytest -v
```

Controllo e test frontend:
```bash
cd hud && npm run typecheck && npm test
```

## 6. Esecuzione test e diagnostica

### 6.1 Suite completa backend
```bash
uv run pytest -v
```

### 6.2 Test API, WebSocket e broadcaster
```bash
uv run pytest tests/test_api_main.py tests/test_hud_ws.py -v
```

### 6.3 Test Orchestrator e Voice Pipeline
```bash
uv run pytest tests/test_orchestrator.py tests/test_voice_pipeline.py -v
```

### 6.4 Test Scheduler e MCP Home Assistant
```bash
uv run pytest tests/test_scheduler_engine.py -v
uv run pytest tests/test_ha_mcp_client.py -v
```

### 6.5 Test Plugin e Frontend (Vitest)
```bash
uv run pytest tests/test_plugin_loader.py -v
uv run pytest tests/test_email_plugin.py -v
uv run pytest tests/test_reminders_plugin.py -v
uv run pytest tests/test_web_search_plugin.py -v
```

Frontend (`hud/`):
```bash
cd hud && npm test
```

### 6.6 Comandi pytest per i singoli test
- `test_hud_broadcaster_prunes_stale_sockets`:
  ```bash
  uv run pytest tests/test_api_main.py -k test_hud_broadcaster_prunes_stale_sockets -v
  ```
- `test_create_app_lifespan_starts_and_stops_scheduler`:
  ```bash
  uv run pytest tests/test_api_main.py -k test_create_app_lifespan_starts_and_stops_scheduler -v
  ```
- `test_hud_ws_user_text_and_confirm_action_flow`:
  ```bash
  uv run pytest tests/test_hud_ws.py -k test_hud_ws_user_text_and_confirm_action_flow -v
  ```
- `test_orchestrator_handle_text_and_resolve_action`:
  ```bash
  uv run pytest tests/test_orchestrator.py -k test_orchestrator_handle_text_and_resolve_action -v
  ```
- `test_matches_wake_word_variants`:
  ```bash
  uv run pytest tests/test_voice_pipeline.py -k test_matches_wake_word_variants -v
  ```
- `test_handle_audio_turn_dispatches_command`:
  ```bash
  uv run pytest tests/test_voice_pipeline.py -k test_handle_audio_turn_dispatches_command -v
  ```
- `test_handle_audio_turn_rejects_missing_wake_word`:
  ```bash
  uv run pytest tests/test_voice_pipeline.py -k test_handle_audio_turn_rejects_missing_wake_word -v
  ```
- `test_speak_returns_wav_and_resets_state`:
  ```bash
  uv run pytest tests/test_voice_pipeline.py -k test_speak_returns_wav_and_resets_state -v
  ```
- `test_ha_mcp_client_calls_service_and_logs_audit`:
  ```bash
  uv run pytest tests/test_ha_mcp_client.py -k test_ha_mcp_client_calls_service_and_logs_audit -v
  ```
- `test_fire_alarm_notifies_hud_and_speaks`:
  ```bash
  uv run pytest tests/test_scheduler_engine.py -k test_fire_alarm_notifies_hud_and_speaks -v
  ```
- `test_poll_teams_meetings_deduplicates_and_filters_window`:
  ```bash
  uv run pytest tests/test_scheduler_engine.py -k test_poll_teams_meetings_deduplicates_and_filters_window -v
  ```
- `test_load_plugins_from_temp_dir`:
  ```bash
  uv run pytest tests/test_plugin_loader.py -k test_load_plugins_from_temp_dir -v
  ```
- `test_imap_smtp_adapter_mocked_fetch_and_send`:
  ```bash
  uv run pytest tests/test_email_plugin.py -k test_imap_smtp_adapter_mocked_fetch_and_send -v
  ```
- `test_email_service_human_in_the_loop_approve_and_cancel`:
  ```bash
  uv run pytest tests/test_email_plugin.py -k test_email_service_human_in_the_loop_approve_and_cancel -v
  ```
- `test_reminders_service_memo_and_alarm`:
  ```bash
  uv run pytest tests/test_reminders_plugin.py -k test_reminders_service_memo_and_alarm -v
  ```
- `test_web_search_unconfigured_fallback`:
  ```bash
  uv run pytest tests/test_web_search_plugin.py -k test_web_search_unconfigured_fallback -v
  ```
- `test_web_search_searxng_mocked`:
  ```bash
  uv run pytest tests/test_web_search_plugin.py -k test_web_search_searxng_mocked -v
  ```