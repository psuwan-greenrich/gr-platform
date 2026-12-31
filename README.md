# GreenRich IIoT & Surveillance Platform (`gr-platform`)

Monorepo for the **GreenRich IIoT & Surveillance Platform**, containing application services and Docker infrastructure configurations connected over a shared external Docker network (`iiot-net`) with standardized `40100–40199` host ports (plus `554` RTSP / `1935` RTMP), `TZ=Asia/Bangkok`, `gr-<folder>-<service>` naming, and centralized volume storage under `${GR_VOLUMES_ROOT:-/srv/greenrich/volumes}`.

---

## Architecture Overview

```mermaid
flowchart LR
    Sensors["IIoT Gateways / Sensors"] -->|"MQTT :40109 / :40110"| Mosquitto["docker-mosquitto<br/>(gr-docker-mosquitto-broker)"]
    Mosquitto --> Telegraf["docker-telegraf<br/>(gr-docker-telegraf-agent)"]
    Telegraf --> Postgres["docker-postgresql<br/>(gr-docker-postgresql-db :40111)"]

    Cameras["4G H.265 Cameras"] -->|"RTSP :554 / RTMP :1935 / SRT :40108"| MediaMTX["docker-mediamtx<br/>(gr-docker-mediamtx-server)"]
    MediaMTX --> Netcam["dev-netcam<br/>(gr-dev-netcam-web :40101)"]
    Netcam --> Postgres

    FTP["Camera FTP Snapshots"] --> Upimage["dev-upimage<br/>(gr-dev-upimage-cam-viewer :40104)"]
    Upimage -->|"POST /api/v1/alerts"| Notify["dev-notify<br/>(gr-dev-notify-app :40102)"]
    Notify --> Postgres

    Postgres --> Backend["dev-backend<br/>(gr-dev-backend-app :40113)"]
    Mosquitto <-->|"Commands / Acks / Status"| Backend
    Netcam <-->|"Cameras / Recordings"| Backend
    Upimage <-->|"Snapshots"| Backend
    Notify <-->|"Alerts"| Backend
    MediaMTX -->|"HLS :40105 / WebRTC :40106"| Backend
    Backend --> Frontend["dev-frontend<br/>(gr-dev-frontend-app :40100)"]
    Postgres --> Users["dev-users<br/>(gr-dev-users-web :40114)"]
    Postgres --> MgrDevices["dev-mgrdevices<br/>(gr-dev-mgrdevices-web :40115)"]
    Postgres --> Frontend
    MediaMTX -->|"HLS :40105 / WebRTC :40106"| Frontend
```

---

## Port & Resource Allocation

### Application Services

| Directory | Service | Container Name | Tech Stack | Host Port | Container Port | Docs |
|---|---|---|---|---|---|---|
| `dev-backend/` | `api`, `worker` | `gr-dev-backend-app`, `gr-dev-backend-worker` | Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, aiomqtt | `40113` (api) | `8000/tcp` | [ADD_SERVICE](dev-backend/docs/ADD_SERVICE.md) |
| `dev-users/` | `backend`, `web` | `gr-dev-users-backend`, `gr-dev-users-web` | FastAPI, Alembic, PostgreSQL, React, Tailwind CSS | `40114` (web) | `80/tcp` (web), `8000/tcp` (backend) | [MODIFY-02](MODIFY-02.md) |
| `dev-mgrdevices/` | `backend`, `web` | `gr-dev-mgrdevices-backend`, `gr-dev-mgrdevices-web` | FastAPI, Alembic, PostgreSQL, React, Tailwind CSS | `40115` (web) | `80/tcp` (web), `8000/tcp` (backend) | — |
| `dev-frontend/` | `greenrich-frontend` | `gr-dev-frontend-app` | React 19, Vite 8, TypeScript, Tailwind CSS | `40100` | `5173/tcp` | [README](dev-frontend/README.md) |
| `dev-netcam/` | `backend`, `web` | `gr-dev-netcam-backend`, `gr-dev-netcam-web` | FastAPI, Alembic, PostgreSQL, React, nginx | `40101` (web) | `80/tcp` (web), `8000/tcp` (backend) | [README](dev-netcam/README.md) |
| `dev-notify/` | `dev-notify`, `redis` | `gr-dev-notify-app`, `gr-dev-notify-redis` | Node.js, Fastify, TypeScript, SQLite/PostgreSQL, Redis | `40102` (app), `40103` (redis) | `4200/tcp`, `6379/tcp` | [README](dev-notify/README.md) |
| `dev-upimage/` | `cam-viewer` | `gr-dev-upimage-cam-viewer` | Python, FastAPI, Watchdog | `40104` | `8000/tcp` | — |

### Docker Infrastructure

| Directory | Service | Container Name | Host Ports | Container Ports |
|---|---|---|---|---|
| `docker-mediamtx/` | `mediamtx` | `gr-docker-mediamtx-server` | `554` (RTSP), `1935` (RTMP), `40105` (HLS), `40106` (WebRTC), `40107/udp` (WebRTC ICE), `40108/udp` (SRT) | `8554`, `1935`, `8888`, `8889`, `8189/udp`, `8890/udp` |
| `docker-mosquitto/` | `mosquitto` | `gr-docker-mosquitto-broker` | `40109` (MQTT), `40110` (WS) | `1883`, `9001` |
| `docker-postgresql/` | `db`, `adminer` | `gr-docker-postgresql-db`, `gr-docker-postgresql-adminer` | `40111` (PostgreSQL), `40112` (Adminer) | `5432`, `8080` |
| `docker-telegraf/` | `svr-telegraf` | `gr-docker-telegraf-agent` | — | — |

---

## Centralized Volume Storage

All persistent bind mounts default to `${GR_VOLUMES_ROOT:-/srv/greenrich/volumes}`:

- `/srv/greenrich/volumes/shared/mediamtx-recordings` (shared between `docker-mediamtx` and `dev-netcam`)
- `/srv/greenrich/volumes/docker-mediamtx/mediamtx.yml`
- `/srv/greenrich/volumes/docker-mosquitto/{config,data,log}`
- `/srv/greenrich/volumes/docker-postgresql/pgdata`
- `/srv/greenrich/volumes/docker-telegraf/telegraf.conf`
- `/srv/greenrich/volumes/dev-notify/data`
- `/srv/greenrich/volumes/dev-upimage/images`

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

Each folder includes an `.env.example` file. Copy it to `.env`, update secrets/endpoints, and start with Docker Compose:

```bash
# Example: dev-backend
cp dev-backend/.env.example dev-backend/.env
docker compose -f dev-backend/docker-compose.yml up -d --build

# Example: dev-users
cp dev-users/.env.example dev-users/.env
docker compose -f dev-users/docker-compose.yml up -d --build

# Example: dev-mgrdevices
cp dev-mgrdevices/.env.example dev-mgrdevices/.env
docker compose -f dev-mgrdevices/docker-compose.yml up -d --build

# Example: dev-frontend
cp dev-frontend/.env.example dev-frontend/.env
docker compose -f dev-frontend/docker-compose.yml up -d --build
```

Refer to each service's `README.md` (`dev-frontend`, `dev-netcam`, `dev-notify`) for detailed environment variables, database setup, and local development commands.
