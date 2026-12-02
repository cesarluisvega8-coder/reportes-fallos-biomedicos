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
- `routes/webhook.py` — Handles text (including the QR message `Quiero reportar el equipo "MSV-001"`), interactive (button_reply, list_reply), and image messages.
- `services/session_service.py` — Manages `ReportSession` (active/cancelled/completed).
- `services/whatsapp_inbound_service.py` — Idempotency by `whatsapp_message_id`.
- `services/equipment_service.py` — Lookups equipment by public QR identifier.
- `services/equipment_crud_service.py` — Equipment creation/update and inventory grouping (by service, by type).
- `services/equipment_type_service.py` — Configurable equipment types with sequential internal-code prefixes.
- `services/headquarter_service.py`, `services/service_service.py` — Catalogs for sedes and services. Equipment location is a free-text field; legacy `locations` remain for old tickets/assignments.
- `services/equipment_status_history_service.py` — Records and queries equipment operational-status changes and downtime history.
- `services/equipment_file_service.py` — Service-order lifecycle: create (optionally mark equipment out of service), start (`started_at`), close (`completed_at`, optionally return equipment to operational), plus documents, maintenance plans, and calibrations.
- `routes/equipment_file.py` — Equipment-file endpoints including service orders (`/service-orders`, `/{id}/start`, `/{id}/close`) and status-history endpoints (`/equipment/{id}/status-history`, `/equipment/{id}/downtime-history`, `/equipment/{id}/current-downtime`).
- `routes/tickets.py` — Ticket endpoints: list, detail, create (`POST /`), accept (`POST /{id}/accept`), reject (`POST /{id}/reject`), and service orders by ticket. Aceptar genera automáticamente la orden de servicio vinculada.
- `core/auth.py` — JWT validation against Supabase Auth (RS256 and ES256), `CurrentUser`, and role guards (`require_roles`, `require_admin`, `require_biomedical`, `require_technician_or_higher`).
- `routes/staff_profiles.py` — Portal user profile management (admin creates profiles; users read their own).
- `routes/config.py` — Public config endpoint exposing `supabase_url` and `supabase_anon_key` to the frontend.
- `static/` — Minimal vanilla JS SPA portal: login (Supabase Auth), dashboard, **Monitor de atención** (pending tickets + active service orders showing service, equipment, requester, type, priority, status, and start time), pending/in-progress service-order detail (linked ticket, reported failure, ticket age, and elapsed service time) and actions, equipment inventory (category cards by service / equipment family, dense equipment rows), equipment detail (header, availability, open orders, downtime history, documents, and **basic editing** for technician+ roles), and configuration of sedes, services, and equipment types.
- `states/` — FSM state handlers. Each defines `validate_response`, `process_response`, `get_next_state`, optionally `get_buttons`/`get_list_options`.

- **Rediseño visual en curso:** Tailwind CSS 4 + DaisyUI 5, temas claro/oscuro, estilo clínico y sobrio. Antes de tocar `static/` para estilos, leer `docs/rediseno-frontend.md`. Maqueta de referencia: `mockups/monitor/index.html`. Mantener IDs, atributos `data-*` y comportamiento que usa `app.js`. La funcionalidad actual manda sobre la maqueta. Tras editar `styles/input.css` o las clases del HTML, ejecutar `scripts\compilar_css.ps1` y commitear `static/tailwind.css`. El CLI va en `tools\bin\` (no versionado).

## Database

- **Supabase PostgreSQL** via `psycopg[binary]` (NOT asyncpg — incompatible with Python 3.14).
- Connection pooler on port 6543 (PgBouncer transaction mode). Engine uses `connect_args={"prepare_threshold": None}`, `pool_pre_ping=True`, and `pool_recycle=600` to avoid stale connections and duplicate prepared-statement errors.
- **No migrations, no `create_all()`.** Tables must be created manually by running `schema_fase1.sql` and then `schema_fase2.sql` in Supabase before first run. For existing deployments, apply `schema_fase3.sql` for sedes/equipment types, `schema_fase4.sql` to make equipment location free text without deleting legacy location records, and `schema_fase5.sql` to add the equipment status-history table.
- All schema scripts enable RLS on public tables and define no direct-client policies yet. App access is through the trusted FastAPI backend; do not expose the service-role key or enable broad Data API policies.
- Phase 1 tables: `app_users`, `headquarters`, `equipment_types`, `services`, `locations`, `equipment`, `equipment_assignments`, `report_sessions`, `whatsapp_inbound_messages`, `tickets`, `ticket_attachments`. All PKs are Python-generated UUID strings.
- Phase 2 tables: `staff_profiles`, `equipment_document_types`, `equipment_document_requirements`, `equipment_documents`, `maintenance_plan_templates`, `maintenance_plan_template_tasks`, `equipment_maintenance_plans`, `service_orders`, `service_order_tasks`, `calibrations`.
- Phase 3 (inventory migration): adds `headquarters` and `equipment_types`, links `services`/`locations`/`equipment` to a sede, and adds institutional inventory fields to `equipment` (criticality, operational status, ownership, INVIMA data, calibration flag, preventive performer, maintenance frequency).
- Phase 4 makes `equipment.location_name` the current free-text location. The old `equipment.location_id` stays nullable for compatibility, and legacy `locations` records remain available to tickets and historical assignments.
- Phase 5 adds `equipment_status_history`. Tracks every operational-status change (e.g., `operativo` ↔ `fuera_de_servicio`), links it to the user who made the change and to the originating service order, and powers the "Fuera de servicio desde …" availability indicator.
- Phase 6 adds ticket acceptance/rejection fields (`accepted_at`, `rejected_at`, `rejection_reason`, `rejection_notes`, `response_time_hours`) and enriches `service_orders` with `assigned_to`, `priority`, and a mandatory `ticket_id`. `POST /api/tickets/{id}/accept` creates the service order automatically; `POST /api/tickets/{id}/reject` closes the request with a reason.
- Phase 7 adds `tickets.created_by_staff_profile_id` to trace requests created from the portal (e.g., from the equipment file) back to the staff member.
- Phase 8 (`schema_fase8.sql`) adds `service_order_phases` with time intervals and a unique index for one active phase per order. Phase 9 (`schema_fase9.sql`) adds `service_orders.service_report` (JSONB) for the editable institutional service record. Apply both manually to existing databases before running the updated backend; there is no `create_all()`.
- `equipment.internal_code` is generated server-side from the selected `equipment_type.prefix` plus a sequential number (e.g., `MSV-001`). Codes are unique globally and are not reused when equipment is retired.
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
1. **QR scan**: the equipment file generates a printable label that opens WhatsApp with `Quiero reportar el equipo "MSV-001"`, using the equipment's internal inventory code. Set `WHATSAPP_REPORT_NUMBER` to the international WhatsApp report number (country code and digits), separate from the Meta `WHATSAPP_PHONE_NUMBER_ID`. When sent, the message identifies an active equipment record and preloads its current service and location. The reporter sees the equipment context before the next prompt, even when registration is needed. A QR equipment with no assignment still skips the equipment-name question. An unknown code continues like a direct report, without linking an equipment record.
2. **Direct report**: user sends any message; collect service/area, location, and equipment name as free text.

Both paths then collect: failure description → mandatory photo → clinical impact 1-5 → operational status → confirmation. Do not add questions about patients or staff involved in the incident.

One active report session per phone number. To interrupt an active session, the user can send *cancelar* or *continuar*.

## Cloudflare Tunnel

- Uses `cloudflared tunnel --url http://localhost:8000` (quick tunnel).
- **URL changes every restart.** Must reconfigure webhook URL in Meta Developer Console each time.
- Use `WHATSAPP_VERIFY_TOKEN` as the webhook verification token in Meta. Set `WHATSAPP_APP_SECRET` to the App Secret from Meta's app settings; delivery POSTs are accepted only when their `X-Hub-Signature-256` is valid.
- Subscribe to `messages` field in Meta console.

## Secrets

Keep deployment secrets in `.env` (gitignored) or a managed secret store. Never commit real values. Use a system-user access token for WhatsApp.

## Testing

```powershell
venv\Scripts\python.exe -m pytest tests/ -v
```

- Unit tests in `tests/test_conversation.py` cover state validation and QR prefilled-field transitions.
- Async integration tests in `tests/test_integration.py` cover direct and QR reports (assigned, unassigned, partial assignment) and idempotency. `tests/conftest.py` loads `.env`, requires `TEST_DATABASE_URL`, and verifies its Supabase project ref differs from `DATABASE_URL`; it never falls back to the application database.
- `tests/test_auth.py` covers JWT/role guards: anonymous requests are rejected, viewers can read but not write, technicians can write, and admins manage document types.
- `tests/test_equipment_api.py`, `tests/test_equipment_file_api.py`, `tests/test_dashboard_api.py`, `tests/test_tickets_api.py`, and `tests/test_inventory_config_api.py` cover equipment CRUD, inventory grouping by service/type, equipment file/work orders, dashboard aggregates, and catalog configuration (sedes, services, locations, equipment types).
- Integration test client fixtures override `get_current_user` with mock `CurrentUser` objects to avoid real JWT validation against Supabase.
- `tests/conftest.py` forces `WindowsSelectorEventLoopPolicy` on Windows so psycopg async tests can run.

## Product Direction and Scope

Use mature biomedical CMMS products such as Neovero as inspiration for workflows and usability, not as a feature checklist. This is an independently funded and developed project with one primary developer; keep the scope achievable, maintainable, and centered on the hospital's practical needs. Preserve the existing WhatsApp and QR reporting flow as an important entry point.

The intended product direction is to connect the following five capabilities over time:
1. A useful equipment record: QR/public identifier, internal code by equipment type, sede/service/location, manufacturer/model/serial when available, criticality, operating status, INVIMA data, calibration flag, and preventive-maintenance frequency/performer.
2. A complete report-to-work workflow: triage and technical priority, assignment, status, timestamps, work performed, evidence, and closure.
3. A per-equipment history that brings together reports, service work, attachments, and relevant documents.
4. Simple preventive maintenance: recurring intervals, due dates, basic checklists, and reminders or scheduled work generation.
5. A small set of actionable indicators, such as open reports by priority, overdue work, response/resolution time, and preventive-maintenance completion.

The current vertical slice covers (1), (2), and the beginning of (3): the portal receives WhatsApp/QR reports or allows biomedical staff to create a request directly from an equipment file; pending requests are triaged in the **Monitor de atención** with **Aceptar** (which opens the ticket/equipment/location triage modal) or **Rechazar** (with a reason). Both **Guardar** and **Empezar atención** create and link a service order: **Guardar** creates it as pending so its priority/assignee/type can still be adjusted, while **Empezar atención** also starts it immediately. Pending orders remain in active orders and can be edited or started there; once in progress, only closing is offered. The service-order timer begins at `started_at`, not when the pending order is saved. Closing can optionally return the equipment to operational. The equipment file shows availability, open orders, and downtime history with duration, and technician+ users can edit basic equipment data (name, manufacturer, model, serial, inventory, location, service, criticality, operational status, etc.). Accepted tickets disappear from the main monitor view and remain accessible through their service order.

Prefer delivering this as a coherent vertical workflow—report an issue, relate it to an asset, manage the work, close it with evidence, and retain its history—before adding breadth. Treat advanced metrology/calibration calculations, full inventory and procurement, contracts, IoT/sensors, technovigilance, SSO, and predictive BI as out of scope unless the user explicitly reprioritizes them. These are future possibilities, not commitments for the current project.

## Gotchas

- `report_sessions.temporary_data` is JSONB.
- On ticket cancellation, `temporary_data` is cleared and the session is marked `cancelled`.
- `user_service.py` is now used by `conversation_engine.py` for `AppUser` lookups.
- WhatsApp list option titles MUST be <= 24 chars or Meta API returns error 131009.
- `cleanup_old_processes()` runs on import — even during tests. Importing `app.main` triggers port scanning.
- `schema_fase1.sql` uses `TEXT` PKs because Python generates UUID strings; do not use `UUID` columns or inserts will fail.
- `equipment.internal_code` is generated automatically from `equipment_types.prefix` and `next_sequence` (locked per type). Do not pass `internal_code` or `public_identifier` when creating equipment through the API.
- Existing databases must run `schema_fase3.sql` to add `headquarters`, `equipment_types`, and the new required equipment fields; the script assigns default values to existing rows.
- `schema_fase5.sql` adds `equipment_status_history`. Apply it manually to existing databases; there is no `create_all()`.
- Closing a service order (`POST /api/equipment-file/service-orders/{id}/close`) with `set_equipment_operational=true` records an `operativo` event in `equipment_status_history` and updates `equipment.operational_status`. Creating an order from a ticket with `set_equipment_out_of_service=true` records a `fuera_de_servicio` event.
- Manual equipment-status updates through `PATCH /api/equipment/{id}` are also recorded in `equipment_status_history` when `operational_status` changes.
- `GET /api/equipment-file/equipment/{id}/downtime-history` returns each downtime event with `resolved_at` and `downtime_duration_hours` calculated as the time until the next `operativo` event.
- Tickets created from the equipment file (`POST /api/tickets/`) are tagged with `created_by_staff_profile_id` and `report_type`, and auto-populate service/location/equipment from the selected asset. The endpoint returns the ticket with its relations loaded to avoid async lazy-load errors.
- The **Monitor de atención** lists only `ABIERTO` tickets; accepted tickets move to the active service-orders table and can still be opened from their order.
- The portal uses modal forms for creating orders and closing orders; native `prompt()`/`confirm()` dialogs are avoided because they block browser automation.
