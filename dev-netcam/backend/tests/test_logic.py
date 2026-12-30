from datetime import datetime, timedelta, timezone

import pytest

from app import logic, security


def test_parse_duration_and_size():
    assert logic.parse_duration("15m") == 900
    assert logic.parse_duration("1h30m") == 5400
    assert logic.parse_duration("15m0s") == 900
    assert logic.parse_size("500MB") == 500_000_000
    assert logic.parse_size("1gb") == 10**9


@pytest.mark.parametrize("mode,value", [("duration", "30s"), ("duration", "7h"), ("duration", ""),
                                        ("size", "1MB"), ("size", "500"), ("other", "1h")])
def test_invalid_limits(mode, value):
    with pytest.raises(ValueError):
        logic.validate_limit(mode, value)


def test_size_mode_segment_length():
    assert logic.segment_seconds("size", "500MB", 2000) == 2000  # 500 MB at 2 Mbps
    assert logic.segment_seconds("size", "50MB", 100000) == 60   # clamped low
    assert logic.segment_seconds("size", "10GB", 64) == 21600    # clamped high
    assert not logic.needs_update(1000, 1200)
    assert logic.needs_update(1000, 1300)


def test_segment_names():
    utc = timezone.utc
    assert logic.parse_segment_name("2026-12-05_07-30-00-123456.mp4") == datetime(2026, 12, 5, 7, 30, 0, 123456, utc)
    assert logic.parse_segment_name("2026-12-05_07-30-00-000000_+0700.mp4") == datetime(2026, 12, 5, 0, 30, tzinfo=utc)
    assert logic.parse_segment_name("notes.mp4") is None
    assert logic.parse_segment_name("2026-13-05_07-30-00.mp4") is None


def test_end_reason():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    end = start + timedelta(seconds=900)
    assert logic.end_reason(start, end, "duration", 900, []) == "duration"
    assert logic.end_reason(start, end, "size", 900, []) == "size"
    assert logic.end_reason(start, end, "duration", 900, [end]) == "disconnect"
    assert logic.end_reason(start, start + timedelta(seconds=100), "duration", 900, []) == "unknown"


def test_path_state_old_and_new_field_names():
    old = logic.path_state({"ready": True, "bytesReceived": 5, "readers": [{}], "tracks": ["H265"]})
    new = logic.path_state({"online": True, "inboundBytes": 5, "tracks2": [{"codec": "H265"}]})
    assert old["online"] and new["online"]
    assert old["bytes"] == new["bytes"] == 5
    assert new["tracks"] == ["H265"]


def test_path_names():
    assert logic.PATH_RE.match("cam-01")
    assert not logic.PATH_RE.match("../etc")
    assert not logic.PATH_RE.match("a/b")


def test_passwords_and_sessions():
    stored = security.hash_password("secret")
    assert security.verify_password("secret", stored)
    assert not security.verify_password("wrong", stored)
    assert not security.verify_password("x", "garbage")
    token = security.make_session("k" * 32, 7, "2")
    assert security.read_session(token, "k" * 32) == (7, "2")
    assert security.read_session(token, "z" * 32) is None
    assert security.read_session("0" + token[1:], "k" * 32) is None  # tampered user id
    assert security.read_session(security.make_session("k" * 32, 7, "2", ttl=-1), "k" * 32) is None
    assert security.read_session("", "k" * 32) is None


def test_hls_file_names():
    for good in ("index.m3u8", "video1_stream.m3u8", "a1b2_video1_seg7.mp4"):
        assert logic.HLS_FILE_RE.match(good)
    for bad in ("../cam2/index.m3u8", "%2e%2e", "a/b.m3u8", "..", "", "index.m3u8\n"):
        assert not logic.HLS_FILE_RE.match(bad)
