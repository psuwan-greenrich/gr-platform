# 4G H.265 Surveillance & Recording Console

A web console for cameras that **push** H.265 video over 4G to [MediaMTX](https://github.com/bluenviron/mediamtx).
MediaMTX records the streams to disk as fMP4 without re-encoding. The console manages cameras, shows
status, plays and downloads recordings, monitors storage and controls who sees which camera.

## Contents
1. [Overview](#1-overview)
2. [Installation](#2-installation)
3. [Configuration](#3-configuration)
4. [User manual](#4-user-manual)
5. [Must know](#5-must-know)
6. [Security](#6-security)
7. [Maintenance](#7-maintenance)
8. [Troubleshooting](#8-troubleshooting)
9. [API and project layout](#9-api-and-project-layout)
10. [Test status](#10-test-status)

---

## 1. Overview

```
4G cameras --RTSP / RTMP / SRT--> [mediamtx] --writes fMP4--> recordings folder
                                      ^  API :9997, HLS :8888       ^
browser --> [web :WEB_PORT] --> [backend] --------------------------/ --> [postgres]
```

| Container | Part of this project | Role |
|---|---|---|
| `web` | yes | nginx serving the React UI and forwarding `/api` |
| `backend` | yes | FastAPI: API, status polling, file indexing, cleanup |
| MediaMTX | no (existing) | Receives streams and records |
| PostgreSQL | no (existing) | Cameras, users, events, recording index |

Features: camera management with ingest URLs, live grid (HLS), recording search, playback and
download, time or size based segments, retention, disk warnings, optional stream authentication,
and users with per-camera roles.

---

## 2. Installation

### Requirements
- Linux server with Docker and Docker Compose v2
- Running MediaMTX and PostgreSQL containers
- Disk space for video (see [Storage](#storage-planning))
- A public IP or domain name if cameras connect over the internet

Run the commands as root or a user allowed to use Docker. The examples use these names; replace
them with yours: network `iiot-net`, database container `iiot-postgres`, MediaMTX container
`mediamtx`, project folder `/root/docker-cctv`, recordings `/srv/mediamtx/recordings`.

### Step 1: Shared network
All containers must share one Docker network.
```bash
docker ps --format 'table {{.Names}}\t{{.Networks}}'
docker network create iiot-net          # skip if it exists
```
Add it to the MediaMTX and PostgreSQL compose files (or Portainer stacks):
```yaml
services:
  <service>:
    networks: [default, iiot-net]
networks:
  iiot-net:
    external: true
```
`docker network connect` also works, but is lost when the container is recreated.

### Step 2: Database
```bash
PGADMIN=$(docker exec iiot-postgres printenv POSTGRES_USER); PGADMIN=${PGADMIN:-postgres}
DBPASS=$(openssl rand -hex 24); echo "$DBPASS"     # you need this in step 4
docker exec iiot-postgres psql -U "$PGADMIN" -d postgres -c "CREATE ROLE surv LOGIN PASSWORD '$DBPASS';"
docker exec iiot-postgres psql -U "$PGADMIN" -d postgres -c "CREATE DATABASE surv OWNER surv;"
```
Tables are created and upgraded automatically when the backend starts.

### Step 3: MediaMTX
Create the folders and the config file **before** deploying. If a mounted file does not exist,
Docker creates a folder with that name and the container fails to start.
```bash
mkdir -p /srv/mediamtx/recordings
nano /srv/mediamtx/mediamtx.yml
```
```yaml
api: yes
hls: yes
hlsVariant: fmp4            # required for H.265

authMethod: internal
authInternalUsers:
  - user: any               # cameras publish without a password
    pass:
    permissions:
      - action: publish
  - user: surv-backend      # = MEDIAMTX_USER
    pass: PUT_MEDIAMTX_PASSWORD_HERE
    permissions:
      - action: api
      - action: read
      - action: playback

pathDefaults:
  record: yes
  recordFormat: fmp4
  recordPath: /recordings/%path/%Y-%m-%d_%H-%M-%S-%f   # one folder per camera is required
  recordSegmentDuration: 15m
  recordDeleteAfter: 7d

paths:
  all_others:               # remove to refuse paths that are not registered cameras
```
MediaMTX compose file or Portainer stack:
```yaml
services:
  mediamtx:
    image: bluenviron/mediamtx:1.22.1      # pin the version
    container_name: mediamtx
    restart: unless-stopped
    environment:
      - MTX_RTSPTRANSPORTS=tcp
    ports:
      - "8554:8554"       # RTSP
      - "1935:1935"       # RTMP
      - "8890:8890/udp"   # SRT
    volumes:
      - /srv/mediamtx/mediamtx.yml:/mediamtx.yml:ro
      - /srv/mediamtx/recordings:/recordings
    networks: [default, iiot-net]
networks:
  iiot-net:
    external: true
```
Do not publish `9997` (control API). The console does not need `8888` or `8889` published.

### Step 4: Console
```bash
cd /root/docker-cctv
cp .env.example .env
for key in MEDIAMTX_PASSWORD ADMIN_PASSWORD SESSION_SECRET WEBHOOK_SECRET; do
  sed -i "s/^$key=$/$key=$(openssl rand -hex 24)/" .env
done
nano .env
```
Set at least:
```ini
SHARED_NETWORK=iiot-net
RECORDINGS_SOURCE=/srv/mediamtx/recordings
DATABASE_URL=postgresql+asyncpg://surv:<DBPASS>@iiot-postgres:5432/surv
PUBLIC_HOST=<public IP or domain>
WEB_PORT=8083
```
Copy the `MEDIAMTX_PASSWORD` value into `mediamtx.yml`, restart MediaMTX, then start:
```bash
docker restart mediamtx
docker compose up -d --build
docker compose ps
docker compose logs --tail=20 backend
```
If MediaMTX stores recordings in a named volume, use `docker-compose.named-volume.yml`
(instructions are inside the file).

### Step 5: Verify
Open `http://<server>:<WEB_PORT>`, sign in as `admin`, add a camera with path `test01`, then send
a test stream (needs `ffmpeg`):
```bash
ffmpeg -re -f lavfi -i testsrc2=size=1280x720:rate=25 -c:v libx265 -preset ultrafast \
  -tag:v hvc1 -b:v 2M -g 50 -t 120 -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:8554/test01
```
Expect: the camera goes online, a recording appears within about 30 seconds, and after the stream
ends a `disconnect` event appears and the file downloads.

Then check permissions:
```bash
python3 scripts/rbac_check.py http://127.0.0.1:<WEB_PORT> .env
```

---

## 3. Configuration
Settings are in `.env`. Apply changes with `docker compose up -d` (a plain restart is not enough).

| Variable | Default | Meaning |
|---|---|---|
| `SHARED_NETWORK` | `surv-net` | Existing Docker network |
| `RECORDINGS_SOURCE` | required | Host folder MediaMTX records into |
| `DATABASE_URL` | required | `postgresql+asyncpg://user:password@host:5432/db` |
| `MEDIAMTX_API_URL` / `MEDIAMTX_HLS_URL` | `http://mediamtx:9997` / `:8888` | Internal addresses |
| `MEDIAMTX_USER` / `MEDIAMTX_PASSWORD` | `surv-backend` / required, 12+ | Console's MediaMTX account |
| `PUBLIC_HOST` | example address | Shown in camera push URLs. Replace it |
| `RTSP_PORT` / `RTMP_PORT` / `SRT_PORT` | 8554 / 1935 / 8890 | Shown in push URLs |
| `WEB_PORT` | 8080 | Console port |
| `ADMIN_USER` / `ADMIN_PASSWORD` | `admin` / required, 10+ | Super-admin |
| `SESSION_SECRET` | required, 32+ | Signs login cookies |
| `COOKIE_SECURE` | `false` | Set `true` when served over HTTPS |
| `ENABLE_STREAM_AUTH_WEBHOOK` | `false` | Require stream passwords |
| `WEBHOOK_SECRET` | required, 16+ | Protects the auth webhook |
| `RECORDINGS_TZ` | `UTC` | Time zone of MediaMTX file names. Match the MediaMTX container |
| `DEFAULT_RECORD_MODE` | `duration` | `duration` or `size` |
| `DEFAULT_DURATION` / `DEFAULT_SIZE` | `15m` / `500MB` | Default limits |
| `DEFAULT_RETENTION_DAYS` | 7 | Default retention |
| `SIZE_APPLY_WHILE_ONLINE` | `false` | Retune size mode while recording |
| `RETENTION_ENABLED` | `false` | Delete files past each camera's retention |
| `EMERGENCY_DELETE_ENABLED` | `false` | Delete oldest files when disk is critical |
| `MIN_KEEP_HOURS` | 24 | Emergency deletion never removes newer files |
| `DISK_WARN_PERCENT` / `DISK_CRITICAL_PERCENT` | 80 / 90 | Disk thresholds |

Use letters and numbers in passwords. Characters such as `@ : / # ? % $` can break
`DATABASE_URL` or `.env`.

---

## 4. User manual

### Sign in
Open the console and sign in. A session lasts 12 hours. The `admin` password is in `.env`:
`grep '^ADMIN_PASSWORD=' .env`. Normal users can change their own password with **Password**.

### Roles

| Ability | viewer | operator | admin |
|---|---|---|---|
| Live view, list and play recordings | assigned | assigned | all |
| Download recordings, connect/disconnect history | no | assigned | all |
| Edit camera name and notes | no | assigned | all |
| Add/delete cameras, stream passwords, record settings | no | no | yes |
| Storage page, system warnings, user management | no | no | yes |

Admin sees the tabs Cameras, Live, Recordings, Storage and Users. Other users see Live and Recordings.

### Add a camera (admin)
**Cameras** tab, fill in:

| Field | Notes |
|---|---|
| Name | Display name |
| Path (stream key) | Letters, digits, `_`, `-`. Cannot be changed later |
| Location / 4G notes | Free text |
| Record limit by | Duration (1m to 6h, e.g. `15m`, `1h`) or Size (50MB to 10GB, e.g. `500MB`) |
| Expected bitrate | Size mode only. Set it close to the camera's real bitrate |
| Retention (days) | See [Retention](#retention-read-this) |
| Active | Off stops recording for this camera |

The stream password is shown **once**. Save it if you plan to use stream authentication, or create
a new one later with **New password**.

### Configure the camera
Copy a URL from the camera card into the camera's push settings.

| Protocol | Open mode | With stream authentication |
|---|---|---|
| RTSP | `rtsp://HOST:8554/PATH` | `rtsp://PATH:PASSWORD@HOST:8554/PATH` |
| RTMP | `rtmp://HOST:1935/PATH` | `rtmp://HOST:1935/PATH?user=PATH&pass=PASSWORD` |
| SRT | `srt://HOST:8890?streamid=publish:PATH` | `srt://HOST:8890?streamid=publish:PATH:PATH:PASSWORD` |

Recommended camera settings: H.265, key frame every 1 to 2 seconds, and a bitrate comfortably below
the real 4G upload speed. Use RTSP over TCP. H.265 over RTMP needs a camera that supports
Enhanced RTMP; otherwise use RTSP or SRT.

### Live view
Cameras show as online or offline, with bitrate, readers and codecs. Recent events are listed below.
Live video has a delay of several seconds. If the browser cannot decode H.265, a message is shown;
try Safari, or a recent Chrome or Edge with hardware HEVC support. Recording is not affected.

### Recordings
Filter by camera and time range. Each file shows start time, estimated length, size and why it ended:

| Ended by | Meaning |
|---|---|
| `duration` / `size` | Reached the segment limit |
| `disconnect` | The stream dropped |
| `unknown` | Could not be determined |
| `recording` | Still being written; cannot be downloaded yet |

**Play** works if the browser supports H.265. **Download** (operator, admin) saves the MP4; VLC plays it.

### Storage (admin)
Shows disk use, per-camera use, estimated days until full and the last cleanup.

### Users (admin)
Add a username (3 to 32 lower-case letters, digits, `_ . -`) and a password of 10+ characters.
For each camera choose **No access**, **Viewer** or **Operator**. Changes apply immediately.
**Disable**, **Reset password** and **Delete** end or block the user's sessions. `admin` is reserved.

### Delete a camera (admin)
Removes the camera, its events, recording list and user assignments. **Video files stay on disk**
and are no longer shown or cleaned up by the console.

---

## 5. Must know

### Retention (read this)
- While `RETENTION_ENABLED=false`, the console deletes nothing. MediaMTX still deletes files after
  `recordDeleteAfter` (7 days above), **whatever the camera's "keep" value says**.
- With `RETENTION_ENABLED=true`, the console deletes files past each camera's retention and sets
  `recordDeleteAfter: 0s` on registered cameras. Cleanup then stops if the backend is down.
  It also removes older files that already exist. Cleanup runs every 10 minutes.
- Turning it off again does not restore `recordDeleteAfter` until MediaMTX is restarted.
- Files from paths that are not registered cameras are only handled by MediaMTX.
- Emergency deletion works only if `EMERGENCY_DELETE_ENABLED=true`. Other data on the same disk
  also counts toward disk use.

### Storage planning
Per camera per day = bitrate (Mbps) x 10.8 GB.

| Bitrate | 1 camera, 1 day | 1 camera, 7 days |
|---|---|---|
| 1 Mbps | 10.8 GB | 76 GB |
| 2 Mbps | 21.6 GB | 151 GB |
| 4 Mbps | 43.2 GB | 302 GB |

### Size mode is approximate
MediaMTX splits by time. The console converts size to a duration using the bitrate, so files can be
larger or smaller than the target. Retuning happens while the camera is offline unless
`SIZE_APPLY_WHILE_ONLINE=true`.

### If something is down

| Down | Open mode | Stream authentication on |
|---|---|---|
| `web` or `backend` | Recording continues | Current streams continue; reconnects are refused |
| PostgreSQL | Recording continues; console unusable | Same as above |
| MediaMTX | Nothing is recorded | Nothing is recorded |

### Other limits
- Status is polled every 5 seconds, so very short drops can be missed.
- Recording length in the UI is estimated from file times.
- Events are kept for 90 days.
- Live view is HLS only. No WebRTC player and no transcoding.
- After MediaMTX restarts, camera settings are restored within about 30 seconds.
- Run one backend instance only.

---

## 6. Security

### Anonymous viewing
Roles apply **only to the console**. If `user: any` in `mediamtx.yml` has `action: read`, anyone who
can reach MediaMTX can watch a camera by its path, without signing in. The config in step 3 does not
allow this. To fix an existing file, delete the `- action: read` line **under `user: any`** and run
`docker restart mediamtx`.

### Stream authentication (optional)
In open mode anyone who reaches the ingest ports can publish, and fill your disk.
To require camera passwords:
1. Create new passwords for the cameras and enter the authenticated URLs in each camera.
2. In `mediamtx.yml`, replace `authMethod` and `authInternalUsers` with:
   ```yaml
   authMethod: http
   authHTTPAddress: http://surv-backend:8000/api/v1/webhooks/mediamtx/auth?secret=<WEBHOOK_SECRET>
   authHTTPExclude: []
   ```
   and remove `all_others`.
3. Set `ENABLE_STREAM_AUTH_WEBHOOK=true`, run `docker compose up -d`, then `docker restart mediamtx`.

In this mode viewing is allowed only through the console. **Test it with one camera first**
(see [Test status](#10-test-status)). The console warns if the two settings disagree.

### Checklist
- [ ] Expose only the web port and the ingest ports you use (8554/tcp, 1935/tcp, 8890/udp)
- [ ] Never expose 9997 or PostgreSQL
- [ ] Put HTTPS in front of the console and set `COOKIE_SECURE=true`
- [ ] Remember that Docker-published ports can bypass `ufw`; check the firewall from outside
- [ ] RTSP and RTMP send passwords unencrypted; use RTSPS, RTMPS, VPN or a private APN
- [ ] Keep `.env` private: `chmod 600 .env`
- [ ] A viewer who can play a recording can also save it with browser tools

---

## 7. Maintenance

```bash
docker compose ps                         # status
docker compose logs -f backend            # logs
docker compose up -d                      # apply .env changes
docker compose up -d --build              # apply code changes
docker compose down                       # stop the console (MediaMTX keeps recording)
docker compose run --rm backend sh -c "pip install -q pytest && python -m pytest -q"
```

### Backup
```bash
PGADMIN=$(docker exec iiot-postgres printenv POSTGRES_USER); PGADMIN=${PGADMIN:-postgres}
docker exec iiot-postgres pg_dump -U "$PGADMIN" surv > surv-$(date +%F).sql
cp /root/docker-cctv/.env env-$(date +%F).bak
cp /srv/mediamtx/mediamtx.yml mediamtx-$(date +%F).yml
```
Video files are not in the database. Back up the recordings folder separately if needed.

### Restore the database
This replaces the current contents of the `surv` database.
```bash
docker compose stop backend
docker exec iiot-postgres psql -U "$PGADMIN" -d postgres -c "DROP DATABASE surv;" -c "CREATE DATABASE surv OWNER surv;"
docker exec -i iiot-postgres psql -U "$PGADMIN" -d surv < surv-YYYY-MM-DD.sql
docker compose start backend
```

### Upgrade
Back up first, replace the code (keep `.env` and any local compose changes), then
`docker compose up -d --build`. Upgrade MediaMTX only after testing, because setting names can change.

---

## 8. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `network ... could not be found` | `SHARED_NETWORK` does not match `docker network ls` |
| Backend `Restarting`, `ValidationError` for `Settings` | A password or secret is empty or too short |
| `Temporary failure in name resolution` | Wrong host in `DATABASE_URL`, or not on the same network |
| `password authentication failed` | `DATABASE_URL` password differs from the database role |
| MediaMTX: `not a directory` mounting `mediamtx.yml` | The host path is a folder. Remove the container, `rmdir` it, create the file |
| Banner "MediaMTX unreachable" | API off, wrong URL, not on the network, or wrong `surv-backend` password |
| Push URLs show `203.0.113.10` | Set `PUBLIC_HOST` |
| Camera cannot connect | Check public IP, router forwarding, firewall, and the exact path |
| Camera online but no recordings | `RECORDINGS_SOURCE` or `recordPath` does not match; camera not Active |
| Wrong recording times | `RECORDINGS_TZ` does not match the MediaMTX time zone |
| Black or "cannot decode" video | Browser lacks H.265. Download and use VLC |
| Cannot sign in after many tries | Wait one minute |

Useful checks:
```bash
docker logs --tail=50 mediamtx
docker compose exec backend python -c "import asyncio; from app import mediamtx; print(asyncio.run(mediamtx.list_paths()))"
ls -lh /srv/mediamtx/recordings/<path>/
df -h /srv/mediamtx/recordings
```

---

## 9. API and project layout

All routes are under `/api/v1` and use the login cookie.

| Route | Access |
|---|---|
| `POST /login`, `POST /logout` | public |
| `GET /me`, `POST /me/password`, `GET /status` | signed in |
| `GET /cameras`, `/events`, `/recordings`, `/recordings/{id}/file`, `/live/{path}/{file}` | filtered by assignment |
| `PATCH /cameras/{id}/info` | operator or admin |
| `POST /cameras`, `PUT/DELETE /cameras/{id}`, `POST /cameras/{id}/rotate`, `GET /storage` | admin |
| `GET /roles`, `GET/POST /users`, `PATCH/DELETE /users/{id}`, `PUT /users/{id}/cameras` | admin |
| `POST /webhooks/mediamtx/auth` | MediaMTX only; blocked by the web proxy |

Permissions are checked in the backend on every request against `users`, `user_cameras`,
`roles` and `role_permissions`. The default is no access. `admin` comes from `.env`, has no database
row and bypasses the checks.

```
backend/app/        main.py, users.py, access.py, queries.py, workers.py, mediamtx.py, logic.py
backend/migrations/ database schema (rbac.sql for users and roles)
backend/tests/      unit tests
frontend/src/       React UI
scripts/            rbac_check.py
docker-compose.yml  web + backend
.env.example        settings template
mediamtx.sample.yml reference config
```

---

## 10. Test status

| Area | Status |
|---|---|
| Unit tests for limits, file names, sessions | Passed |
| Role and camera permissions on a deployed system (`rbac_check.py`) | Passed, including one recording download |
| Size mode with real cameras | Not verified |
| Retention and emergency deletion | Not verified. Try on test data first |
| Stream authentication with MediaMTX 1.22.1 | Not verified |
| Live H.265 playback across browsers, real 4G reconnects | Not verified |
