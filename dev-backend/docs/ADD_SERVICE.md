# Adding a New Service to the GreenRich Platform API

The GreenRich Platform API (`dev-backend`) is designed to integrate new domain services without breaking existing `/api/v1` clients.

## Checklist

1. **Register the service in `app.services`**
   - Create an entry via `POST /api/v1/services` (requires `platform:service:write`), or add it to an Alembic seed migration:
     - `name`: lowercase slug (e.g. `weather`)
     - `display_name`: human-readable name
     - `base_url`: internal Docker DNS URL on `iiot-net` (e.g. `http://dev-weather:8000`)
     - `health_path`: upstream health endpoint (e.g. `/health`)
     - `adapter`: Python module path (e.g. `app.integrations.weather`)
     - `permissions`: list of `<service>:<resource>:<action>` codes

2. **Define permissions in `auth.permissions`**
   - Name permissions as `<service>:<resource>:<action>` (e.g. `weather:forecast:read`).
   - Assign them to the appropriate roles (`viewer`, `operator`, `engineer`, `admin`).

3. **Provision a service account in `auth.service_accounts`**
   - Create a dedicated service account for machine-to-machine calls or incoming event ingestion (`POST /api/v1/events`) with least-privilege scopes.

4. **Create an adapter package under `app/integrations/<service>/`**
   - Add `app/integrations/<service>/__init__.py` and `client.py`.
   - Use `request_with_retry()` from `app/integrations/http.py` so every upstream call has bounded timeouts, safe retries on transient errors, and raises `IntegrationError` on failure.
   - A failed service must degrade only its own endpoints and never affect core telemetry, control, or auth.

5. **Expose routes under `/api/v1` (backward compatible)**
   - Add a domain module under `app/modules/<service>/` if needed, include its router in `app/main.py` under `api_v1`, and add integration tests using `httpx.MockTransport` or disposable containers.
