import json
import tempfile
import unittest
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

    def test_rejects_credentials_and_fragments(self):
        for url in (
            "http://user:pass@127.0.0.1:8000/health",
            "http://127.0.0.1:8000/health#fragment",
        ):
            with self.subTest(url=url):
                with self.assertRaises(cp.RegistryError):
                    cp.validate_service({"id": "bad", "name": "Bad", "health_url": url})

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


if __name__ == "__main__":
    unittest.main()
