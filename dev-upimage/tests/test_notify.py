import asyncio
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx

APP_DIR = Path(__file__).resolve().parent.parent / "app"
sys.path.insert(0, str(APP_DIR))

# Stub watchdog if not installed in local test environment.
if "watchdog" not in sys.modules:
    watchdog_mod = types.ModuleType("watchdog")
    observers_mod = types.ModuleType("watchdog.observers")
    events_mod = types.ModuleType("watchdog.events")
    observers_mod.Observer = object
    events_mod.FileSystemEventHandler = object
    sys.modules["watchdog"] = watchdog_mod
    sys.modules["watchdog.observers"] = observers_mod
    sys.modules["watchdog.events"] = events_mod

import main  # noqa: E402


class TestCamNoti(unittest.IsolatedAsyncioTestCase):
    def test_build_alert_payload(self):
        payload = main.build_alert_payload("intrusion 01.jpg")
        expected_url = "http://157.85.102.185:8084/images/intrusion%2001.jpg"
        self.assertEqual(payload["source"], "dev-camnoti")
        self.assertEqual(payload["category"], "intrusion")
        self.assertEqual(payload["event_type"], "intrusion.detected")
        self.assertEqual(payload["severity"], "critical")
        self.assertEqual(payload["device_id"], main.NOTIFY_DEVICE_ID)
        self.assertIn("intrusion 01.jpg", payload["message"])
        self.assertIn(expected_url, payload["message"])
        self.assertEqual(payload["metadata"]["filename"], "intrusion 01.jpg")
        self.assertEqual(payload["metadata"]["image_url"], expected_url)

    async def test_send_notification_posts_to_notify(self):
        captured = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["url"] = str(request.url)
            captured["api_key"] = request.headers.get("x-api-key")
            captured["body"] = request.content.decode()
            return httpx.Response(202, json={"status": "accepted"})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch.object(main, "NOTIFY_ENABLED", True), \
             patch.object(main, "NOTIFY_URL", "http://dev-notify:4200/"), \
             patch.object(main, "NOTIFY_API_KEY", "dev-notify-secret-key"):
            ok = await main.send_notification("intrusion_01.jpg", client=client)
        await client.aclose()

        self.assertTrue(ok)
        self.assertEqual(captured["url"], "http://dev-notify:4200/api/v1/alerts")
        self.assertEqual(captured["api_key"], "dev-notify-secret-key")
        self.assertIn('"intrusion.detected"', captured["body"])

    async def test_send_notification_handles_error(self):
        def handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(500)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch.object(main, "NOTIFY_ENABLED", True), \
             patch.object(main, "NOTIFY_URL", "http://dev-notify:4200"):
            ok = await main.send_notification("intrusion_01.jpg", client=client)
        await client.aclose()
        self.assertFalse(ok)

    async def test_notify_clients_puts_sse_and_sends_notification(self):
        q = asyncio.Queue()
        main.clients.add(q)
        try:
            with patch.object(main, "send_notification", AsyncMock(return_value=True)) as mock_send:
                await main.notify_clients("intrusion_02.jpg")
            self.assertEqual(await q.get(), "intrusion_02.jpg")
            mock_send.assert_awaited_once_with("intrusion_02.jpg")
        finally:
            main.clients.discard(q)


if __name__ == "__main__":
    unittest.main()
