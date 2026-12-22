import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import control_plane as cp


class RegistryTests(unittest.TestCase):
    def test_default_registry_has_active_components_without_probing(self):
        services = cp.load_registry()
        self.assertEqual(
            {item["id"] for item in services},
            {"ai-chat-app", "a-core", "ai-evaluation", "containment-lab"},
        )
        self.assertTrue(all(item["health_url"] is None for item in services))

    def test_rejects_non_loopback_target(self):
        service = {
            "id": "unsafe",
            "name": "Unsafe",
            "health_url": "https://example.com/health",
        }
        with self.assertRaises(cp.RegistryError):
            cp.validate_service(service)

    def test_rejects_credentials_queries_and_fragments(self):
        for url in (
            "http://user:pass@127.0.0.1:8000/health",
            "http://127.0.0.1:8000/health?token=secret",
            "http://127.0.0.1:8000/health#fragment",
        ):
            with self.subTest(url=url):
                with self.assertRaises(cp.RegistryError):
                    cp.validate_service({"id": "bad", "name": "Bad", "health_url": url})

    def test_rejects_malformed_url_authority_and_port(self):
        for url in (
            "http://[::1/health",
            "http://[not-ipv6]/health",
            "http://localhost:99999/health",
        ):
            with self.subTest(url=url):
                with self.assertRaises(cp.RegistryError):
                    cp.validate_service({"id": "bad-url", "name": "Bad URL", "health_url": url})

    def test_rejects_duplicate_ids(self):
        data = {"services": [
            {"id": "same", "name": "One", "health_url": None},
            {"id": "same", "name": "Two", "health_url": None},
        ]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "services.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(cp.RegistryError):
                cp.load_registry(path)

    def test_unconfigured_service_is_not_probed(self):
        result = cp.probe({"id": "demo", "name": "Demo", "repository": "", "role": "", "health_url": None})
        self.assertEqual(result["state"], "not_configured")
        self.assertIsNone(result["http_status"])

    def test_request_logging_does_not_include_query_string(self):
        handler = object.__new__(cp.Handler)
        handler.client_address = ("127.0.0.1", 12345)
        handler.command = "GET"
        with patch("builtins.print") as output:
            handler.log_message("%s", "GET /?token=secret HTTP/1.1")
        logged = " ".join(str(arg) for call in output.call_args_list for arg in call.args)
        self.assertNotIn("token=secret", logged)
        self.assertIn("GET", logged)

    def test_probe_disables_environment_proxy_handler(self):
        class Response:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        service = {
            "id": "demo",
            "name": "Demo",
            "repository": "",
            "role": "",
            "health_url": "http://127.0.0.1:8765/health",
        }
        with patch.object(cp.urllib.request, "build_opener") as build_opener:
            build_opener.return_value.open.return_value = Response()
            result = cp.probe(service)

        handlers = build_opener.call_args.args
        self.assertIsInstance(handlers[0], cp.urllib.request.ProxyHandler)
        self.assertEqual(handlers[0].proxies, {})
        self.assertIsInstance(handlers[1], cp.NoRedirect)
        self.assertEqual(result["state"], "healthy")

    def test_host_header_accepts_only_loopback_host_and_expected_port(self):
        for value in ("127.0.0.1:8765", "localhost:8765"):
            with self.subTest(value=value):
                self.assertTrue(cp.Handler._valid_host_header(value))

        for value in (
            "attacker.example:8765",
            "127.0.0.1:80",
            "127.0.0.1",
            "user@127.0.0.1:8765",
            "127.0.0.1:8765.evil.example",
            "[::1]:8765",
            "127.0.0.1:99999",
        ):
            with self.subTest(value=value):
                self.assertFalse(cp.Handler._valid_host_header(value))

    def test_redirect_response_is_not_healthy(self):
        class Response:
            status = 302

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        service = {
            "id": "demo",
            "name": "Demo",
            "repository": "",
            "role": "",
            "health_url": "http://127.0.0.1:8765/health",
        }
        with patch.object(cp.urllib.request, "build_opener") as build_opener:
            build_opener.return_value.open.return_value = Response()
            result = cp.probe(service)
        self.assertEqual(result["http_status"], 302)
        self.assertEqual(result["state"], "unhealthy")


if __name__ == "__main__":
    unittest.main()
