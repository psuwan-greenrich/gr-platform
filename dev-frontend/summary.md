# GreenRich IIoT Platform — Frontend Summary

## 1. Overview & Tech Stack
- **Framework**: React 19 + Vite 8 + TypeScript
- **Styling**: Tailwind CSS v4 (`@tailwindcss/vite`) with Dark/Light theme toggle (`localStorage` persisted)
- **Icons & Visualization**: `lucide-react`, `recharts`, `react-zoom-pan-pinch`
- **Maps**: `@vis.gl/react-google-maps` with an interactive Thailand SVG fallback when `VITE_GOOGLE_MAPS_API_KEY` is not set
- **Routing**: `react-router-dom`
- **Localization**: English (`en`) and Thai (`th`) switcher (`EN | ไทย`)
- **Database API Middleware**: `pg` inside Vite server middleware (`server/pgApiPlugin.ts`)
- **Containerization**: Docker + Docker Compose on external network `iiot-net`

## 2. Project Structure
```text
dev-frontend/
├── Dockerfile                              # Node 22 Alpine container running vite preview on :5173
├── docker-compose.yml                      # greenrich-frontend service on external network iiot-net
├── .dockerignore                           # Excludes node_modules, dist, logs from Docker context
├── vite.config.ts                          # Vite config with pgApiPlugin & allowedHosts: true
├── server/
│   └── pgApiPlugin.ts                      # /api/pg/health & /api/pg/telemetry middleware (pg Pool)
└── src/
    ├── App.tsx                             # Router & PlatformProvider entry
    ├── index.css                           # Tailwind v4 theme & animations
    ├── types/iiot.ts                       # TypeScript interfaces (ProjectSite, IIoTDevice, AlertLog, etc.)
    ├── i18n/translations.ts                # English & Thai UI dictionary
    ├── context/PlatformContext.tsx         # Global state (theme, language, dataSource, drill-down, alerts)
    ├── hooks/useRealtimeTelemetry.ts       # Dual-mode hook: PostgreSQL polling (/api/pg/telemetry) & Demo sim
    ├── data/mockIIoTData.ts                # Demo Thailand projects, cameras, alerts, threshold rules & helpers
    ├── components/
    │   ├── layout/
    │   │   ├── AppLayout.tsx               # Persistent 3-section shell (Sidebar + Main + Footer)
    │   │   ├── Sidebar.tsx                 # Collapsible 260px/72px sidebar, view modes & site hierarchy tree
    │   │   ├── TopHeader.tsx               # Breadcrumbs, PG Live|Demo toggle, EN/ไทย toggle, Theme toggle
    │   │   ├── FloatingKpiBar.tsx          # Scope-filtered KPI cards (Projects, Online Devices, Alerts, Power)
    │   │   └── Footer.tsx                  # 36px status bar (v2.4.0, connection status, UTC+7 clock, modals)
    │   ├── map/
    │   │   ├── GoogleGeoMap.tsx            # Google Maps JS API view (Levels 1–5)
    │   │   ├── ThailandFallbackMap.tsx     # Interactive Thailand SVG map fallback (Levels 1–5)
    │   │   ├── ProjectSiteCanvas.tsx       # Level 6 pan/zoom SVG plant floorplan & device pins
    │   │   └── DeviceHoverPopup.tsx        # Glassmorphism hover card with sparklines & RTSP status
    │   └── devices/
    │       └── RtspWebPlayer.tsx           # HTML5 <video> player (Live Web Player + HLS/HTTP Gateway mode)
    └── pages/
        ├── MapExplorerPage.tsx             # Primary 6-level map & site canvas route (/)
        ├── DeviceManagementPage.tsx        # Searchable & filterable IIoT device inventory (/devices)
        ├── DeviceDetailPage.tsx            # Device specs, Recharts time-series, CCTV player & diagnostics
        ├── ReportsPage.tsx                 # Fleet capacity vs. output charts & CSV/PDF export (/reports)
        ├── AlertsLogsPage.tsx              # Threshold & offline alerts with acknowledge actions (/alerts)
        └── SettingsPage.tsx                # Data source & PG health test, language, Maps API key & thresholds
```

## 3. Core Features
1. **Dual Telemetry Data Source (`PG Live` | `Demo`)**:
   - **PostgreSQL Live (Default)**: `useRealtimeTelemetry` polls `GET /api/pg/telemetry?limit=24` every 3 seconds. `server/pgApiPlugin.ts` queries `mqtt_consumer`, groups rows by `topic` (e.g. `solartech/INV-001/telemetry`), maps inverter/pump/solar metrics (PV power, motor power, voltages, currents, frequency, water flow, rotor speed, inverter temperature, operating hours), and flags `OFFLINE` / `WARNING` / `CRITICAL` alerts.
   - **Demo Mode**: Preserves `INITIAL_PROJECTS` from `mockIIoTData.ts` with 2-second simulated metric updates for testing.
   - Switchable anytime from `TopHeader` or `SettingsPage` (persisted in `localStorage` as `greenrich_data_source`).
2. **6-Level Geographical Drill-Down (`COUNTRY → REGION → PROVINCE → DISTRICT → SUBDISTRICT → PROJECT_SITE`)**:
   - **Levels 1–5**: Aggregated project clusters across Thailand sites.
   - **Level 6**: Pan/zoom architectural SVG plant diagram with status-pulsing IIoT pins (`ONLINE`, `WARNING`, `CRITICAL`, `OFFLINE`) and a toggle back to Satellite Map.
3. **CCTV Cameras & Web Player**:
   - `RtspWebPlayer` provides an HTML5 `<video>` Live Web Player (`MediaStream`) plus an editable HLS/HTTP Gateway URL mode (`http://157.85.102.185:8888/<cam>/index.m3u8`) and an offline `NO SIGNAL` diagnostic view.
4. **Bilingual Interface (`EN / ไทย`)**:
   - Instant switching from `TopHeader` or `SettingsPage`, persisted in `localStorage` (`greenrich_lang`).

## 4. Development, Build & Docker Commands
- **Install dependencies**: `npm install`
- **Run dev server** (with `/api/pg/*` middleware on `:5173`): `npm run dev`
- **Typecheck & production build**: `npm run build`
- **Run production preview** (with `/api/pg/*` middleware on `:5173`): `npm run preview`
- **Run in Docker** (attached to `iiot-net`, connecting to `iiot-postgres`): `docker compose up -d --build`
