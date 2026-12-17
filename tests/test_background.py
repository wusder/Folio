import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

import server


class BackgroundApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.directory = base / "appearance"
        self.metadata = base / "appearance.json"
        self.patches = [
            patch.object(server, "BACKGROUND_DIR", self.directory),
            patch.object(server, "BACKGROUND_META", self.metadata),
            patch.object(server, "BACKGROUND_PREFS", base / "appearance-prefs.json"),
        ]
        for item in self.patches:
            item.start()
        self.httpd = server.make_server("127.0.0.1", 0)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=1)
        for item in reversed(self.patches):
            item.stop()
        self.tmp.cleanup()

    def request(self, path, method="GET", data=None, headers=None):
        req = urllib.request.Request(self.url + path, data=data, method=method, headers=headers or {})
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status, response.headers, response.read()

    def test_put_get_range_and_delete_background(self):
        payload = b"GIF89a-test-background"
        status, _, body = self.request("/api/app/background?name=wallpaper.gif", "PUT", payload,
                                       {"Content-Type": "image/gif"})
        result = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])
        self.assertEqual(result["background"]["content_type"], "image/gif")
        status, headers, body = self.request("/api/app/background")
        self.assertEqual(status, 200)
        self.assertEqual(body, payload)
        self.assertEqual(headers.get("Content-Type"), "image/gif")
        status, headers, body = self.request("/api/app/background", headers={"Range": "bytes=0-5"})
        self.assertEqual(status, 206)
        self.assertEqual(body, payload[:6])
        status, _, body = self.request("/api/app/background", "DELETE")
        self.assertEqual(status, 200)
        self.assertFalse(server.background_info())

    def test_rejects_disallowed_and_oversized_background_uploads(self):
        try:
            self.request("/api/app/background?name=payload.exe", "PUT", b"bad")
        except urllib.error.HTTPError as error:
            self.assertEqual(error.code, 415)
        else:
            self.fail("disallowed background extension must be rejected")
        try:
            self.request("/api/app/background?name=large.png", "PUT", b"x", {"Content-Length": str(81 * 1024 * 1024)})
        except (urllib.error.HTTPError, OSError):
            pass
        self.assertFalse(server.background_info())

    def test_brightness_is_saved_as_shared_server_preference(self):
        status, _, body = self.request("/api/app/background/brightness", "POST",
                                       json.dumps({"brightness": 92}).encode(),
                                       {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["brightness"], 92)
        self.assertEqual(server.background_brightness(), 92)


if __name__ == "__main__":
    unittest.main()
