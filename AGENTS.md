# AGENTS.md

WhatsApp-based biomedical incident reporting system. FastAPI + Supabase + WhatsApp Cloud API. Windows-only for local development; target deployment is Google Cloud Run.

## Start / Stop

```powershell
# Start (kills old processes, starts server + cloudflare tunnel)
scripts\iniciar.ps1

# Stop
scripts\detener.ps1

# Diagnose problems
scripts\diagnostico.ps1
```

**Always use `run.py`, never `python -m uvicorn` directly.** `run.py` sets `WindowsSelectorEventLoopPolicy` before uvicorn loads; without it psycopg/aiohttp crash with `ProactorEventLoop` error.

```powershell
venv\Scripts\python.exe run.py   # manual start
```

**Do NOT use uvicorn `--reload`.** It spawns child processes that survive kills and cause ghost processes on port 8000. Restart manually by killing python.exe and re-running.

## Windows-Only: Process Management

`app/main.py` runs `cleanup_old_processes()` on every import. It uses `netstat -ano` and `os.kill()` to find and kill anything on port 8000. This is Windows-only (uses `taskkill`, `netstat`). Do not attempt to port to Linux without rewriting this.

## Architecture

```
WhatsApp User -> Meta Cloud API -> Cloudflare Tunnel (trycloudflare.com)
  -> POST /webhook -> routes/webhook.py -> services/conversation_engine.py (FSM)
  -> models (SQLAlchemy) -> Supabase PostgreSQL
```

**Key files:**
- `run.py` — Entry point. Sets event loop policy, starts uvicorn.
- `app/main.py` — FastAPI app, process cleanup, lifespan.
- `services/conversation_engine.py` — Core FSM. `process_message()` returns `{"text", "buttons", "list"}`.
- `services/whatsapp.py` — `send_text_message`, `send_reply_buttons` (max 3), `send_list_message` (max 10, title max 24 chars).
- `routes/webhook.py` — Handles text (including `REPORTE_EQ:<ref>` QR), interactive (button_reply, list_reply), and image messages.
- `services/session_service.py` — Manages `ReportSession` (active/cancelled/completed).
- `services/whatsapp_inbound_service.py` — Idempotency by `whatsapp_message_id`.
- `services/equipment_service.py` — Lookups equipment by public QR identifier.
- `states/` — FSM state handlers. Each defines `validate_response`, `process_response`, `get_next_state`, optionally `get_buttons`/`get_list_options`.

## Database

- **Supabase PostgreSQL** via `psycopg[binary]` (NOT asyncpg — incompatible with Python 3.14).
- Connection pooler on port 6543 (PgBouncer transaction mode). Engine uses `connect_args={"prepare_threshold": None}` to avoid duplicate prepared-statement errors.
- **No migrations, no `create_all()`.** Tables must be created manually by running `schema_fase1.sql` in Supabase before first run.
- Phase 1 tables: `app_users`, `services`, `locations`, `equipment`, `equipment_assignments`, `report_sessions`, `whatsapp_inbound_messages`, `tickets`, `ticket_attachments`. All PKs are Python-generated UUID strings.
- `app_users` is separate from Supabase `auth.users`.
- `tickets.clinical_impact` is `INTEGER 1-5`. Technical priority is a separate `priority` field assigned later.
- `response_time_hours` column is `double precision`.
- Session uses `expire_on_commit=False` (async pattern).

## WhatsApp Interactive Messages

- **Reply buttons**: max 3. Used for confirmation flows and session management (continue/cancel).
- **List messages**: max 10 options, **title max 24 chars**, description max 72 chars. Used for clinical impact (1-5) and operational status.
- Button/list IDs are mapped back to text responses via `BUTTON_ID_MAP` in `conversation_engine.py`.

## Conversation Flow

Two entry points:
1. **QR scan**: user sends `REPORTE_EQ:<public_identifier>`. If found, equipment is linked silently (no confirmation); if not found, flow continues without equipment.
2. **Direct report**: user sends any message.

Both flows collect: service/area → location → equipment (if not provided by QR) → failure description → mandatory photo → clinical impact 1-5 → operational status → confirmation.

One active report session per phone number. To interrupt an active session, the user can send *cancelar* or *continuar*.

## Cloudflare Tunnel

- Uses `cloudflared tunnel --url http://localhost:8000` (quick tunnel).
- **URL changes every restart.** Must reconfigure webhook URL in Meta Developer Console each time.
- Meta webhook verify token: `mi_token_secreto_123`.
- Subscribe to `messages` field in Meta console.

## Secrets

All in `.env` (gitignored). Also plaintext in root: `clave db supabase.txt`, `claves whatsapp.txt`, `URI.txt`. WhatsApp token is long-lived (~60 day expiry).

## Testing

```powershell
venv\Scripts\python.exe -m pytest tests/ -v
```

- 18 synchronous unit tests in `tests/test_conversation.py` (state validation logic).
- 3 async integration tests in `tests/test_integration.py` (full direct report, QR report, idempotency). **These only run if `TEST_DATABASE_URL` is configured**; otherwise they are skipped to protect real data.
- `tests/conftest.py` forces `WindowsSelectorEventLoopPolicy` on Windows so psycopg async tests can run.

## Gotchas

- `report_sessions.temporary_data` is JSONB.
- On ticket cancellation, `temporary_data` is cleared and the session is marked `cancelled`.
- `user_service.py` is now used by `conversation_engine.py` for `AppUser` lookups.
- WhatsApp list option titles MUST be <= 24 chars or Meta API returns error 131009.
- `cleanup_old_processes()` runs on import — even during tests. Importing `app.main` triggers port scanning.
- `schema_fase1.sql` uses `TEXT` PKs because Python generates UUID strings; do not use `UUID` columns or inserts will fail.
