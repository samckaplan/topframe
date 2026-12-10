import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*args, stdin=None):
    return subprocess.run(
        [sys.executable, "-m", "ai_humanizer"] + list(args),
        cwd=ROOT, input=stdin, capture_output=True, text=True,
    )


class CliTests(unittest.TestCase):
    def test_version(self):
        result = run("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("ai-humanizer", result.stdout)

    def test_humanize_writes_to_file(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out.txt")
            result = run("humanize", "tests/fixtures/ai_sample.txt", "-o", out, "-q")
            self.assertEqual(result.returncode, 0)
            with open(out, encoding="utf-8") as handle:
                body = handle.read()
            self.assertGreater(len(body), 100)
            self.assertNotIn("furthermore", body.lower())

    def test_humanize_reads_stdin(self):
        result = run("humanize", "-q", stdin="Furthermore, it is important to note that this works.")
        self.assertEqual(result.returncode, 0)
        self.assertIn("works", result.stdout)

    def test_humanize_json_reports_changes(self):
        result = run("humanize", "tests/fixtures/ai_sample.txt", "--json", "-q")
        payload = json.loads(result.stdout)
        self.assertIn("text", payload)
        self.assertGreater(payload["changes"]["cliches"], 5)
        self.assertNotIn("before", payload)

    def test_missing_file_is_a_clean_error(self):
        result = run("humanize", "definitely-not-here.txt")
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot read", result.stderr)

    def test_bench_runs(self):
        result = run("bench", "--repeat", "2")
        self.assertEqual(result.returncode, 0)
        self.assertIn("peak RSS", result.stdout)

    def test_launcher_runs_from_any_directory(self):
        launcher = os.path.join(ROOT, "bin", "ai-humanizer")
        result = subprocess.run(
            [launcher, "--version"], cwd=__import__("tempfile").gettempdir(),
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("ai-humanizer", result.stdout)


if __name__ == "__main__":
    unittest.main()