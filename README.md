# GreenRich IIoT & Surveillance Platform (`gr-platform`)

Monorepo for the **GreenRich IIoT & Surveillance Platform**, containing application services and Docker infrastructure configurations connected over a shared external Docker network (`iiot-net`).

---

## Architecture Overview

```mermaid
flowchart LR
    Sensors["IIoT Gateways / Sensors"] -->|"MQTT :1883 / :9001"| Mosquitto["docker-mosquitto"]
    Mosquitto --> Telegraf["docker-telegraf"]
    Telegraf --> Postgres["docker-postgresql<br/>(TimescaleDB :5432)"]

    Cameras["4G H.265 Cameras"] -->|"RTSP/RTMP/SRT"| MediaMTX["docker-mediamtx<br/>(:8554 / :8888 / :8889)"]
    MediaMTX --> Netcam["dev-netcam<br/>(FastAPI + React)"]
    Netcam --> Postgres

    FTP["Camera FTP Snapshots"] --> Upimage["dev-upimage<br/>(cam-ftp-viewer :8084)"]
    Upimage -->|"POST /api/v1/alerts"| Notify["dev-notify<br/>(:4200)"]
    Notify --> Postgres

    Postgres --> Frontend["dev-frontend<br/>(React 19 + Vite :5173)"]
    MediaMTX -->|"HLS / WebRTC"| Frontend
```

---

## Repository Structure

### Application Services

| Directory | Description | Tech Stack | Default Port | Docs |
|---|---|---|---|---|
| `dev-frontend/` | IIoT dashboard with 6-level geographical drill-down, live PostgreSQL telemetry (`mqtt_consumer`), Demo mode, Recharts, and RTSP/HLS player | React 19, Vite 8, TypeScript, Tailwind CSS | `5173` | [README](dev-frontend/README.md) |
| `dev-netcam/` | 4G H.265 surveillance & recording console for MediaMTX (camera management, HLS live grid, recording playback/download, RBAC) | FastAPI, Alembic, PostgreSQL, React, nginx | Configurable (`WEB_PORT`) | [README](dev-netcam/README.md) |
| `dev-notify/` | Centralized alert & notification hub with idempotency, cooldown/debounce, recovery correlation, YAML/JSON routing, and DLQ | Node.js, Fastify, TypeScript, SQLite/PostgreSQL | `4200` | [README](dev-notify/README.md) |
| `dev-upimage/` | FTP image watcher (`cam-ftp-viewer`) that serves intrusion snapshots and forwards alert events to `dev-notify` | Python, FastAPI, Watchdog | `8084` (`8000` internal) | — |

### Docker Infrastructure

| Directory | Service | Container Name | Ports |
|---|---|---|---|
| `docker-postgresql/` | TimescaleDB (PostgreSQL 17) + Adminer | `iiot-postgres`, `iiot-adminer` | `5432` (DB), `8081` (Adminer) |
| `docker-mosquitto/` | Eclipse Mosquitto MQTT Broker | `mosquitto` | `1883` (MQTT), `9001` (WebSockets) |
| `docker-telegraf/` | Telegraf MQTT-to-PostgreSQL consumer | `svr-telegraf` | — |
| `docker-mediamtx/` | MediaMTX RTSP/RTMP/SRT/HLS/WebRTC media server | `mediamtx` | `8554`, `1935`, `8888`, `8889`, `8890/udp`, `8189/udp` |

---

## Getting Started

### 1. Create the Shared Docker Network

All services communicate over the external `iiot-net` Docker network:

```bash
docker network create iiot-net
```

### 2. Start Core Infrastructure

Start the infrastructure stacks as needed:

```bash
docker compose -f docker-postgresql/docker-compose.yaml up -d
docker compose -f docker-mosquitto/docker-compose.yaml up -d
docker compose -f docker-telegraf/docker-compose.yml up -d
docker compose -f docker-mediamtx/docker-compose.yaml up -d
```

### 3. Configure & Start Application Services

Each service includes an `.env.example` file (where applicable). Copy it to `.env`, update secrets/endpoints, and start with Docker Compose:

```bash
# Example: dev-frontend
cp dev-frontend/.env.example dev-frontend/.env
docker compose -f dev-frontend/docker-compose.yml up -d --build
```

Refer to each service's `README.md` (`dev-frontend`, `dev-netcam`, `dev-notify`) for detailed environment variables, database setup, and local development commands.
