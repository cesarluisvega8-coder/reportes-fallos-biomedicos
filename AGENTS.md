# AGENTS.md

WhatsApp-based biomedical incident reporting system. FastAPI + Supabase + Google Sheets + WhatsApp Cloud API. Windows-only.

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
  -> services/google_sheets_service.py -> Google Sheets
```

**Key files:**
- `run.py` — Entry point. Sets event loop policy, starts uvicorn.
- `app/main.py` — FastAPI app, process cleanup, lifespan (sheet polling).
- `services/conversation_engine.py` — Core FSM. `process_message()` returns `{"text", "buttons", "list"}`.
- `services/whatsapp.py` — `send_text_message`, `send_reply_buttons` (max 3), `send_list_message` (max 10, title max 24 chars).
- `routes/webhook.py` — Handles text, interactive (button_reply, list_reply), and image messages.
- `services/google_sheets_service.py` — Bidirectional sync. `sync_from_sheet()` is **synchronous** (blocks event loop).
- `states/` — FSM state handlers. Each defines `validate_response`, `process_response`, `get_next_state`, optionally `get_buttons`/`get_list_options`.

## Database

- **Supabase PostgreSQL** via `psycopg[binary]` (NOT asyncpg — incompatible with Python 3.14).
- Connection pooler on port 6543 (PgBouncer transaction mode).
- **No migrations, no `create_all()`.** Tables must be created manually in Supabase dashboard before first run.
- Three tables: `users`, `tickets`, `conversation_states`. All PKs are Python-generated UUID strings.
- `response_time` column in tickets is `double precision` (NOT `interval` — causes `Unknown PG numeric type: 1186` if mismatched).
- Session uses `expire_on_commit=False` (async pattern).

## WhatsApp Interactive Messages

- **Reply buttons**: max 3. Used for SI/NO questions and photo/confirmation flows.
- **List messages**: max 10 options, **title max 24 chars**, description max 72 chars. Used for impact level and operational status.
- Button/list IDs are mapped back to text responses via `BUTTON_ID_MAP` in `conversation_engine.py`.

## Cloudflare Tunnel

- Uses `cloudflared tunnel --url http://localhost:8000` (quick tunnel).
- **URL changes every restart.** Must reconfigure webhook URL in Meta Developer Console each time.
- Meta webhook verify token: `mi_token_secreto_123`.
- Subscribe to `messages` field in Meta console.

## Secrets

All in `.env` (gitignored). Also plaintext in root: `clave db supabase.txt`, `claves whatsapp.txt`, `URI.txt`. Google service account JSON in root (gitignored). WhatsApp token is long-lived (~60 day expiry).

## Testing

```powershell
venv\Scripts\python.exe -m pytest tests/ -v
```

Only 5 synchronous unit tests in `tests/test_conversation.py` (state validation logic). No integration tests, no async tests, no DB tests.

## Gotchas

- `google_sheets_credentials_file` is a **relative path** — only works when CWD is project root.
- `conversation_states.collected_data` stores JSON as a Text column (not JSONB).
- On ticket cancellation, `collected_data` is NOT cleared (stale data persists).
- `user_service.py` exists but is never imported — duplicate user logic in `conversation_engine.py`.
- Google Sheets sync functions (`ensure_headers`, `add_ticket_row`) are synchronous, called inside async context.
- WhatsApp list option titles MUST be <= 24 chars or Meta API returns error 131009.
- `cleanup_old_processes()` runs on import — even during tests. Importing `app.main` triggers port scanning.
