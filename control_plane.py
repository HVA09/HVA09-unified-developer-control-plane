#!/usr/bin/env python3
"""Loopback-only, read-only developer control plane (Python stdlib only)."""
from __future__ import annotations

import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
REGISTRY = ROOT / "config" / "services.json"
WEB = ROOT / "web" / "index.html"
HOST = "127.0.0.1"
PORT = 8765
TIMEOUT_SECONDS = 1.5
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")
LOOPBACK_NAMES = {"localhost", "127.0.0.1", "::1"}
HTTP_ALLOWED_HOSTS = {"localhost", "127.0.0.1"}


class RegistryError(ValueError):
    """Raised when the service registry is malformed or unsafe."""


def validate_service(service: Any) -> dict[str, Any]:
    if not isinstance(service, dict):
        raise RegistryError("Each service entry must be an object.")
    service_id = service.get("id")
    name = service.get("name")
    if not isinstance(service_id, str) or not ID_PATTERN.fullmatch(service_id):
        raise RegistryError("Service id must be a lowercase slug (max 48 chars).")
    if not isinstance(name, str) or not name.strip() or len(name) > 100:
        raise RegistryError(f"{service_id}: name must contain 1-100 characters.")
    url = service.get("health_url")
    if url is not None:
        if not isinstance(url, str) or len(url) > 500:
            raise RegistryError(f"{service_id}: health_url must be null or a URL.")
        try:
            parsed = urllib.parse.urlsplit(url)
            hostname = parsed.hostname
            _ = parsed.port
        except ValueError as exc:
            raise RegistryError(f"{service_id}: malformed health_url authority or port.") from exc
        if parsed.scheme not in {"http", "https"} or hostname not in LOOPBACK_NAMES:
            raise RegistryError(f"{service_id}: health_url must target localhost.")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise RegistryError(
                f"{service_id}: credentials, query strings, and fragments are not allowed."
            )
        if not parsed.path.startswith("/"):
            raise RegistryError(f"{service_id}: health_url must include an absolute path.")
    return {
        "id": service_id,
        "name": name.strip(),
        "repository": str(service.get("repository", ""))[:150],
        "role": str(service.get("role", ""))[:240],
        "health_url": url,
    }


def load_registry(path: Path = REGISTRY) -> list[dict[str, Any]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RegistryError(f"Cannot read service registry: {exc}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("services"), list):
        raise RegistryError("Registry must contain a services array.")
    services = [validate_service(item) for item in payload["services"]]
    ids = [item["id"] for item in services]
    if len(ids) != len(set(ids)):
        raise RegistryError("Service ids must be unique.")
    return services


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def probe(service: dict[str, Any]) -> dict[str, Any]:
    url = service["health_url"]
    result = {
        "id": service["id"],
        "name": service["name"],
        "repository": service["repository"],
        "role": service["role"],
        "configured": bool(url),
        "state": "not_configured" if not url else "unavailable",
        "http_status": None,
        "latency_ms": None,
    }
    if not url:
        return result
    started = time.monotonic()
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "HVA09-Local-Control-Plane/0.1"})
    # Ignore HTTP(S)_PROXY / ALL_PROXY environment settings: health probes must stay loopback-only.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            status = response.status
    except urllib.error.HTTPError as exc:
        status = exc.code
        exc.close()
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError):
        result["latency_ms"] = round((time.monotonic() - started) * 1000, 1)
        return result
    result["http_status"] = status
    result["latency_ms"] = round((time.monotonic() - started) * 1000, 1)
    result["state"] = "healthy" if 200 <= status < 300 else "unhealthy"
    return result


class Handler(BaseHTTPRequestHandler):
    server_version = "HVA09ControlPlane/0.1"

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value: dict[str, Any]) -> None:
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    @staticmethod
    def _valid_host_header(value: str) -> bool:
        try:
            parsed = urllib.parse.urlsplit("//" + value)
            return (
                parsed.hostname in HTTP_ALLOWED_HOSTS
                and parsed.port == PORT
                and parsed.username is None
                and parsed.password is None
                and not parsed.path
                and not parsed.query
                and not parsed.fragment
            )
        except ValueError:
            return False

    def do_GET(self) -> None:
        host_values = self.headers.get_all("Host", [])
        if len(host_values) != 1 or not self._valid_host_header(host_values[0]):
            self._json(403, {"error": "invalid_host"})
            return
        if self.path == "/":
            try:
                body = WEB.read_bytes()
            except OSError:
                self._send(500, b"Dashboard asset unavailable.", "text/plain; charset=utf-8")
                return
            self._send(200, body, "text/html; charset=utf-8")
            return
        if self.path == "/api/services":
            try:
                services = load_registry()
            except RegistryError as exc:
                self._json(500, {"error": str(exc)})
                return
            self._json(200, {"services": services})
            return
        if self.path == "/api/health":
            try:
                services = load_registry()
            except RegistryError as exc:
                self._json(500, {"error": str(exc)})
                return
            self._json(200, {"services": [probe(service) for service in services]})
            return
        self._json(404, {"error": "not_found"})

    def log_message(self, fmt: str, *args: Any) -> None:
        # Do not log request targets: they may contain sensitive query parameters.
        method = self.command or "REQUEST"
        print(f"[control-plane] {self.address_string()} {method}")


def main() -> None:
    load_registry()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Unified Developer Control Plane: http://{HOST}:{PORT}")
    print("Loopback only. No production targets or credentials are used.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping control plane.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
