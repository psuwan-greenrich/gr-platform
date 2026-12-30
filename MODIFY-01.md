# GreenRich Docker Standardization (`chore/greenrich-docker-standardization`)

All Docker stacks across the repository have been standardized on branch **`chore/greenrich-docker-standardization`** (no application source code modified, no production containers restarted or volumes deleted).

---

## 1. Branch & Per-Folder Diff Summary

- **Branch:** `chore/greenrich-docker-standardization` (created from `main`)
- **Root:**
  - Updated [README.md](README.md) with the standardized `40100–40112` port table, `554`/`1935` streaming ports, `gr-*` container names, and `/srv/greenrich/volumes` layout.
- **`dev-frontend/`:**
  - [dev-frontend/docker-compose.yml](dev-frontend/docker-compose.yml): renamed container to `gr-dev-frontend-app` (with `greenrich-frontend` alias), added `TZ=${TZ:-Asia/Bangkok}`, mapped `${FRONTEND_PORT:-40100}:5173`, parameterized `${SHARED_NETWORK:-iiot-net}`.
  - [dev-frontend/.env.example](dev-frontend/.env.example) & [dev-frontend/README.md](dev-frontend/README.md): added `TZ`, `SHARED_NETWORK`, `FRONTEND_PORT=40100`, updated Docker deployment notes.
- **`dev-netcam/`:**
  - [dev-netcam/docker-compose.yml](dev-netcam/docker-compose.yml): changed project `name: gr-dev-netcam`, named containers `gr-dev-netcam-backend` (alias `surv-backend` preserved for [dev-netcam/frontend/nginx.conf](dev-netcam/frontend/nginx.conf)) and `gr-dev-netcam-web` (alias `surv-web`), added `TZ`, mapped `${WEB_PORT:-40101}:80`, defaulted `RECORDINGS_SOURCE` to `/srv/greenrich/volumes/shared/mediamtx-recordings`.
  - [dev-netcam/.env.example](dev-netcam/.env.example): updated `GR_VOLUMES_ROOT`, `RECORDINGS_SOURCE`, `RTSP_PORT=554`, `SRT_PORT=40108`, `WEB_PORT=40101`, `TZ=Asia/Bangkok`.
- **`dev-notify/`:**
  - [dev-notify/docker-compose.yml](dev-notify/docker-compose.yml): renamed containers to `gr-dev-notify-app` (alias `dev-notify`) and `gr-dev-notify-redis` (alias `redis`), added `TZ`, mapped `${NOTIFY_HOST_PORT:-40102}:4200` and `${NOTIFY_REDIS_PORT:-40103}:6379`, replaced named volume `notify_data` with `${GR_VOLUMES_ROOT:-/srv/greenrich/volumes}/dev-notify/data:/app/data`.
  - [dev-notify/.env.example](dev-notify/.env.example) & [dev-notify/README.md](dev-notify/README.md): added `TZ`, `SHARED_NETWORK`, `GR_VOLUMES_ROOT`, `NOTIFY_HOST_PORT=40102`, `NOTIFY_REDIS_PORT=40103`, updated Docker healthcheck/UI URL.
- **`dev-upimage/`:**
  - [dev-upimage/docker-compose.yml](dev-upimage/docker-compose.yml) & new [dev-upimage/.env.example](dev-upimage/.env.example): renamed container to `gr-dev-upimage-cam-viewer` (alias `cam-ftp-viewer`), added `TZ`, mapped `${UPIMAGE_PORT:-40104}:8000`, updated `PUBLIC_BASE_URL` default to `:40104`, moved bind mount to `${GR_VOLUMES_ROOT:-/srv/greenrich/volumes}/dev-upimage/images:/images:ro`.
- **`docker-mediamtx/`:**
  - [docker-mediamtx/docker-compose.yaml](docker-mediamtx/docker-compose.yaml) & new [docker-mediamtx/.env.example](docker-mediamtx/.env.example): renamed container to `gr-docker-mediamtx-server` (alias `mediamtx`), added `TZ`, mapped RTSP `554:8554`, RTMP `1935:1935`, HLS `40105:8888`, WebRTC `40106:8889`, WebRTC ICE `40107:8189/udp`, SRT `40108:8890/udp`, moved mounts under `${GR_VOLUMES_ROOT:-/srv/greenrich/volumes}/docker-mediamtx/mediamtx.yml` and `${GR_VOLUMES_ROOT:-/srv/greenrich/volumes}/shared/mediamtx-recordings`.
- **`docker-mosquitto/`:**
  - [docker-mosquitto/docker-compose.yaml](docker-mosquitto/docker-compose.yaml) & new [docker-mosquitto/.env.example](docker-mosquitto/.env.example): renamed container to `gr-docker-mosquitto-broker` (alias `mosquitto`), added `TZ`, mapped `40109:1883` and `40110:9001`, replaced named volumes with `${GR_VOLUMES_ROOT:-/srv/greenrich/volumes}/docker-mosquitto/{config,data,log}`.
- **`docker-postgresql/`:**
  - [docker-postgresql/docker-compose.yaml](docker-postgresql/docker-compose.yaml) & new [docker-postgresql/.env.example](docker-postgresql/.env.example): renamed containers to `gr-docker-postgresql-db` (aliases `iiot-postgres`, `db`) and `gr-docker-postgresql-adminer` (alias `iiot-adminer`), added `TZ`, mapped `40111:5432` and `40112:8080`, replaced named volume `pgdata` with `${GR_VOLUMES_ROOT:-/srv/greenrich/volumes}/docker-postgresql/pgdata`.
- **`docker-telegraf/`:**
  - [docker-telegraf/docker-compose.yml](docker-telegraf/docker-compose.yml) & new [docker-telegraf/.env.example](docker-telegraf/.env.example): renamed container to `gr-docker-telegraf-agent` (alias `svr-telegraf`), added `TZ`, moved config mount to `${GR_VOLUMES_ROOT:-/srv/greenrich/volumes}/docker-telegraf/telegraf.conf:/etc/telegraf/telegraf.conf:ro`.

---

## 2. Final Port & Resource Allocation Matrix

| Folder | Service | Source | Container Name | Aliases (`iiot-net`) | Protocol | Container Port | Host Port | Volume / Bind Path (`GR_VOLUMES_ROOT=/srv/greenrich/volumes`) | `TZ` |
|---|---|---|---|---|---|---|---|---|---|
| `dev-frontend` | `greenrich-frontend` | `build` | `gr-dev-frontend-app` | `greenrich-frontend` | HTTP | `5173/tcp` | `40100` | — | `Asia/Bangkok` |
| `dev-netcam` | `backend` | `build` | `gr-dev-netcam-backend` | `surv-backend` | HTTP | `8000/tcp` | — | `${GR_VOLUMES_ROOT}/shared/mediamtx-recordings:/recordings` | `Asia/Bangkok` |
| `dev-netcam` | `web` | `build` | `gr-dev-netcam-web` | `surv-web` | HTTP | `80/tcp` | `40101` | — | `Asia/Bangkok` |
| `dev-notify` | `dev-notify` | `build` | `gr-dev-notify-app` | `dev-notify` | HTTP | `4200/tcp` | `40102` | `${GR_VOLUMES_ROOT}/dev-notify/data:/app/data`, `./config:/app/config:ro` | `Asia/Bangkok` |
| `dev-notify` | `redis` (`redis` profile) | `image` | `gr-dev-notify-redis` | `redis` | TCP | `6379/tcp` | `40103` | — | `Asia/Bangkok` |
| `dev-upimage` | `cam-viewer` | `build` | `gr-dev-upimage-cam-viewer` | `cam-ftp-viewer` | HTTP | `8000/tcp` | `40104` | `${GR_VOLUMES_ROOT}/dev-upimage/images:/images:ro` | `Asia/Bangkok` |
| `docker-mediamtx` | `mediamtx` | `image` | `gr-docker-mediamtx-server` | `mediamtx` | RTSP | `8554/tcp` | `554` | `${GR_VOLUMES_ROOT}/docker-mediamtx/mediamtx.yml:/mediamtx.yml:ro` | `Asia/Bangkok` |
| `docker-mediamtx` | `mediamtx` | `image` | `gr-docker-mediamtx-server` | `mediamtx` | RTMP | `1935/tcp` | `1935` | `${GR_VOLUMES_ROOT}/shared/mediamtx-recordings:/recordings` | `Asia/Bangkok` |
| `docker-mediamtx` | `mediamtx` | `image` | `gr-docker-mediamtx-server` | `mediamtx` | HLS | `8888/tcp` | `40105` | *(same as above)* | `Asia/Bangkok` |
| `docker-mediamtx` | `mediamtx` | `image` | `gr-docker-mediamtx-server` | `mediamtx` | WebRTC | `8889/tcp` | `40106` | *(same as above)* | `Asia/Bangkok` |
| `docker-mediamtx` | `mediamtx` | `image` | `gr-docker-mediamtx-server` | `mediamtx` | WebRTC ICE | `8189/udp` | `40107/udp` | *(same as above)* | `Asia/Bangkok` |
| `docker-mediamtx` | `mediamtx` | `image` | `gr-docker-mediamtx-server` | `mediamtx` | SRT | `8890/udp` | `40108/udp` | *(same as above)* | `Asia/Bangkok` |
| `docker-mosquitto` | `mosquitto` | `image` | `gr-docker-mosquitto-broker` | `mosquitto` | MQTT / WS | `1883/tcp`, `9001/tcp` | `40109`, `40110` | `${GR_VOLUMES_ROOT}/docker-mosquitto/{config,data,log}` | `Asia/Bangkok` |
| `docker-postgresql` | `db` | `image` | `gr-docker-postgresql-db` | `iiot-postgres`, `db` | TCP | `5432/tcp` | `40111` | `${GR_VOLUMES_ROOT}/docker-postgresql/pgdata:/home/postgres/pgdata` | `Asia/Bangkok` |
| `docker-postgresql` | `adminer` | `image` | `gr-docker-postgresql-adminer` | `iiot-adminer` | HTTP | `8080/tcp` | `40112` | — | `Asia/Bangkok` |
| `docker-telegraf` | `svr-telegraf` | `image` | `gr-docker-telegraf-agent` | `svr-telegraf` | — | — | — | `${GR_VOLUMES_ROOT}/docker-telegraf/telegraf.conf:/etc/telegraf/telegraf.conf:ro` | `Asia/Bangkok` |

*Timezone note:* `TZ=Asia/Bangkok` is set via environment variable on every service. `/etc/localtime` and `/etc/timezone` are **not** bind-mounted because Alpine images (`node:22-alpine`, `node:24-alpine`, `nginx:1.27-alpine`, `redis:7-alpine`, `eclipse-mosquitto:latest`) lack `tzdata` by default and Windows Docker Desktop hosts do not have `/etc/localtime`.

---

## 3. `1935` / `554` & External-Dependency Risks

- **`554` (RTSP) & `1935` (RTMP):** Currently only `docker-mediamtx` uses `554` and `1935` (zero collision). On Linux, binding host port `554` (<1024) requires root or `CAP_NET_BIND_SERVICE`; if another RTSP/RTMP service is added later, isolate via dedicated host IP bindings (`<ip>:554:8554`) or remap `MEDIAMTX_RTSP_PORT` / `MEDIAMTX_RTMP_PORT`.
- **External `iiot-net` network:** All 8 stacks require `docker network create iiot-net` before startup. Cross-stack DNS (`iiot-postgres`, `mosquitto`, `mediamtx`, `dev-notify`, `surv-backend`, `redis`) is preserved via `aliases:` on `iiot-net`.
- **External host clients:** Changing host ports (`5432` → `40111`, `1883` → `40109`, `8554` → `554`, `8888` → `40105`, `8084` → `40104`, etc.) requires updating external IoT gateways, cameras, or local `.env` files that connect from outside `iiot-net`.

---

## 4. Manual Data Migration Commands (Run Before Restarting Stacks)

```bash
# 1. Create target directories
sudo mkdir -p /srv/greenrich/volumes/{shared/mediamtx-recordings,docker-mediamtx,docker-mosquitto/{config,data,log},docker-postgresql/pgdata,docker-telegraf,dev-notify/data,dev-upimage/images}

# 2. Migrate existing host bind mounts
sudo rsync -av /srv/mediamtx/recordings/ /srv/greenrich/volumes/shared/mediamtx-recordings/
sudo rsync -av /srv/mediamtx/mediamtx.yml /srv/greenrich/volumes/docker-mediamtx/mediamtx.yml
sudo rsync -av /opt/svr-telegraf/telegraf.conf /srv/greenrich/volumes/docker-telegraf/telegraf.conf
sudo rsync -av /home/griiot/ftp/files/img-intru/ /srv/greenrich/volumes/dev-upimage/images/

# 3. Migrate existing Docker named volumes (adjust volume prefix if compose prefixed them)
docker run --rm -v pgdata:/from -v /srv/greenrich/volumes/docker-postgresql/pgdata:/to alpine sh -c "cp -a /from/. /to/"
docker run --rm -v mosquitto_config:/from -v /srv/greenrich/volumes/docker-mosquitto/config:/to alpine sh -c "cp -a /from/. /to/"
docker run --rm -v mosquitto_data:/from -v /srv/greenrich/volumes/docker-mosquitto/data:/to alpine sh -c "cp -a /from/. /to/"
docker run --rm -v mosquitto_log:/from -v /srv/greenrich/volumes/docker-mosquitto/log:/to alpine sh -c "cp -a /from/. /to/"
docker run --rm -v notify_data:/from -v /srv/greenrich/volumes/dev-notify/data:/to alpine sh -c "cp -a /from/. /to/"
```

---

## 5. Validation Output

Ran `docker compose -f <file> config -q` (Docker Compose `v5.0.1`) across all 8 stacks plus `dev-notify` with `--profile redis`:

```text
=== dev-frontend/docker-compose.yml ===
=== dev-netcam/docker-compose.yml ===
=== dev-notify/docker-compose.yml ===
=== dev-upimage/docker-compose.yml ===
=== docker-mediamtx/docker-compose.yaml ===
=== docker-mosquitto/docker-compose.yaml ===
=== docker-postgresql/docker-compose.yaml ===
=== docker-telegraf/docker-compose.yml ===
=== dev-notify (redis profile) ===
ALL_COMPOSE_CONFIGS_VALID
```

All 9 validations exited with code `0`.
