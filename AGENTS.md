# AGENTS.md

Biomedical asset and incident reporting system. The current implementation is FastAPI + Supabase + WhatsApp Cloud API, developed locally on Windows and intended for Google Cloud Run. The product combines WhatsApp-based incident reporting with an internal portal for equipment records, tickets, work orders, preventive maintenance, calibrations, and role-based access.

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
- `core/auth.py` — JWT validation against Supabase Auth, `CurrentUser`, and role guards (`require_roles`, `require_admin`, `require_biomedical`, `require_technician_or_higher`).
- `routes/staff_profiles.py` — Portal user profile management (admin creates profiles; users read their own).
- `routes/config.py` — Public config endpoint exposing `supabase_url` and `supabase_anon_key` to the frontend.
- `static/` — Minimal vanilla JS SPA portal: login (Supabase Auth), dashboard, ticket list, and ticket detail with linked service orders.
- `states/` — FSM state handlers. Each defines `validate_response`, `process_response`, `get_next_state`, optionally `get_buttons`/`get_list_options`.

## Database

- **Supabase PostgreSQL** via `psycopg[binary]` (NOT asyncpg — incompatible with Python 3.14).
- Connection pooler on port 6543 (PgBouncer transaction mode). Engine uses `connect_args={"prepare_threshold": None}`, `pool_pre_ping=True`, and `pool_recycle=600` to avoid stale connections and duplicate prepared-statement errors.
- **No migrations, no `create_all()`.** Tables must be created manually by running `schema_fase1.sql` and then `schema_fase2.sql` in Supabase before first run.
- Both schema scripts enable RLS on public tables and define no direct-client policies yet. App access is through the trusted FastAPI backend; do not expose the service-role key or enable broad Data API policies.
- Phase 1 tables: `app_users`, `services`, `locations`, `equipment`, `equipment_assignments`, `report_sessions`, `whatsapp_inbound_messages`, `tickets`, `ticket_attachments`. All PKs are Python-generated UUID strings.
- Phase 2 tables: `staff_profiles`, `equipment_document_types`, `equipment_document_requirements`, `equipment_documents`, `maintenance_plan_templates`, `maintenance_plan_template_tasks`, `equipment_maintenance_plans`, `service_orders`, `service_order_tasks`, `calibrations`.
- `app_users` is separate from Supabase `auth.users`; `staff_profiles` links portal users to `auth.users`.
- `tickets.clinical_impact` is `INTEGER 1-5`. Technical priority is a separate `priority` field assigned later.
- `response_time_hours` column is `double precision`.
- Session uses `expire_on_commit=False` (async pattern).

## Portal Authentication and Roles

- Portal endpoints require a valid Supabase Auth JWT in the `Authorization: Bearer <token>` header.
- JWT is validated against Supabase JWKS (`{supabase_url}/auth/v1/.well-known/jwks.json`) using RS256.
- `staff_profiles` links the auth user (`auth_user_id`) to a portal role: `admin`, `biomedical_engineer`, `technician`, or `viewer`.
- Default access policy:
  - `viewer`: read-only access to tickets, equipment, dashboard, and equipment file.
  - `technician`: viewer permissions plus create/update/delete on tickets, equipment, work orders, tasks, documents, maintenance plans, and calibrations.
  - `biomedical_engineer`: technician permissions (intended for escalation and priority management).
  - `admin`: full access including `equipment_document_types` catalog and `staff_profiles` management.
- WhatsApp webhook (`/webhook`) and health check (`/health`) remain public.

## WhatsApp Interactive Messages

- **Reply buttons**: max 3. Used for confirmation flows and session management (continue/cancel).
- **List messages**: max 10 options, **title max 24 chars**, description max 72 chars. Used for clinical impact (1-5) and operational status.
- Button/list IDs are mapped back to text responses via `BUTTON_ID_MAP` in `conversation_engine.py`.

## Conversation Flow

Two entry points:
1. **QR scan**: user sends `REPORTE_EQ:<public_identifier>`. For an active equipment record, the flow silently links the equipment and loads its current service/location assignment. It asks only for missing service/location data and skips the equipment-name question. A known reporter sees the equipment and assignment context alongside the next prompt; a new reporter starts with the name question, then sees the equipment context when the flow reaches the failure description. A QR equipment with no assignment still skips the equipment-name question. An unknown QR continues like a direct report, without linking an equipment record.
2. **Direct report**: user sends any message; collect service/area, location, and equipment name as free text.

Both paths then collect: failure description → mandatory photo → clinical impact 1-5 → operational status → confirmation. Do not add questions about patients or staff involved in the incident.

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

- Unit tests in `tests/test_conversation.py` cover state validation and QR prefilled-field transitions.
- Async integration tests in `tests/test_integration.py` cover direct and QR reports (assigned, unassigned, partial assignment) and idempotency. `tests/conftest.py` loads `.env`, requires `TEST_DATABASE_URL`, and verifies its Supabase project ref differs from `DATABASE_URL`; it never falls back to the application database.
- `tests/test_auth.py` covers JWT/role guards: anonymous requests are rejected, viewers can read but not write, technicians can write, and admins manage document types.
- Integration test client fixtures override `get_current_user` with mock `CurrentUser` objects to avoid real JWT validation against Supabase.
- `tests/conftest.py` forces `WindowsSelectorEventLoopPolicy` on Windows so psycopg async tests can run.

## Product Direction and Scope

Use mature biomedical CMMS products such as Neovero as inspiration for workflows and usability, not as a feature checklist. This is an independently funded and developed project with one primary developer; keep the scope achievable, maintainable, and centered on the hospital's practical needs. Preserve the existing WhatsApp and QR reporting flow as an important entry point.

The intended product direction is to connect the following five capabilities over time:
1. A useful equipment record: QR/public identifier, location and responsible service, manufacturer/model/serial when available, criticality, and operating status.
2. A complete report-to-work workflow: triage and technical priority, assignment, status, timestamps, work performed, evidence, and closure.
3. A per-equipment history that brings together reports, service work, attachments, and relevant documents.
4. Simple preventive maintenance: recurring intervals, due dates, basic checklists, and reminders or scheduled work generation.
5. A small set of actionable indicators, such as open reports by priority, overdue work, response/resolution time, and preventive-maintenance completion.

Prefer delivering this as a coherent vertical workflow—report an issue, relate it to an asset, manage the work, close it with evidence, and retain its history—before adding breadth. Treat advanced metrology/calibration calculations, full inventory and procurement, contracts, IoT/sensors, technovigilance, SSO, and predictive BI as out of scope unless the user explicitly reprioritizes them. These are future possibilities, not commitments for the current project.

## Gotchas

- `report_sessions.temporary_data` is JSONB.
- On ticket cancellation, `temporary_data` is cleared and the session is marked `cancelled`.
- `user_service.py` is now used by `conversation_engine.py` for `AppUser` lookups.
- WhatsApp list option titles MUST be <= 24 chars or Meta API returns error 131009.
- `cleanup_old_processes()` runs on import — even during tests. Importing `app.main` triggers port scanning.
- `schema_fase1.sql` uses `TEXT` PKs because Python generates UUID strings; do not use `UUID` columns or inserts will fail.
