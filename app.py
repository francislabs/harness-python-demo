import json
import os
import platform
import socket
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_NAME = os.environ.get("APP_NAME", "harness-python-demo")
APP_VERSION = os.environ.get("APP_VERSION", "1.0.0")
PORT = int(os.environ.get("PORT", "8080"))


def build_info_payload() -> dict:
    return {
        "service": APP_NAME,
        "version": APP_VERSION,
        "status": "ok",
        "python_version": platform.python_version(),
        "hostname": socket.gethostname(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


class AppHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, status: int, html: str) -> None:
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/healthz":
            self._send_json(HTTPStatus.OK, {"status": "healthy"})
            return

        if self.path == "/api/info":
            self._send_json(HTTPStatus.OK, build_info_payload())
            return

        if self.path == "/":
            info = build_info_payload()
            html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{info['service']}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 640px; margin: 3rem auto; padding: 0 1rem; color: #111827; }}
    .card {{ border: 1px solid #e5e7eb; border-radius: 12px; padding: 1.5rem; box-shadow: 0 1px 3px rgba(0,0,0,0.06); }}
    .badge {{ display: inline-block; background: #dcfce7; color: #166534; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.85rem; font-weight: 600; }}
    code {{ background: #f3f4f6; padding: 0.15rem 0.35rem; border-radius: 4px; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>{info['service']} <span class="badge">healthy</span></h1>
    <p>Simple Python application built and deployed with Harness 3.0.</p>
    <ul>
      <li><strong>Version:</strong> <code>{info['version']}</code></li>
      <li><strong>Python:</strong> <code>{info['python_version']}</code></li>
      <li><strong>Pod / Host:</strong> <code>{info['hostname']}</code></li>
      <li><strong>Endpoints:</strong> <code>/healthz</code>, <code>/api/info</code></li>
    </ul>
  </div>
</body>
</html>"""
            self._send_html(HTTPStatus.OK, html)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found", "path": self.path})

    def log_message(self, fmt: str, *args) -> None:
        return


def create_server(host: str = "0.0.0.0", port: int = PORT) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), AppHandler)


if __name__ == "__main__":
    server = create_server(port=PORT)
    print(f"Starting {APP_NAME} v{APP_VERSION} on 0.0.0.0:{PORT}", flush=True)
    server.serve_forever()
