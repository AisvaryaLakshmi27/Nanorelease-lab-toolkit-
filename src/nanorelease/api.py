"""Dependency-free HTTP API + the web dashboard."""
from __future__ import annotations

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import analysis, demo
from .dashboard import HTML
from .errors import ValidationError

MAX_BODY = 2_000_000


def _route(method: str, path: str, body: dict):
    if method == "GET" and path == "/":
        return 200, HTML, "text/html; charset=utf-8"
    if method == "GET" and path == "/healthz":
        return 200, {"status": "ok"}, None
    m = re.fullmatch(r"/v1/demo/([a-z0-9_]+)", path)
    if method == "GET" and m:
        if m[1] not in demo.DATASETS:
            return 404, {"error": f"unknown demo dataset; choose from {sorted(demo.DATASETS)}"}, None
        return 200, {"name": m[1], "csv": demo.DATASETS[m[1]]()}, None
    if method == "POST" and path == "/v1/analyze":
        return 200, analysis.run(body.get("kind"), body.get("inputs", {})), None
    if method == "POST" and path == "/v1/verify":
        return 200, analysis.verify(body.get("receipt") or {}, body.get("kind"), body.get("inputs", {})), None
    return 404, {"error": f"no route for {method} {path}"}, None


def create_server(host: str = "127.0.0.1", port: int = 8765, quiet: bool = False) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            if not quiet:
                super().log_message(*a)

        def _go(self, method):
            try:
                body = {}
                if method == "POST":
                    n = int(self.headers.get("Content-Length") or 0)
                    if n > MAX_BODY:
                        raise ValidationError("request body too large")
                    try:
                        body = json.loads(self.rfile.read(n) or b"{}")
                    except json.JSONDecodeError:
                        raise ValidationError("body must be valid JSON") from None
                    if not isinstance(body, dict):
                        raise ValidationError("body must be a JSON object")
                status, payload, ctype = _route(method, self.path.split("?")[0], body)
            except ValidationError as e:
                status, payload, ctype = 400, {"error": str(e)}, None
            except Exception:
                status, payload, ctype = 500, {"error": "unexpected error"}, None
            data = payload.encode() if isinstance(payload, str) else json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", ctype or "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._go("GET")

        def do_POST(self):
            self._go("POST")

    ThreadingHTTPServer.daemon_threads = True
    return ThreadingHTTPServer((host, port), Handler)
