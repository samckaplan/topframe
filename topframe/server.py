"""Local web UI for topframe.

Deliberately boring transport: ``http.server`` from the standard library, bound
to loopback, serving three static files and two JSON endpoints. No Flask, no
Node, no bundler, no CDN. If the package is installed, the UI is a directory of
plain files shipped inside it.
"""

import json
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional, Tuple

from . import __version__
from .detect import detect
from .humanize import LEVELS, humanize

_UI_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui")
_MAX_BODY = 4 * 1024 * 1024

_STATIC = {
    "index.html": "text/html; charset=utf-8",
    "app.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
    "favicon.svg": "image/svg+xml",
}


def _rss_mb() -> float:
    try:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024
    except Exception:  # pragma: no cover - platform without resource
        return 0.0


class _Handler(BaseHTTPRequestHandler):
    server_version = "topframe/" + __version__
    protocol_version = "HTTP/1.1"

    # -- plumbing ---------------------------------------------------------

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        if getattr(self.server, "verbose", False):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _error(self, status: int, message: str) -> None:
        self._json(status, {"error": message})

    def _body(self) -> Optional[Dict[str, Any]]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._error(400, "bad Content-Length")
            return None
        if length > _MAX_BODY:
            self._error(413, "text too large (limit is 4 MB)")
            return None
        raw = self.rfile.read(length) if length else b""
        try:
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._error(400, "body must be JSON")
            return None
        if not isinstance(payload, dict):
            self._error(400, "body must be a JSON object")
            return None
        return payload

    @staticmethod
    def _text(payload: Dict[str, Any]) -> Optional[str]:
        text = payload.get("text")
        if text is None:
            return ""
        if not isinstance(text, str):
            return None
        return text

    # -- routes -----------------------------------------------------------

    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]

        if path == "/api/health":
            self._json(200, {
                "version": __version__,
                "python": sys.version.split()[0],
                "rss_mb": round(_rss_mb(), 1),
                "levels": sorted(LEVELS),
            })
            return

        name = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
        if name not in _STATIC:
            self._error(404, "not found")
            return

        full = os.path.join(_UI_DIR, name)
        try:
            with open(full, "rb") as handle:
                body = handle.read()
        except OSError:
            self._error(500, "UI asset missing from the install: " + name)
            return
        self._send(200, body, _STATIC[name])

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]

        if path not in ("/api/detect", "/api/humanize"):
            self._error(404, "not found")
            return

        payload = self._body()
        if payload is None:
            return

        text = self._text(payload)
        if text is None:
            self._error(400, "'text' must be a string")
            return
        if not text.strip():
            self._error(400, "paste some text first")
            return

        try:
            if path == "/api/detect":
                self._json(200, detect(text))
                return

            level = payload.get("level", "medium")
            if level not in LEVELS:
                self._error(400, "level must be one of: " + ", ".join(sorted(LEVELS)))
                return
            seed = payload.get("seed", 7)
            if not isinstance(seed, int) or isinstance(seed, bool):
                self._error(400, "seed must be an integer")
                return

            before = detect(text)["score"]
            result = humanize(text, level=level, seed=seed)
            after_report = detect(str(result["text"]))
            self._json(200, {
                "text": result["text"],
                "changes": result["changes"],
                "level": level,
                "before": before,
                "after": after_report["score"],
                "report": after_report,
            })
        except Exception as exc:  # pragma: no cover - defensive
            self._error(500, "internal error: %s" % exc)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: Tuple[str, int], verbose: bool = False) -> None:
        self.verbose = verbose
        super().__init__(address, _Handler)


def make_server(host: str = "127.0.0.1", port: int = 8765, verbose: bool = False) -> Server:
    return Server((host, port), verbose=verbose)


def serve(
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
    verbose: bool = False,
) -> int:
    try:
        server = make_server(host, port, verbose=verbose)
    except OSError as exc:
        print(
            "topframe: cannot listen on %s:%d (%s).\n"
            "          try another port: topframe serve --port 0" % (host, port, exc.strerror or exc),
            file=sys.stderr,
        )
        return 2
    bound_host, bound_port = server.server_address[:2]
    url = "http://%s:%d/" % (bound_host, bound_port)
    print("topframe ui  " + url)
    print("             ctrl-c to stop")
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()
    return 0