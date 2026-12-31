# GreenRich Platform API (`dev-backend/`)

Implemented the unified **GreenRich Platform API** and background worker in `dev-backend/` on branch **`chore/greenrich-docker-standardization`** (no existing services, frontend, or infrastructure stacks modified).

---

## 1. Runtime & Container Summary

| Service | Container Name | Aliases (`iiot-net`) | Tech Stack | Host Port | Container Port | `TZ` |
|---|---|---|---|---|---|---|
| `api` | `gr-dev-backend-app` | `dev-backend`, `dev-api` | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 async, Alembic | `40113` | `8000/tcp` | `Asia/Bangkok` |
| `worker` | `gr-dev-backend-worker` | `dev-backend-worker` | `aiomqtt`, `httpx`, SQLAlchemy 2.0 async | — | — | `Asia/Bangkok` |

- **Files:** [dev-backend/Dockerfile](dev-backend/Dockerfile), [dev-backend/docker-compose.yml](dev-backend/docker-compose.yml), [dev-backend/pyproject.toml](dev-backend/pyproject.toml), [dev-backend/.env.example](dev-backend/.env.example), [dev-backend/.gitignore](dev-backend/.gitignore).
- **Operational Endpoints (no prefix):** `GET /health/live`, `GET /health/ready`, `GET /metrics` (Prometheus), `GET /.well-known/jwks.json`.
- **Error Format:** RFC 9457 Problem Details (`application/problem+json`).

---

## 2. Database Schemas & Alembic Migrations

Managed in `auth` and `app` schemas with a dedicated version table `app.alembic_version` (existing `public.mqtt_consumer` telemetry is read-only):

- `0001_init_schemas`: creates `auth` and `app` schemas.
- `0002_auth_rbac_audit`: creates `auth.users`, `roles`, `permissions`, `role_permissions`, `user_roles`, `user_sites`, `refresh_tokens`, `api_keys`, `service_accounts`, and append-only `audit_logs` (`UPDATE`/`DELETE` rules), seeding `viewer`, `operator`, `engineer`, `admin` roles and `<service>:<resource>:<action>` permissions.
- `0003_assets_telemetry`: creates `app.sites`, `device_types`, `devices`, `metric_definitions`, and `device_status`, seeding `solar_pump_inverter` and 12 `mqtt_consumer` metric definitions.
- `0004_commands_alarms_events`: creates `app.commands`, `alarm_rules`, `alarms`, `events`, `webhooks`, and `event_outbox`.
- `0005_services_registry`: creates `app.services` and seeds `netcam`, `notify`, and `upimage`.

---

## 3. Security & API Surface (`/api/v1`)

- **Authentication & RBAC:** Argon2id password hashing, 15-minute EdDSA (Ed25519) access JWTs, 30-day rotated/hashed refresh tokens with family revocation on reuse, optional `httponly` cookies with CSRF double-submit protection, scoped/expiring `X-API-Key` support, site scoping (`404` outside scope, `403` missing permission), rate limiting, and audit logging.
- **Endpoints:**
  - **Auth:** `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`
  - **Admin & Services:** CRUD `/users`, `/roles`, `/api-keys`, `/services`; `GET /audit-logs`
  - **Assets:** CRUD `/sites`, `/devices`, `/device-types`, `/metrics`
  - **Telemetry & Solar:** `GET /telemetry/latest`, `GET /telemetry/history` (max 8 metrics, 2,000 points, `1m`/`5m`/`1h`/`1d`), `GET /solar/sites/{id}/summary`, `GET /solar/sites/{id}/energy`, `GET /solar/energy`
  - **Control & Worker:** `POST /control/devices/{id}/command` (allow-listed, JSON Schema validated, `Idempotency-Key`, MQTT QoS 1 non-retained on `iiot/{site_id}/{device_id}/cmd`, rejects offline devices, critical commands require `platform:control:critical` + `confirm: true`), `GET /control/commands/{id}`
  - **Alarms, Events & Live:** CRUD `/alarm-rules`, `GET /alarms`, `POST /alarms/{id}/ack`, `GET /events`, `POST /events` (idempotent by `id`), CRUD `/webhooks` (HMAC-SHA256 signed delivery via `event_outbox`), WebSocket `/ws` (PostgreSQL `LISTEN/NOTIFY`)
  - **Cameras & Integrations:** `GET /cameras`, `GET /recordings`, `GET /snapshots`, `POST /cameras/{id}/playback-token` via adapters in `app/integrations/{netcam,notify,upimage,mediamtx}`
- **Onboarding Guide:** [dev-backend/docs/ADD_SERVICE.md](dev-backend/docs/ADD_SERVICE.md).

---

## 4. Verification Results

Validated against a disposable `timescale/timescaledb:latest-pg17` container:

- `ruff check .` — **All checks passed**
- `mypy app tests` — **Success: no issues found in 68 source files**
- `alembic upgrade head` — **Applied `0001` through `0005` cleanly**
- `pytest -v` — **15 passed in 5.32s** (`test_health.py`, `test_auth_rbac.py`, `test_assets_telemetry_solar.py`, `test_commands_alarms_events.py`, `test_services_and_integrations.py`)

---

## 5. GreenRich User & RBAC Management (`dev-users/`)

Added `dev-users/` (`gr-dev-users-backend` + `gr-dev-users-web` on host port **`40114`**, `iiot-net`, `TZ=Asia/Bangkok`) with two-part RBAC in the `rbac` PostgreSQL schema:

- **Highest-Level User (`thanos`):** Sole superuser `psuwan` with full unrestricted access to view and manage everything (protected against deletion, deactivation, or duplicate superuser creation).
- **Part 1 — The GreenRich (Owner):** Manages GreenRich staff (`rbac.users`), products/systems (`rbac.systems`: `platform`, `solar_pump`, `netcam`, `notify`, `upimage`), **Owner System RBAC** (`rbac.owner_system_assignments`), and **Owner Customer RBAC** (`rbac.owner_customer_assignments`) so owner staff can take care of assigned systems and assigned customers.
- **Part 2 — The Customers (Per-Project RBAC):** Manages customer organizations (`rbac.customers`), customer users, and customer projects (`rbac.projects`), where each project has its own independent RBAC memberships (`rbac.project_memberships`).
- **Verification:** `ruff check .` passed, `mypy app tests` passed (9 source files), `alembic upgrade head` (`0001_rbac_init`) + `pytest -v` passed (1 passed in 0.81s against disposable `timescale/timescaledb:latest-pg17`), and `dev-users/frontend` `npm run build` (`tsc --noEmit && vite build`) passed.

