import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from urllib.parse import urlsplit

from silverledger.db import Database
from silverledger.embedded import build_mobile_server, start_mobile_server, stop_mobile_server
from silverledger.server import MOBILE_COOKIE, make_server
from silverledger.service import LedgerService


class EmbeddedServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.server = build_mobile_server(self.temp.name)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self._stop_direct_server)
        self.port = self.server.server_address[1]
        self.entry = self.server.mobile_entry_url("127.0.0.1")
        self.cookie = f"{MOBILE_COOKIE}={self.server.mobile_session()}"
        self.origin = f"http://127.0.0.1:{self.port}"

    def _stop_direct_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def request(self, method, path, *, body=None, headers=None, cookie=True):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        request_headers = dict(headers or {})
        if cookie:
            request_headers["Cookie"] = self.cookie
        if body is not None and isinstance(body, dict):
            body = json.dumps(body)
            request_headers.setdefault("Content-Type", "application/json")
        connection.request(method, path, body=body, headers=request_headers)
        response = connection.getresponse()
        data = response.read()
        result = response.status, dict(response.getheaders()), data
        connection.close()
        return result

    def test_loopback_entry_uses_unguessable_path_and_cookie_session(self):
        parts = urlsplit(self.entry)
        self.assertEqual(parts.hostname, "127.0.0.1")
        self.assertEqual(parts.port, self.port)
        self.assertTrue(parts.path.startswith("/m/"))
        self.assertGreater(len(parts.path[3:]), 30)

        status, headers, _ = self.request("GET", parts.path, cookie=False)
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], "/m")
        cookie_header = headers["Set-Cookie"]
        self.assertIn(f"{MOBILE_COOKIE}=", cookie_header)
        self.assertIn("HttpOnly", cookie_header)
        self.assertIn("SameSite=Strict", cookie_header)

    def test_loopback_without_session_is_not_granted_desktop_access(self):
        status, _, body = self.request("GET", "/api/bootstrap", cookie=False)
        self.assertEqual(status, 401)
        payload = json.loads(body)
        self.assertEqual(payload["error"]["code"], "mobile_auth_required")
        self.assertIn("本机访问凭证", payload["error"]["message"])

        status, _, body = self.request("GET", "/", cookie=False)
        self.assertEqual(status, 401)
        self.assertIn("本机访问凭证已失效", body.decode("utf-8"))
        self.assertNotIn("电脑", body.decode("utf-8"))

    def test_wrong_entry_token_is_rejected_with_embedded_error_page(self):
        status, _, body = self.request("GET", "/m/not-the-entry-token", cookie=False)
        self.assertEqual(status, 404)
        self.assertIn("本机访问凭证无效", body.decode("utf-8"))

    def test_session_can_bootstrap_view_history_and_export(self):
        rows = [
            {"item_name": "甲", "item_type": "角色", "pool_type": "限时剧目", "occurred_at": "2026-06-01 10:00:00", "level": 0},
            {"item_name": "乙", "item_type": "角色", "pool_type": "限时剧目", "occurred_at": "2026-06-01 10:01:00", "level": 4},
        ]
        Database(self.temp.name + "/ledger.sqlite3").replace_account(
            account_key="acc-1", label="测试账簿", kind="official", source="file-test", rows=rows
        )

        status, _, body = self.request("GET", "/api/bootstrap")
        self.assertEqual(status, 200)
        bootstrap = json.loads(body)
        self.assertTrue(bootstrap["ok"])
        self.assertEqual(bootstrap["selected_account"]["account_key"], "acc-1")
        self.assertEqual(bootstrap["analytics"]["summary"]["total_pulls"], 2)

        status, _, body = self.request("GET", "/api/records?account=acc-1&scope=all")
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(body)["items"]), 2)

        status, headers, body = self.request("GET", "/api/export?account=acc-1&format=csv")
        self.assertEqual(status, 200)
        self.assertIn("text/csv", headers["Content-Type"])
        self.assertIn("attachment", headers["Content-Disposition"])
        self.assertIn("甲", body.decode("utf-8"))

    def test_embedded_session_cannot_use_desktop_or_unlisted_writes(self):
        for path in ("/api/mobile/access", "/api/clipboard/status", "/api/settings"):
            status, _, _ = self.request("GET", path)
            self.assertEqual(status, 403, path)

        status, _, body = self.request(
            "POST", "/api/account/delete", body={"account_key": "acc-1"}, headers={"Origin": self.origin}
        )
        self.assertEqual(status, 403, body)
        self.assertEqual(json.loads(body)["error"]["code"], "desktop_only")

        # 模拟同一浏览器之外的页面向本机端口发 POST：有会话也必须拒绝缺失的 Origin。
        status, _, body = self.request("POST", "/api/import/file", body={"filename": "x.json", "content": "{}"})
        self.assertEqual(status, 403)
        self.assertEqual(json.loads(body)["error"]["code"], "forbidden_origin")

    def test_embedded_mode_cannot_listen_on_lan(self):
        service = LedgerService(Database(self.temp.name + "/other.sqlite3"))
        with self.assertRaises(ValueError):
            make_server(service, host="0.0.0.0", port=0, embedded_mobile=True)


class EmbeddedSingletonTests(unittest.TestCase):
    def tearDown(self):
        stop_mobile_server()

    def test_same_process_reuses_server_and_new_session_replaces_old_one(self):
        with tempfile.TemporaryDirectory() as directory:
            first = start_mobile_server(directory)
            again = start_mobile_server(directory)
            self.assertEqual(first, again)
            self.assertEqual(first["url"], self.server_url(first))

            connection = HTTPConnection("127.0.0.1", first["port"], timeout=5)
            connection.request("GET", "/api/health", headers={"Cookie": first["cookie"]})
            self.assertEqual(connection.getresponse().status, 200)
            connection.close()

            stop_mobile_server()
            rotated = start_mobile_server(directory)
            self.assertNotEqual(rotated["cookie"], first["cookie"])
            self.assertNotEqual(rotated["url"], first["url"])
            connection = HTTPConnection("127.0.0.1", rotated["port"], timeout=5)
            connection.request("GET", "/api/health", headers={"Cookie": first["cookie"]})
            self.assertEqual(connection.getresponse().status, 401)
            connection.close()

    @staticmethod
    def server_url(info):
        path = urlsplit(info["url"]).path
        return f"http://127.0.0.1:{info['port']}{path}"


if __name__ == "__main__":
    unittest.main()
