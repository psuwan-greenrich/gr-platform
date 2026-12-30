import httpx

from .config import settings
from .logic import parse_duration

auth = httpx.BasicAuth(settings.mediamtx_user, settings.mediamtx_password)
api = httpx.AsyncClient(base_url=settings.mediamtx_api_url, auth=auth, timeout=8)
hls = httpx.AsyncClient(base_url=settings.mediamtx_hls_url, auth=auth, timeout=20,
                        follow_redirects=True)


async def list_paths() -> list[dict]:
    items, page = [], 0
    while True:
        r = await api.get("/v3/paths/list", params={"page": page, "itemsPerPage": 100})
        r.raise_for_status()
        data = r.json()
        items += data.get("items") or []
        page += 1
        if page >= data.get("pageCount", 1):
            return items


async def auth_method() -> str | None:
    r = await api.get("/v3/config/global/get")
    r.raise_for_status()
    return r.json().get("authMethod")


def desired(camera) -> dict:
    conf: dict = {"record": camera.enabled,
                  "recordSegmentDuration": f"{camera.segment_seconds}s"}
    # Only one component may delete files. Take over only when our retention is on.
    if settings.retention_enabled:
        conf["recordDeleteAfter"] = "0s"
    return conf


def _differs(key: str, have, want) -> bool:
    if key.startswith("record") and key != "record":
        try:
            return parse_duration(str(have)) != parse_duration(str(want))
        except ValueError:
            return True
    return have != want


async def sync_path(camera) -> None:
    """Create or update the per-path config. Sends a request only when something differs."""
    want = desired(camera)
    r = await api.get(f"/v3/config/paths/get/{camera.path}")
    if r.status_code == 404:
        r = await api.post(f"/v3/config/paths/add/{camera.path}", json=want)
    else:
        r.raise_for_status()
        have = r.json()
        changed = {k: v for k, v in want.items() if _differs(k, have.get(k), v)}
        if not changed:
            return
        r = await api.patch(f"/v3/config/paths/patch/{camera.path}", json=changed)
    r.raise_for_status()


async def delete_path(path: str) -> None:
    r = await api.delete(f"/v3/config/paths/delete/{path}")
    if r.status_code != 404:
        r.raise_for_status()
