import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

from ai_humanizer.server import make_server

HERE = os.path.dirname(os.path.abspath(__file__))


def fixture(name):
    with open(os.path.join(HERE, "fixtures", name), encoding="utf-8") as handle:
        return handle.read()


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def url(self, path):
        return "http://127.0.0.1:%d%s" % (self.port, path)

    def get(self, path):
        with urllib.request.urlopen(self.url(path), timeout=10) as response:
            return response.status, response.headers.get("Content-Type"), response.read()

    def post(self, path, payload, **headers):
        request = urllib.request.Request(
            self.url(path), data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", **headers},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read().decode("utf-8"))

    def test_index_is_served(self):
        status, content_type, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", content_type)
        self.assertIn(b"ai-humanizer", body)
        self.assertIn(b"app.js", body)

    def test_assets_have_correct_types(self):
        for path, expected in (
            ("/app.css", "text/css"),
            ("/app.js", "javascript"),
            ("/favicon.svg", "image/svg"),
        ):
            status, content_type, body = self.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn(expected, content_type, path)
            self.assertGreater(len(body), 50, path)

    def test_unknown_path_is_404(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get("/../ai_humanizer/cli.py")
        with caught.exception as error:
            self.assertEqual(error.code, 404)

    def test_health(self):
        status, content_type, body = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertIn("application/json", content_type)
        payload = json.loads(body.decode("utf-8"))
        self.assertIn("version", payload)
        self.assertIn("rss_mb", payload)
        self.assertEqual(sorted(payload["levels"]), ["light", "medium", "strong"])

    def test_model_discovery_and_rewrite(self):
        expected = {"text": "Edited.", "model": "local:latest", "changes": {}, "warnings": []}
        options = [{"id": "local:latest", "label": "Local", "fixed_settings": False}]
        with patch("ai_humanizer.server.model_options", return_value=options):
            _, _, body = self.get("/api/models")
            self.assertEqual(json.loads(body), {"models": options})
        with patch("ai_humanizer.server.rewrite_with_model", return_value=expected) as model:
            self.assertEqual(self.post("/api/humanize", {"text": "Draft.", "model": "local"}), (200, expected))
            model.assert_called_once_with("Draft.", "local", level="medium", seed=7)

    def test_model_rewrite_rejects_foreign_origin_and_host(self):
        with patch("ai_humanizer.server.rewrite_with_model") as model:
            for headers in ({"Origin": "https://example.invalid"}, {"Host": "example.invalid"}):
                status, _ = self.post("/api/humanize", {"text": "Draft.", "model": "local"}, **headers)
                self.assertEqual(status, 403)
            model.assert_not_called()

    def test_humanize_returns_text_and_changes(self):
        status, payload = self.post(
            "/api/humanize", {"text": fixture("ai_sample.txt"), "level": "strong"}
        )
        self.assertEqual(status, 200)
        self.assertIn("text", payload)
        self.assertIn("changes", payload)
        self.assertNotIn("before", payload)
        self.assertNotIn("furthermore", payload["text"].lower())

    def test_humanize_rejects_a_bad_level(self):
        status, payload = self.post("/api/humanize", {"text": "hello there", "level": "nope"})
        self.assertEqual(status, 400)
        self.assertIn("level", payload["error"])

    def test_empty_text_is_rejected(self):
        status, payload = self.post("/api/humanize", {"text": "   "})
        self.assertEqual(status, 400)
        self.assertIn("paste", payload["error"])

    def test_non_string_text_is_rejected(self):
        status, _ = self.post("/api/humanize", {"text": 42})
        self.assertEqual(status, 400)

    def test_malformed_json_is_rejected(self):
        request = urllib.request.Request(
            self.url("/api/humanize"), data=b"{not json",
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=10)
        with caught.exception as error:
            self.assertEqual(error.code, 400)

    def test_unknown_endpoint_is_404(self):
        status, _ = self.post("/api/detect", {})
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
