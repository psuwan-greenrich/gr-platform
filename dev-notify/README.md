# dev-notify — Centralized Infrastructure Alert & Notification Hub

Production-ready notification & alert correlation service for physical and IIoT infrastructure systems (intrusion detection, solar/mains power failures, camera offline/recovery).

---

## Architecture

```mermaid
flowchart LR
    Detectors["Detectors / Edge Gateways<br/>(NVR, PLC, MediaMTX, IIoT)"] -->|"POST /api/v1/alerts<br/>(X-API-Key / HMAC-SHA256)"| API["Fastify API<br/>(202 Accepted)"]
    MQTT["MQTT Broker<br/>(Optional)"] -->|"alerts/#"| Queue["Ingest Queue<br/>(Memory or Redis)"]
    API --> Queue
    Queue --> Processor["Signal Processor<br/>1. Idempotency (event_id)<br/>2. Cooldown / Debounce<br/>3. Recovery Correlation"]
    Processor --> Store["Persistence<br/>(SQLite / PostgreSQL)"]
    Processor --> Router["YAML/JSON Routing Rules"]
    Router --> Dispatcher["Dispatcher<br/>(Exponential Backoff + Jitter)"]
    Dispatcher --> Channels["Webhook · Telegram · Slack<br/>Discord · Email · SMS/Push"]
    Dispatcher -->|"Permanent Failure"| DLQ["Dead-Letter Queue"]
```

---

## Repository Structure

```text
dev-notify/
├── config/
│   └── routing.example.yml         # Sample YAML routing rules & channel definitions
├── scripts/
│   └── send-alert.mjs              # CLI test sender (--preset intrusion|solar|mains|camera|recover)
├── src/
│   ├── api/
│   │   ├── auth.ts                 # X-API-Key & X-Signature-256 (HMAC-SHA256) verification
│   │   └── routes.ts               # /api/v1/alerts, /api/v1/alerts/:id, /ack, /dlq, /healthz
│   ├── channels/
│   │   ├── adapters.ts             # Webhook (signed), Telegram, Slack, Discord, Email, SMS/WhatsApp/Push
│   │   ├── dispatcher.ts           # Retry with exponential backoff + jitter & DLQ fallback
│   │   └── types.ts                # Pluggable ChannelAdapter interface
│   ├── config/
│   │   ├── env.ts                  # Zod-validated environment configuration
│   │   └── routing.ts              # YAML/JSON rule loader & wildcard matcher
│   ├── db/
│   │   └── store.ts                # AlertStore (SQLite default via node:sqlite, Postgres via pg)
│   ├── queue/
│   │   ├── ingestQueue.ts          # MemoryIngestQueue, RedisIngestQueue, MqttAlertConsumer
│   │   └── processor.ts            # Idempotency, cooldown grouping, recovery correlation
│   ├── types/alert.ts              # Versioned alert payload schema & domain models
│   ├── utils/logger.ts             # Pino JSON logger with secret/token redaction
│   ├── app.ts                      # Fastify application factory
│   └── server.ts                   # Entrypoint & graceful shutdown
├── tests/
│   ├── api.test.ts                 # Auth, 202 ingestion, list/detail/ack, healthz
│   ├── processor.test.ts           # Idempotency, cooldown grouping, recovery correlation
│   └── routing.test.ts             # Routing rules, retries, and DLQ
├── Dockerfile                      # Multi-stage non-root node:24-alpine with HEALTHCHECK
├── docker-compose.yml              # dev-notify + optional Redis profile
└── .env.example
```

---

## Quick Start

### 1. Local Development
```bash
cp .env.example .env
npm install
npm run dev
```

Run tests & typecheck:
```bash
npm run typecheck
npm test
```

### 2. Docker Compose
```bash
cp .env.example .env
docker compose up -d --build
```
To enable Redis-backed queueing, set `QUEUE_MODE=redis` in `.env` and start with the `redis` profile:
```bash
docker compose --profile redis up -d --build
```

Check health or open the built-in Web Admin UI (Docker host port `40102`, or `4200` for local `npm run dev`):
```bash
curl http://localhost:40102/healthz
# Web Admin UI: http://localhost:40102/
```

---

## Payload Schema (`POST /api/v1/alerts`)

Authenticate with either `X-API-Key: <NOTIFY_API_KEY>` or `X-Signature-256: sha256=<hmac-sha256-hex>`.

```json
{
  "schema_version": "1.0",
  "event_id": "evt-intr-001",
  "source": "perimeter-ai-nvr",
  "category": "intrusion",
  "event_type": "intrusion.detected",
  "severity": "critical",
  "timestamp": "2026-12-18T11:00:00Z",
  "device_id": "CAM-GATE-01",
  "message": "Unauthorized person detected inside Zone A perimeter",
  "metadata": { "zone": "North Gate", "confidence": 0.94 }
}
```

---

## `curl` Test Commands

### 1. Intrusion Detected
```bash
curl -X POST http://localhost:4200/api/v1/alerts \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-notify-secret-key" \
  -d '{
    "event_id": "evt-intrusion-001",
    "source": "perimeter-ai-nvr",
    "category": "intrusion",
    "event_type": "intrusion.detected",
    "severity": "critical",
    "timestamp": "2026-12-18T11:05:00Z",
    "device_id": "CAM-GATE-01",
    "message": "Unauthorized person detected inside North Gate",
    "metadata": { "zone": "North Gate", "confidence": 0.94 }
  }'
```

### 2. Solar Power Failure
```bash
curl -X POST http://localhost:4200/api/v1/alerts \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-notify-secret-key" \
  -d '{
    "event_id": "evt-solar-001",
    "source": "solartech-plc",
    "category": "power",
    "event_type": "power.solar_failed",
    "severity": "critical",
    "timestamp": "2026-12-18T11:06:00Z",
    "device_id": "INV-001",
    "message": "Solar DC bus voltage dropped below 120V during daylight",
    "metadata": { "pv_voltage": 98.4, "pv_power_kw": 0 }
  }'
```

### 3. Mains Power Failure
```bash
curl -X POST http://localhost:4200/api/v1/alerts \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-notify-secret-key" \
  -d '{
    "event_id": "evt-mains-001",
    "source": "ats-controller",
    "category": "power",
    "event_type": "power.mains_failed",
    "severity": "critical",
    "timestamp": "2026-12-18T11:07:00Z",
    "device_id": "ATS-MAIN-01",
    "message": "Mains grid utility power lost; switched to backup battery",
    "metadata": { "ac_input_voltage": 0, "battery_soc_pct": 86 }
  }'
```

### 4. Camera Lost & Recovery
```bash
curl -X POST http://localhost:4200/api/v1/alerts \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-notify-secret-key" \
  -d '{
    "event_id": "evt-cam-lost-001",
    "source": "mediamtx-watchdog",
    "category": "camera",
    "event_type": "camera.lost",
    "severity": "warning",
    "timestamp": "2026-12-18T11:08:00Z",
    "device_id": "CAM-02",
    "message": "RTSP stream heartbeat timeout after 30s",
    "metadata": { "rtsp_url": "rtsp://157.85.102.185:8554/cam2" }
  }'

curl -X POST http://localhost:4200/api/v1/alerts \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-notify-secret-key" \
  -d '{
    "event_id": "evt-cam-rec-001",
    "source": "mediamtx-watchdog",
    "category": "camera",
    "event_type": "camera.recovered",
    "severity": "info",
    "timestamp": "2026-12-18T11:09:00Z",
    "device_id": "CAM-02",
    "message": "RTSP stream restored and receiving frames",
    "metadata": { "rtsp_url": "rtsp://157.85.102.185:8554/cam2" }
  }'
```

### 5. List, Inspect & Acknowledge Incidents
```bash
curl -H "X-API-Key: dev-notify-secret-key" http://localhost:4200/api/v1/alerts
curl -H "X-API-Key: dev-notify-secret-key" http://localhost:4200/api/v1/alerts/<INCIDENT_ID>
curl -X POST -H "X-API-Key: dev-notify-secret-key" http://localhost:4200/api/v1/alerts/<INCIDENT_ID>/ack
```

### 6. CLI Sender Script
```bash
npm run send-alert -- --preset intrusion
npm run send-alert -- --preset solar --hmac
npm run send-alert -- --preset mains
npm run send-alert -- --preset camera
npm run send-alert -- --preset recover
```
