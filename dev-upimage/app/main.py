import asyncio
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

log = logging.getLogger("camnoti")

WATCH_DIR = "/images"
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}

PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://157.85.102.185:8084").strip()
NOTIFY_ENABLED = os.getenv("NOTIFY_ENABLED", "true").lower() in {"1", "true", "yes", "on"}
NOTIFY_URL = os.getenv("NOTIFY_URL", "http://dev-notify:4200").strip()
NOTIFY_API_KEY = os.getenv("NOTIFY_API_KEY", "").strip()
NOTIFY_DEVICE_ID = os.getenv("NOTIFY_DEVICE_ID", "CAM-INTRU").strip() or "CAM-INTRU"
NOTIFY_TIMEOUT = float(os.getenv("NOTIFY_TIMEOUT_SECONDS", "5"))

app = FastAPI()
if os.path.isdir(WATCH_DIR):
    app.mount("/images", StaticFiles(directory=WATCH_DIR), name="images")

# Store active SSE client queues
clients: set[asyncio.Queue] = set()
loop = None
_http_client: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(timeout=NOTIFY_TIMEOUT)
    return _http_client


def build_alert_payload(filename: str) -> dict:
    """Build an IncomingAlert payload compatible with dev-notify /api/v1/alerts."""
    encoded = quote(filename)
    image_path = f"/images/{encoded}"
    image_url = f"{PUBLIC_BASE_URL.rstrip('/')}{image_path}" if PUBLIC_BASE_URL else image_path
    return {
        "schema_version": "1.0",
        "event_id": f"camnoti-intr-{uuid4().hex[:12]}",
        "source": "dev-camnoti",
        "category": "intrusion",
        "event_type": "intrusion.detected",
        "severity": "critical",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "device_id": NOTIFY_DEVICE_ID,
        "message": f"New intrusion image received: {filename}\nImage: {image_url}",
        "metadata": {
            "filename": filename,
            "image_url": image_url,
            "image_path": image_path,
        },
    }


async def send_notification(filename: str, client: httpx.AsyncClient | None = None) -> bool:
    """Send an intrusion alert to dev-notify when a new image arrives."""
    if not NOTIFY_ENABLED or not NOTIFY_URL:
        return False
    payload = build_alert_payload(filename)
    headers = {"Content-Type": "application/json"}
    if NOTIFY_API_KEY:
        headers["X-API-Key"] = NOTIFY_API_KEY
    url = f"{NOTIFY_URL.rstrip('/')}/api/v1/alerts"
    http = client or _get_http_client()
    try:
        resp = await http.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        return True
    except Exception as exc:
        log.warning("notify %s failed: %s", filename, exc)
        return False


def _schedule_notify(path_str: str) -> None:
    ext = Path(path_str).suffix.lower()
    if ext in ALLOWED_EXTENSIONS and loop:
        filename = os.path.basename(path_str)
        # Delay slightly to ensure FTP write finishes before browser loads it
        loop.call_soon_threadsafe(
            lambda fn=filename: asyncio.create_task(notify_clients(fn))
        )


class ImageHandler(FileSystemEventHandler):
    def on_created(self, event):
        if not event.is_directory:
            _schedule_notify(event.src_path)

    def on_moved(self, event):
        if not event.is_directory:
            _schedule_notify(event.dest_path)


async def notify_clients(filename: str):
    await asyncio.sleep(0.5)
    for queue in list(clients):
        await queue.put(filename)
    await send_notification(filename)

@app.on_event("startup")
async def startup_event():
    global loop
    loop = asyncio.get_running_loop()
    observer = Observer()
    observer.schedule(ImageHandler(), WATCH_DIR, recursive=False)
    observer.start()

@app.get("/api/images")
def list_images():
    files = []
    for f in os.listdir(WATCH_DIR):
        path = os.path.join(WATCH_DIR, f)
        if os.path.isfile(path) and Path(f).suffix.lower() in ALLOWED_EXTENSIONS:
            files.append((f, os.path.getmtime(path)))
    # Sort newest first
    files.sort(key=lambda x: x[1], reverse=True)
    return {"images": [f[0] for f in files]}

@app.get("/api/stream")
async def stream(request: Request):
    queue = asyncio.Queue()
    clients.add(queue)

    async def event_generator():
        try:
            while True:
                if await request.is_disconnected():
                    break
                filename = await queue.get()
                yield f"data: {filename}\n\n"
        finally:
            clients.discard(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.get("/", response_class=HTMLResponse)
def index():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()
