#!/usr/bin/env python3
"""Reproduce the memory table in the README.

Each measurement runs in a fresh interpreter, because peak RSS is a high-water
mark and never goes back down inside a single process.

    python3 bench/measure.py
"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "tests", "fixtures", "ai_sample.txt")

DRIVER = """
import json, resource, sys, time
sys.path.insert(0, %(root)r)
from ai_humanizer import detect, humanize
text = open(sys.argv[1], encoding="utf-8").read()
t0 = time.perf_counter()
report = detect(text)
t1 = time.perf_counter()
humanize(text, "medium")
t2 = time.perf_counter()
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
peak = peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024
print(json.dumps({
    "words": report["words"],
    "detect_ms": (t1 - t0) * 1000,
    "humanize_ms": (t2 - t1) * 1000,
    "rss_mb": peak,
}))
"""


def measure(repeat: int) -> dict:
    sample = open(SOURCE, encoding="utf-8").read()
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as handle:
        handle.write("\n\n".join([sample] * repeat))
        path = handle.name
    try:
        result = subprocess.run(
            [sys.executable, "-c", DRIVER % {"root": ROOT}, path],
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip())
        stats = json.loads(result.stdout)
        stats["bytes"] = os.path.getsize(path)
        return stats
    finally:
        os.unlink(path)


def main() -> int:
    rows = []
    for repeat in (1, 8, 60, 600):
        rows.append(measure(repeat))

    print("| Input | Words | detect | humanize | Peak RSS |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for row in rows:
        print(
            "| %.1f KB | %s | %.1f ms | %.1f ms | %.1f MB |"
            % (
                row["bytes"] / 1024,
                format(row["words"], ","),
                row["detect_ms"],
                row["humanize_ms"],
                row["rss_mb"],
            )
        )
    print("\npython %s on %s" % (sys.version.split()[0], sys.platform))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())