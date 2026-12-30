import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

# Set required env vars before importing app modules.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://pgadmin:pgP%40ssw0rd@157.85.102.185:5432/pgdb_grprjiiot")
os.environ.setdefault("MEDIAMTX_PASSWORD", "test-mediamtx-pass")
os.environ.setdefault("ADMIN_PASSWORD", "test-admin-pass")
os.environ.setdefault("SESSION_SECRET", "s" * 32)
os.environ.setdefault("WEBHOOK_SECRET", "w" * 16)

from app import db, notify, workers  # noqa: E402
from app.config import settings  # noqa: E402


class TestDbSchema(unittest.TestCase):
    def test_valid_schema(self):
        self.assertEqual(db.valid_schema("cam4g"), "cam4g")
        self.assertEqual(db.valid_schema("  public "), "public")
        self.assertEqual(db.valid_schema(""), "")

    def test_invalid_schema_raises(self):
        for bad in ("cam4g; DROP TABLE users;", "123abc", "cam-4g", "a.b"):
            with self.assertRaises(ValueError):
                db.valid_schema(bad)


class TestNotify(unittest.IsolatedAsyncioTestCase):
    def test_build_camera_alert_payload_offline(self):
        payload = notify.build_camera_alert_payload(
            camera_id=1,
            camera_name="Gate Cam",
            camera_path="cam-01",
            offline=True,
            stream_source="rtsp",
        )
        self.assertEqual(payload["source"], "dev-cam4g")
        self.assertEqual(payload["category"], "camera")
        self.assertEqual(payload["event_type"], "camera.lost")
        self.assertEqual(payload["severity"], "warning")
        self.assertEqual(payload["device_id"], "cam-01")
        self.assertIn("Gate Cam", payload["message"])
        self.assertIn("went offline", payload["message"])
        self.assertEqual(payload["metadata"]["camera_id"], 1)
        self.assertEqual(payload["metadata"]["camera_path"], "cam-01")

    def test_build_camera_alert_payload_online(self):
        payload = notify.build_camera_alert_payload(
            camera_id=2,
            camera_name="Yard Cam",
            camera_path="cam-02",
            offline=False,
            stream_source="rtsp",
        )
        self.assertEqual(payload["event_type"], "camera.recovered")
        self.assertEqual(payload["severity"], "info")
        self.assertIn("back online", payload["message"])

    async def test_send_camera_event_posts_to_notify(self):
        captured = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["url"] = str(request.url)
            captured["api_key"] = request.headers.get("x-api-key")
            captured["body"] = request.content.decode()
            return httpx.Response(202, json={"status": "accepted"})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch.object(settings, "notify_enabled", True), \
             patch.object(settings, "notify_url", "http://dev-notify:4200/"), \
             patch.object(settings, "notify_api_key", "secret-key"):
            ok = await notify.send_camera_event(
                camera_id=1,
                camera_name="Gate Cam",
                camera_path="cam-01",
                offline=True,
                stream_source="rtsp",
                client=client,
            )
        await client.aclose()
        self.assertTrue(ok)
        self.assertEqual(captured["url"], "http://dev-notify:4200/api/v1/alerts")
        self.assertEqual(captured["api_key"], "secret-key")
        self.assertIn('"camera.lost"', captured["body"])

    async def test_send_camera_event_skips_when_disabled_or_unconfigured(self):
        with patch.object(settings, "notify_enabled", False), \
             patch.object(settings, "notify_url", "http://dev-notify:4200"):
            self.assertFalse(await notify.send_camera_event(
                camera_id=1, camera_name="Cam", camera_path="cam-01", offline=True
            ))
        with patch.object(settings, "notify_enabled", True), \
             patch.object(settings, "notify_url", ""):
            self.assertFalse(await notify.send_camera_event(
                camera_id=1, camera_name="Cam", camera_path="cam-01", offline=True
            ))

    async def test_send_camera_event_handles_http_error(self):
        def handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(500, json={"error": "down"})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch.object(settings, "notify_enabled", True), \
             patch.object(settings, "notify_url", "http://dev-notify:4200"):
            ok = await notify.send_camera_event(
                camera_id=1,
                camera_name="Gate Cam",
                camera_path="cam-01",
                offline=True,
                client=client,
            )
        await client.aclose()
        self.assertFalse(ok)


class TestWorkersPollNotify(unittest.IsolatedAsyncioTestCase):
    async def test_poll_once_notifies_on_offline_and_recovery(self):
        cam = SimpleNamespace(id=1, name="Gate Cam", path="cam-01", measured_kbps=0.0)
        workers.live.clear()
        workers.live["cam-01"] = {
            "online": True,
            "source_id": "src-1",
            "source": "rtsp",
            "bytes": 1000,
            "kbps": 0.0,
            "t": 1.0,
        }

        fake_result = MagicMock()
        fake_result.all.return_value = [cam]
        fake_db = MagicMock()
        fake_db.scalars = AsyncMock(return_value=fake_result)
        fake_db.commit = AsyncMock()
        fake_session_cm = MagicMock()
        fake_session_cm.__aenter__ = AsyncMock(return_value=fake_db)
        fake_session_cm.__aexit__ = AsyncMock(return_value=False)

        with patch.object(workers.mediamtx, "list_paths", AsyncMock(return_value=[])), \
             patch.object(workers.mediamtx, "auth_method", AsyncMock(return_value="internal")), \
             patch.object(workers, "Session", return_value=fake_session_cm), \
             patch.object(workers.notify, "send_camera_event", AsyncMock(return_value=True)) as mock_send:
            await workers.poll_once()

        mock_send.assert_awaited_once_with(
            camera_id=1,
            camera_name="Gate Cam",
            camera_path="cam-01",
            offline=True,
            stream_source="rtsp",
        )

        # Now simulate camera coming back online
        online_item = {"name": "cam-01", "ready": True, "source": {"id": "src-2", "type": "rtspSession"}}
        with patch.object(workers.mediamtx, "list_paths", AsyncMock(return_value=[online_item])), \
             patch.object(workers.mediamtx, "auth_method", AsyncMock(return_value="internal")), \
             patch.object(workers, "Session", return_value=fake_session_cm), \
             patch.object(workers.notify, "send_camera_event", AsyncMock(return_value=True)) as mock_send:
            await workers.poll_once()

        mock_send.assert_awaited_once_with(
            camera_id=1,
            camera_name="Gate Cam",
            camera_path="cam-01",
            offline=False,
            stream_source="rtspSession",
        )


if __name__ == "__main__":
    unittest.main()
