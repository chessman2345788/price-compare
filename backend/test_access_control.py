import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest

import requests

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start_server(env_overrides: dict):
    port = _free_port()
    env = os.environ.copy()
    env.update(env_overrides)
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=BACKEND_DIR,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    session = requests.Session()
    session.trust_env = False
    base_url = f"http://127.0.0.1:{port}"

    for _ in range(30):
        try:
            r = session.get(f"{base_url}/", timeout=1)
            if r.status_code == 200:
                return proc, session, base_url
        except requests.RequestException:
            pass
        time.sleep(0.3)

    proc.terminate()
    proc.wait(timeout=5)
    raise RuntimeError("Test uvicorn server failed to start.")


class AccessControlRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.TemporaryDirectory()
        db_path = os.path.join(cls.tmpdir.name, "test_auth.db").replace("\\", "/")
        cls.admin_key = "test-secret-admin-key"
        cls.allowed_origin = "https://app.example.com"
        cls.proc, cls.client, cls.base_url = _start_server({
            "DATABASE_URL": f"sqlite:///{db_path}",
            "ADMIN_API_KEY": cls.admin_key,
            "FRONTEND_URL": cls.allowed_origin,
        })

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=5)
        cls.tmpdir.cleanup()

    def test_refresh_requires_authentication(self):
        before = self.client.get(f"{self.base_url}/api/products?q=milk", timeout=5).json()
        res = self.client.post(f"{self.base_url}/api/refresh", timeout=5)
        self.assertEqual(res.status_code, 401)
        after = self.client.get(f"{self.base_url}/api/products?q=milk", timeout=5).json()
        self.assertEqual(before["products"][0]["prices"], after["products"][0]["prices"])

    def test_refresh_rejects_invalid_credentials(self):
        res_bearer = self.client.post(
            f"{self.base_url}/api/refresh",
            headers={"Authorization": "Bearer wrong-key"},
            timeout=5,
        )
        self.assertEqual(res_bearer.status_code, 401)

        res_header = self.client.post(
            f"{self.base_url}/api/refresh",
            headers={"X-Admin-Key": "wrong-key"},
            timeout=5,
        )
        self.assertEqual(res_header.status_code, 401)

    def test_refresh_allows_valid_admin_credentials(self):
        res_bearer = self.client.post(
            f"{self.base_url}/api/refresh",
            headers={"Authorization": f"Bearer {self.admin_key}"},
            timeout=5,
        )
        self.assertEqual(res_bearer.status_code, 200)
        self.assertEqual(res_bearer.json()["updated"], 30)

        res_header = self.client.post(
            f"{self.base_url}/api/refresh",
            headers={"X-Admin-Key": self.admin_key},
            timeout=5,
        )
        self.assertEqual(res_header.status_code, 200)
        self.assertEqual(res_header.json()["updated"], 30)

    def test_deny_by_default_blocks_unlisted_and_admin_paths(self):
        for method, path in [
            ("GET", "/api/admin"),
            ("POST", "/api/products"),
            ("DELETE", "/api/products/1"),
            ("GET", "/docs"),
            ("GET", "/openapi.json"),
        ]:
            res = self.client.request(method, f"{self.base_url}{path}", timeout=5)
            self.assertEqual(res.status_code, 401, f"{method} {path} should deny unauthenticated access")

    def test_public_read_and_search_routes_remain_accessible(self):
        self.assertEqual(self.client.get(f"{self.base_url}/", timeout=5).status_code, 200)
        health = self.client.get(f"{self.base_url}/health", timeout=5)
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json(), {"status": "ok"})
        self.assertEqual(self.client.get(f"{self.base_url}/api/products", timeout=5).status_code, 200)
        self.assertEqual(
            self.client.post(f"{self.base_url}/api/ai-search", json={"query": "milk"}, timeout=5).status_code,
            200,
        )

    def test_cors_allows_configured_origin_and_denies_others(self):
        ok_res = self.client.get(
            f"{self.base_url}/api/products",
            headers={"Origin": self.allowed_origin},
            timeout=5,
        )
        self.assertEqual(ok_res.headers.get("access-control-allow-origin"), self.allowed_origin)

        evil_res = self.client.get(
            f"{self.base_url}/api/products",
            headers={"Origin": "https://evil.example.com"},
            timeout=5,
        )
        self.assertIsNone(evil_res.headers.get("access-control-allow-origin"))


class FailClosedConfigTests(unittest.TestCase):
    def test_unconfigured_admin_key_and_cors_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test_fail_closed.db").replace("\\", "/")
            proc, client, base_url = _start_server({
                "DATABASE_URL": f"sqlite:///{db_path}",
                "ADMIN_API_KEY": "",
                "FRONTEND_URL": "",
            })
            try:
                res = client.post(
                    f"{base_url}/api/refresh",
                    headers={"Authorization": "Bearer any-token"},
                    timeout=5,
                )
                self.assertEqual(res.status_code, 403)

                cors_res = client.get(
                    f"{base_url}/api/products",
                    headers={"Origin": "https://any-site.example.com"},
                    timeout=5,
                )
                self.assertIsNone(cors_res.headers.get("access-control-allow-origin"))
            finally:
                proc.terminate()
                proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
