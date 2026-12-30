# GreenRich IIoT Platform — Frontend (`dev-frontend`)

React 19 + Vite 8 + TypeScript frontend for the **GreenRich IIoT Platform**, supporting both **live PostgreSQL telemetry** (`mqtt_consumer`) and a **simulated Demo mode** for testing.

---

## Features

- **6-Level Geographical Drill-Down**: `Country → Region → Province → District → Sub-district → Project Site`, with Google Maps JS API (`@vis.gl/react-google-maps`) and an interactive Thailand SVG fallback.
- **PostgreSQL Live Telemetry + Demo Toggle**:
  - **PG Live**: Queries PostgreSQL (`mqtt_consumer`) via Vite's built-in `/api/pg/telemetry` and `/api/pg/health` middleware ([`server/pgApiPlugin.ts`](server/pgApiPlugin.ts)), grouping topics into sites/devices and generating threshold/offline alerts.
  - **Demo**: Runs local 2-second simulated telemetry from [`src/data/mockIIoTData.ts`](src/data/mockIIoTData.ts) for offline/UI testing.
  - Switch modes anytime from the **Top Header** (`PG Live | Demo`) or **System Settings** (`/settings`).
- **Device & Floorplan Monitoring**: Pan/zoom architectural SVG plant canvas, live hover sparklines, Recharts time-series charts, CSV export, and RTSP/HLS CCTV player.
- **Bilingual UI**: Instant English (`EN`) and Thai (`ไทย`) switching with Dark/Light theme persistence.

---

## Environment Configuration (`.env`)

Copy `.env.example` to `.env` and adjust as needed:

```env
VITE_GOOGLE_MAPS_API_KEY=

# PostgreSQL Telemetry Source (server-side Vite API middleware)
# Use PG_HOST=iiot-postgres (or db) when running inside the Docker network
PG_HOST=157.85.102.185
PG_PORT=5432
PG_USER=pgadmin
PG_PASSWORD=<your-password>
PG_DATABASE=pgdb_grprjiiot
PG_TABLE=mqtt_consumer
PG_OFFLINE_THRESHOLD_SEC=120
```

---

## Local Development

```bash
npm install
npm run dev        # Starts Vite dev server + /api/pg/* middleware on port 5173
```

Other scripts:
```bash
npm run build      # Typecheck (tsc -b) + production bundle (dist/)
npm run preview    # Serves dist/ + /api/pg/* middleware on port 5173
npm run lint       # Run oxlint
```

> **Note**: Because `/api/pg/health` and `/api/pg/telemetry` are served by [`server/pgApiPlugin.ts`](server/pgApiPlugin.ts), run `npm run dev` or `npm run preview` rather than serving `dist/` with a static-only file server.

---

## Docker Deployment (`iiot-net`)

[`Dockerfile`](Dockerfile) and [`docker-compose.yml`](docker-compose.yml) run `gr-dev-frontend-app` on host port `40100` (mapped to container port `5173`, configurable via `FRONTEND_PORT`) and attach it to the existing external Docker network `iiot-net` (defaulting `PG_HOST` to `iiot-postgres`, overridable via `DOCKER_PG_HOST`):

```bash
docker compose up -d --build
docker compose logs -f greenrich-frontend
```
