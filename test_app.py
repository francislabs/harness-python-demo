import json
import threading
import unittest
import urllib.error
import urllib.request

from app import create_server


class AppServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server(host="127.0.0.1", port=0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def _get(self, path: str):
        url = f"http://127.0.0.1:{self.port}{path}"
        with urllib.request.urlopen(url, timeout=5) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8")

    def test_healthz(self) -> None:
        status, content_type, body = self._get("/healthz")
        self.assertEqual(status, 200)
        self.assertIn("application/json", content_type)
        self.assertEqual(json.loads(body), {"status": "healthy"})

    def test_api_info(self) -> None:
        status, _, body = self._get("/api/info")
        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertEqual(payload["service"], "harness-python-demo")
        self.assertEqual(payload["status"], "ok")

    def test_index_page(self) -> None:
        status, content_type, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", content_type)
        self.assertIn("harness-python-demo", body)

    def test_not_found(self) -> None:
        url = f"http://127.0.0.1:{self.port}/missing"
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(url, timeout=5)
        try:
            self.assertEqual(ctx.exception.code, 404)
        finally:
            ctx.exception.close()


if __name__ == "__main__":
    unittest.main()
