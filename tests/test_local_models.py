import hashlib
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from ai_humanizer import local_models
from ai_humanizer.providers import cloud_presets


class OllamaHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self.reply()

    def do_POST(self):
        self.reply(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

    def reply(self, req=None):
        self.server.requests.append((self.path, req))
        status, data = self.server.responses[self.path]
        self.send_response(status)
        if status == 302:
            self.send_header("Location", "https://example.invalid/remote")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


OPEN_Q4 = local_models.OPEN_MODEL + ":Q4_K_M"
GO_Q4 = local_models.GO_MODEL + ":Q4_K_M"
ORIGINAL_Q4 = local_models.ORIGINAL_MODEL + ":Q4_K_M"


class LocalModelsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ollama = ThreadingHTTPServer(("127.0.0.1", 0), OllamaHandler)
        cls.thread = threading.Thread(target=cls.ollama.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.ollama.shutdown()
        cls.ollama.server_close()

    def setUp(self):
        self.ollama.requests = []
        self.ollama.responses = {
            "/api/status": (200, {"cloud": {"disabled": True}}),
            "/api/tags": (200, {"models": [
                {"name": "qwen:latest"},
                {"model": OPEN_Q4},
                {"model": GO_Q4},
                {"name": ORIGINAL_Q4},
                {"name": local_models.FEATHER_MODEL},
                {"name": local_models.GO_MODEL + ":cloud"},
                {"name": local_models.OPEN_MODEL + ":Q8_0", "remote_host": "https://ollama.com"},
            ]}),
            "/api/chat": (200, {"done": True, "message": {"content": "Priya filed 3 reports."}}),
            "/api/generate": (200, {"done": True, "response": "Priya filed 5 reports."}),
        }
        config = patch.dict(os.environ, {
            "AI_HUMANIZER_OLLAMA_PORT": str(self.ollama.server_port),
            "HTTP_PROXY": "http://example.invalid",
        })
        config.start()
        self.addCleanup(config.stop)

    def test_discovery_filters_cloud_models_and_prefers_compact_humanizer(self):
        self.assertEqual(local_models.installed_models(), [
            OPEN_Q4, GO_Q4, local_models.FEATHER_MODEL, ORIGINAL_Q4,
        ])

    def test_chat_preserves_original_draft_and_flags_fact_changes(self):
        result = local_models.rewrite_with_model("Priya had filed 5 reports.", OPEN_Q4.lower(), "strong", 17)
        self.assertEqual(result["model"], OPEN_Q4)
        self.assertEqual(result["text"], "Priya filed 3 reports.")
        self.assertEqual(len(result["warnings"]), 1)
        path, req = self.ollama.requests[-1]
        self.assertEqual(path, "/api/chat")
        self.assertEqual(req["messages"][-1]["content"], "Priya had filed 5 reports.")
        self.assertIn("more freely", req["messages"][0]["content"])
        self.assertEqual(req["options"]["seed"], 17)

    def test_gohumanize_uses_publisher_training_prompt(self):
        local_models.rewrite_with_model("Draft.", GO_Q4)
        path, req = self.ollama.requests[-1]
        self.assertEqual(path, "/api/generate")
        self.assertTrue(req["raw"])
        self.assertEqual(req["options"]["temperature"], 0.3)
        self.assertIn("facts and the order of ideas", req["prompt"])
        self.assertTrue(req["prompt"].endswith("<think>\n\n</think>\n\n"))

    def test_feather_uses_original_raw_completion_format(self):
        prompt = local_models._completion_prompt(" X ")
        self.assertEqual(hashlib.sha256(prompt.encode()).hexdigest()[:16], "cc51d66b4c593fbe")
        result = local_models.rewrite_with_model("Priya had filed 5 reports.", local_models.FEATHER_MODEL)
        self.assertEqual(result["warnings"], [])
        path, req = self.ollama.requests[-1]
        self.assertEqual(path, "/api/generate")
        self.assertTrue(req["raw"])
        self.assertTrue(req["prompt"].endswith("\n\n### Rewritten:\n\n"))
        self.assertEqual(req["options"]["top_k"], 0)

    def test_cloud_enabled_and_redirect_fail_before_sending_draft(self):
        for response in [(200, {"cloud": {"disabled": False}}), (302, {})]:
            self.ollama.requests.clear()
            self.ollama.responses["/api/status"] = response
            with self.assertRaises(local_models.LocalModelError):
                local_models.rewrite_with_model("private draft", OPEN_Q4)
            self.assertEqual(self.ollama.requests, [("/api/status", None)])

    def test_uninstalled_model_is_not_sent_to_runtime(self):
        with self.assertRaisesRegex(local_models.LocalModelError, "installed"):
            local_models.rewrite_with_model("private draft", "qwen:latest")
        self.assertEqual(self.ollama.requests, [("/api/status", None), ("/api/tags", None)])

    def test_truncated_output_is_rejected(self):
        self.ollama.responses["/api/chat"] = (200, {
            "done": True, "done_reason": "length", "message": {"content": "partial"},
        })
        with self.assertRaisesRegex(local_models.LocalModelError, "output space"):
            local_models.rewrite_with_model("private draft", OPEN_Q4)

    def test_provider_config_reports_presence_without_exporting_keys(self):
        with patch.dict(os.environ, {"HF_TOKEN": "test-secret"}):
            presets = cloud_presets()
        self.assertTrue(presets[0]["key_available"])
        self.assertFalse(presets[1]["enabled"])
        self.assertNotIn("test-secret", json.dumps(presets))


if __name__ == "__main__":
    unittest.main()
