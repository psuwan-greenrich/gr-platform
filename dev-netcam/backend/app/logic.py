"""Pure rules with no third-party dependencies, so they can be tested anywhere."""
import re
from datetime import datetime, timedelta, timezone

PATH_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
HLS_FILE_RE = re.compile(r"^[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*\Z")
MIN_SEG, MAX_SEG = 60, 6 * 3600
MIN_SIZE, MAX_SIZE = 50 * 10**6, 10 * 10**9
FILE_RE = re.compile(
    r"^(\d{4})-(\d\d)-(\d\d)_(\d\d)-(\d\d)-(\d\d)(?:-(\d{1,6}))?(?:_?([+-]\d{4}))?\.mp4$"
)


def parse_duration(text: str) -> int:
    """'15m', '1h', '1h30m', '900s' -> seconds."""
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?", text.strip().lower())
    if not m or not any(m.groups()):
        raise ValueError(f"invalid duration: {text!r}")
    h, mi, s = m.groups()
    return int(int(h or 0) * 3600 + int(mi or 0) * 60 + float(s or 0))


def parse_size(text: str) -> int:
    """'500MB', '1GB' -> bytes (decimal units)."""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(MB|GB)", text.strip(), re.I)
    if not m:
        raise ValueError(f"invalid size: {text!r} (use MB or GB)")
    return int(float(m[1]) * (10**9 if m[2].upper() == "GB" else 10**6))


def validate_limit(mode: str, value: str) -> None:
    if mode == "duration":
        if not MIN_SEG <= parse_duration(value) <= MAX_SEG:
            raise ValueError("duration must be between 1m and 6h")
    elif mode == "size":
        if not MIN_SIZE <= parse_size(value) <= MAX_SIZE:
            raise ValueError("size must be between 50MB and 10GB")
    else:
        raise ValueError("mode must be 'duration' or 'size'")


def segment_seconds(mode: str, value: str, kbps: float) -> int:
    """Segment duration to give MediaMTX. In size mode it is derived from bitrate."""
    if mode == "duration":
        return parse_duration(value)
    seconds = parse_size(value) * 8 / (max(kbps, 1) * 1000)
    return int(min(max(seconds, MIN_SEG), MAX_SEG))


def needs_update(current: int, wanted: int, tolerance: float = 0.25) -> bool:
    return current <= 0 or abs(wanted - current) / current > tolerance


def parse_segment_name(name: str, default_tz=timezone.utc) -> datetime | None:
    m = FILE_RE.match(name)
    if not m:
        return None
    y, mo, d, h, mi, s, frac, offset = m.groups()
    tz = default_tz
    if offset:
        delta = timedelta(hours=int(offset[1:3]), minutes=int(offset[3:5]))
        tz = timezone(delta if offset[0] == "+" else -delta)
    try:
        local = datetime(int(y), int(mo), int(d), int(h), int(mi), int(s),
                         int((frac or "0").ljust(6, "0")), tzinfo=tz)
    except ValueError:
        return None
    return local.astimezone(timezone.utc)


def end_reason(start: datetime, end: datetime, mode: str, seg_seconds: int,
               disconnects: list[datetime]) -> str:
    if any(end - timedelta(seconds=15) <= t <= end + timedelta(seconds=30) for t in disconnects):
        return "disconnect"
    if seg_seconds > 0 and (end - start).total_seconds() >= 0.9 * seg_seconds:
        return mode
    return "unknown"


def path_state(item: dict) -> dict:
    """Normalise a MediaMTX /v3/paths/list item. Field names differ between versions."""
    online = item.get("online", item.get("ready", item.get("available", False)))
    source = item.get("source") or {}
    tracks = item.get("tracks") or [t.get("codec", "") for t in item.get("tracks2") or []]
    return {
        "online": bool(online),
        "bytes": int(item.get("inboundBytes", item.get("bytesReceived", 0)) or 0),
        "readers": len(item.get("readers") or []),
        "source": source.get("type"),
        "source_id": source.get("id"),
        "tracks": [str(t) for t in tracks],
    }
