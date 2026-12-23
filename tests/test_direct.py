import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from silverledger import direct
from silverledger.db import Database
from silverledger.direct import (
    GACHA_SIGN_SECRET,
    OFFICIAL_POOLS,
    DirectGachaClient,
    HeSdkSession,
    HttpResponse,
    PoolCredential,
    _merge_record_rows,
    capture_direct,
)
from silverledger.direct_crypto import aes_gcm_decrypt, aes_gcm_encrypt, derive_ticket_key, p256_generate_keypair
from silverledger.gacha import LIST_PATH, GachaError, Snapshot, account_key_for
from silverledger.service import LedgerService


POOL_LABELS = {pool_id: label for pool_id, label, _description in OFFICIAL_POOLS}


def make_session(**overrides):
    values = {
        "data_dir": Path("D:/SilverPalace/Saved/HeSDKGlobal/Data"),
        "game_root": Path("D:/SilverPalace"),
        "source_label": "测试安装",
        "is_global": True,
        "role_id": "12345",
        "server_id": "99",
        "user_id": "user 1",
        "channel_name": "google",
        "channel_token": "channel-token",
        "hei_token": "hei-token",
        "udid": "device-1",
        "install_key": "install-key",
        "bundle_id": "com.example.silverpalace",
        "notify_id": "official_asia",
        "version": "1.0.1.0",
        "hotfix_version": "1.0.1.1",
        "region": "asia",
        "gacha_host": "pd-release-asia-gacha.silverpalacegame.com",
        "lang": "c_zhtw",
        "score": 100,
    }
    values.update(overrides)
    return HeSdkSession(**values)


def record(pool_id, number, date, level):
    # 官方列表实际不返回单条记录 ID；测试数据也必须保持这个形状。
    return {
        "item_name": f"测试物品{pool_id}-{number}",
        "item_type_name": "角色",
        "pool_type_name": POOL_LABELS[pool_id],
        "date": date,
        "level": level,
    }


class FakeDirectTransport:
    """在内存里模拟 SDK 加密交换、记录页与分页列表，不访问网络。"""

    def __init__(self, server_private, *, rate_limit_once=False):
        self.server_private = server_private
        self.rate_limit_once = rate_limit_once
        self.rate_limited = False
        self.calls = []
        self.ticket_counter = 0
        self.tickets = set()
        self.redirects = []
        self.pages = {
            "2001": [
                [
                    record("2001", 1, "2026-05-03 12:00:00", 4),
                    record("2001", 2, "2026-05-01 12:00:00", 3),
                ],
                [record("2001", 3, "2026-05-04 12:00:00", 4)],
            ],
            "3001": [[record("3001", 1, "2026-05-02 12:00:00", 4)]],
            "1001": [[record("1001", 1, "2026-05-05 12:00:00", 3)]],
            "1002": [[record("1002", 1, "2026-05-06 12:00:00", 0)]],
            "4001": [[record("4001", 1, "2026-05-07 12:00:00", 4)]],
        }

    def request(self, method, url, *, headers=None, data=None, timeout=15.0, allowed_hosts=None):
        headers = headers or {}
        parts = urlsplit(url)
        self.calls.append(
            {"method": method, "url": url, "headers": dict(headers), "data": data, "timeout": timeout}
        )
        if parts.path == "/v3/api/v3/passport/authorize":
            self._assert_sdk_request(method, parts, headers, data, allowed_hosts)
            return self._sdk_response(url, headers, data)
        if parts.path == "/gacha/redirect":
            return self._redirect_response(url, parts, method, allowed_hosts)
        if parts.path == LIST_PATH:
            return self._list_response(url, parts, headers, method, allowed_hosts)
        raise AssertionError(f"unexpected request: {method} {url}")

    def _assert_sdk_request(self, method, parts, headers, data, allowed_hosts):
        assert method == "POST"
        assert parts.hostname == "login.elementagames.com"
        assert "login.elementagames.com" in allowed_hosts
        for name in ("Lys-Client-Pub", "Lys-TraceId", "Lys-SessionId", "Lys-DcAppId", "sdk-udid"):
            assert headers.get(name), name
        assert headers["Lys-Service"] == "app"
        assert headers["sdk-appid"] == "silver"
        assert headers["sdk-platform"] == "windows"
        assert headers["lys-request-base64encoded"] == "true"
        assert data is not None

    def _sdk_response(self, url, headers, data):
        client_spki = headers["Lys-Client-Pub"]
        sym_key = derive_ticket_key(self.server_private, client_spki)
        blob = base64.b64decode(data, validate=True)
        request_doc = json.loads(aes_gcm_decrypt(sym_key, blob[:12], blob[12:]).decode("utf-8"))
        assert request_doc == {
            "channelToken": "channel-token",
            "heiToken": "hei-token",
            "udid": "device-1",
            "channelName": "google",
        }
        self.ticket_counter += 1
        ticket = f"ticket-{self.ticket_counter}"
        self.tickets.add(ticket)
        sealed = aes_gcm_encrypt(
            sym_key, bytes(range(12)), json.dumps({"ticket": ticket}, separators=(",", ":")).encode("utf-8")
        )
        body = json.dumps({"code": 0, "data": base64.b64encode(bytes(range(12)) + sealed).decode("ascii")})
        return HttpResponse(200, body.encode("utf-8"), url, {"Content-Type": "application/json"})

    def _redirect_response(self, url, parts, method, allowed_hosts):
        assert method == "GET"
        query = parse_qs(parts.query, keep_blank_values=True)
        pool_id = query["pool_id"][0]
        assert query["ticket"][0] in self.tickets
        assert parts.hostname in allowed_hosts
        self.redirects.append(pool_id)
        html = (
            "<html><body>记录页<script>"
            f"window.GACHA_ACCESS_TOKEN = 'access-{pool_id}'; "
            "window.GACHA_LIST_URL = '/server/index.php/gacha/get_list';"
            "</script></body></html>"
        )
        return HttpResponse(200, html.encode("utf-8"), url, {"Content-Type": "text/html"})

    def _list_response(self, url, parts, headers, method, allowed_hosts):
        assert method == "GET"
        if self.rate_limit_once and not self.rate_limited:
            self.rate_limited = True
            return HttpResponse(429, b"{}", url, {"Retry-After": "2"})
        assert parts.hostname in allowed_hosts
        token = headers.get("Authorization", "")
        assert token.startswith("Bearer access-")
        pool_id = token.removeprefix("Bearer access-")
        page = int(parse_qs(parts.query)["page"][0])
        cursor = parse_qs(parts.query, keep_blank_values=True).get("cursor", [""])[0]
        pages = self.pages[pool_id]
        if page == 1:
            assert cursor == ""
        else:
            assert cursor == f"cursor-{pool_id}-{page}"
        # 与官方桌面端接口一致：第 2 页起 total_page 会变成 1，但后面仍可能有页；
        # 真正可靠的下一页依据只有 next_cursor。
        data = {"total_page": len(pages) if page == 1 else 1, "log_data": pages[page - 1]}
        if page < len(pages):
            data["next_cursor"] = f"cursor-{pool_id}-{page + 1}"
        body = json.dumps({"code": 0, "data": data}, ensure_ascii=False).encode("utf-8")
        return HttpResponse(200, body, url, {"Content-Type": "application/json"})


class RedirectUrlTests(unittest.TestCase):
    def test_preserves_official_field_order_and_signature(self):
        client = DirectGachaClient(make_session(), transport=object())
        url = client.build_redirect_url("2001", "one-time-ticket", timestamp=1700000000, time_offset=28800)
        parts = urlsplit(url)
        self.assertEqual(parts.scheme, "https")
        self.assertEqual(parts.hostname, "pd-release-asia-gacha.silverpalacegame.com")
        self.assertEqual(parts.path, "/gacha/redirect")
        raw_query, signature = parts.query.rsplit("&sign=", 1)
        self.assertEqual(
            [chunk.split("=", 1)[0] for chunk in raw_query.split("&")],
            ["inapp", "lang", "packtype", "pool_id", "region", "role_id", "ticket",
             "timeoffset", "timestamp", "udid", "user_id", "world_id"],
        )
        values = parse_qs(raw_query)
        self.assertEqual(values["user_id"], ["user 1"])
        self.assertEqual(values["timestamp"], ["1700000000"])
        self.assertEqual(values["timeoffset"], ["28800"])
        self.assertEqual(signature, hashlib.md5((raw_query + GACHA_SIGN_SECRET).encode("utf-8")).hexdigest())


class DirectCaptureTests(unittest.TestCase):
    def client(self, transport, server_spki):
        self.sleeps = []
        return DirectGachaClient(
            make_session(),
            transport=transport,
            server_pub_spki=server_spki,
            sleep=self.sleeps.append,
            now_ms=lambda: 1700000000000,
        )

    def test_full_capture_uses_new_ticket_per_pool_and_merges_five_pools(self):
        server_private, server_spki = p256_generate_keypair()
        transport = FakeDirectTransport(server_private)
        snapshot = self.client(transport, server_spki).capture()

        self.assertEqual(transport.ticket_counter, 5)
        self.assertEqual(transport.redirects, ["2001", "3001", "1001", "1002", "4001"])
        list_calls = [call for call in transport.calls if urlsplit(call["url"]).path == LIST_PATH]
        self.assertEqual(len(list_calls), 6)
        self.assertTrue(all("t=1700000000000" in call["url"] for call in list_calls))
        self.assertEqual(self.sleeps, [0.4] * 6)
        self.assertEqual(snapshot.pages, 6)
        self.assertEqual(snapshot.total_pages, 6)
        self.assertEqual(len(snapshot.rows), 7)
        self.assertEqual([row["occurred_at"] for row in snapshot.rows], sorted(row["occurred_at"] for row in snapshot.rows))
        self.assertEqual(
            {row["pool_type"] for row in snapshot.rows},
            {"限时剧目", "限时独白", "固定剧目", "固定独白", "首演剧目"},
        )
        self.assertEqual(snapshot.account_key, account_key_for(make_session().gacha_host, "99", "12345"))
        self.assertEqual(len(snapshot.rows[0]), 5)

    def test_rate_limit_uses_retry_after_then_succeeds(self):
        server_private, server_spki = p256_generate_keypair()
        transport = FakeDirectTransport(server_private, rate_limit_once=True)
        snapshot = self.client(transport, server_spki).capture()
        self.assertEqual(len(snapshot.rows), 7)
        self.assertEqual(self.sleeps[:3], [0.4, 2.0, 0.4])
        self.assertTrue(transport.rate_limited)

    def test_capture_keeps_repeated_no_id_rows_with_identical_display_fields(self):
        server_private, server_spki = p256_generate_keypair()
        transport = FakeDirectTransport(server_private)
        repeated = record("1002", 1, "2026-05-06 12:00:00", 0)
        transport.pages["1002"] = [[dict(repeated), dict(repeated), dict(repeated)]]
        snapshot = self.client(transport, server_spki).capture()
        rows = [row for row in snapshot.rows if row["pool_type"] == "固定独白"]
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(snapshot.rows), 9)

    def test_capture_reverses_newest_first_feed_to_restore_same_second_order(self):
        server_private, server_spki = p256_generate_keypair()
        transport = FakeDirectTransport(server_private)
        transport.pages["1002"] = [[
            record("1002", 3, "2026-05-06 12:00:00", 0),
            record("1002", 2, "2026-05-06 12:00:00", 0),
            record("1002", 1, "2026-05-06 12:00:00", 4),
        ]]
        snapshot = self.client(transport, server_spki).capture()
        rows = [row for row in snapshot.rows if row["pool_type"] == "固定独白"]
        self.assertEqual(
            [row["item_name"] for row in rows],
            ["测试物品1002-1", "测试物品1002-2", "测试物品1002-3"],
        )

    def test_merge_deduplicates_only_by_official_id_never_by_fields(self):
        first = {"item_name": "甲", "item_type": "角色", "pool_type": "限時劇目",
                 "occurred_at": "2026-05-02 10:00:00", "level": 4}
        second = {"item_name": "乙", "item_type": "角色", "pool_type": "固定劇目",
                  "occurred_at": "2026-05-01 10:00:00", "level": 3}
        merged = _merge_record_rows([(first, {"id": 11}), (dict(first), {"id": "11"}), (second, {})])
        self.assertEqual([row["item_name"] for row in merged], ["乙", "甲"])
        self.assertEqual(merged[1]["pool_type"], "限时剧目")
        duplicate_without_id = dict(second, item_name="乙")
        kept = _merge_record_rows([(second, {}), (duplicate_without_id, {})])
        self.assertEqual(len(kept), 2)

    def credential(self):
        return PoolCredential(
            pool_id="2001",
            origin="https://pd-release-asia-gacha.silverpalacegame.com",
            list_url="https://pd-release-asia-gacha.silverpalacegame.com/server/index.php/gacha/get_list",
            token="access-token",
        )

    def payload(self, rows, *, total_page=9, next_cursor=None):
        data = {"total_page": total_page, "log_data": rows}
        if next_cursor is not None:
            data["next_cursor"] = next_cursor
        return {"code": 0, "data": data}

    def test_missing_next_cursor_ends_pool_even_if_total_page_claims_more(self):
        client = DirectGachaClient(make_session(), transport=object())
        first = record("2001", 1, "2026-05-03 12:00:00", 4)
        with patch.object(client, "_fetch_page_with_retry", return_value=self.payload([first])) as fetch:
            records, pages = client.fetch_pool("2001", "限時劇目", self.credential())
        self.assertEqual(pages, 1)
        self.assertEqual(len(records), 1)
        self.assertEqual(fetch.call_count, 1)

    def test_later_page_total_page_one_still_follows_cursor(self):
        client = DirectGachaClient(make_session(), transport=object())
        first = record("2001", 1, "2026-05-03 12:00:00", 4)
        second = record("2001", 2, "2026-05-04 12:00:00", 3)
        payloads = [
            self.payload([first], total_page=9, next_cursor="cursor-2"),
            self.payload([second], total_page=1),
        ]
        with patch.object(client, "_fetch_page_with_retry", side_effect=payloads) as fetch:
            records, pages = client.fetch_pool("2001", "限時劇目", self.credential())
        self.assertEqual(pages, 2)
        self.assertEqual([row["item_name"] for row, _ in records], ["测试物品2001-1", "测试物品2001-2"])
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(fetch.call_args_list[1].args[2:4], (2, "cursor-2"))

    def test_repeated_cursor_is_rejected_instead_of_returning_partial_records(self):
        client = DirectGachaClient(make_session(), transport=object())
        first = record("2001", 1, "2026-05-03 12:00:00", 4)
        second = record("2001", 2, "2026-05-04 12:00:00", 3)
        payloads = [
            self.payload([first], next_cursor="cursor-repeat"),
            self.payload([second], next_cursor="cursor-repeat"),
            self.payload([]),
        ]
        with patch.object(client, "_fetch_page_with_retry", side_effect=payloads) as fetch:
            with self.assertRaises(GachaError) as caught:
                client.fetch_pool("2001", "限時劇目", self.credential())
        self.assertEqual(caught.exception.code, "bad_response")
        self.assertEqual(fetch.call_count, 2)

    def test_page_limit_with_a_remaining_cursor_is_an_error(self):
        client = DirectGachaClient(make_session(), transport=object(), max_pages=1)
        first = record("2001", 1, "2026-05-03 12:00:00", 4)
        with patch.object(
            client, "_fetch_page_with_retry", return_value=self.payload([first], next_cursor="cursor-2")
        ):
            with self.assertRaises(GachaError) as caught:
                client.fetch_pool("2001", "限時劇目", self.credential())
        self.assertEqual(caught.exception.code, "bad_response")
        self.assertIn("1 页上限", caught.exception.message)

    def test_empty_log_data_ends_pool_cleanly(self):
        client = DirectGachaClient(make_session(), transport=object())
        with patch.object(client, "_fetch_page_with_retry", return_value=self.payload([])):
            records, pages = client.fetch_pool("2001", "限時劇目", self.credential())
        self.assertEqual((records, pages), ([], 1))

    def test_rate_limit_error_does_not_look_like_a_ticket_error(self):
        # 直接验证限流响应的分类，而不是把官方 429 误判成需要刷新登录。
        response = HttpResponse(429, b"{}", "https://example.invalid", {"Retry-After": "2"})
        server_private, server_spki = p256_generate_keypair()
        transport = FakeDirectTransport(server_private)
        client = self.client(transport, server_spki)
        with patch.object(transport, "request", return_value=response):
            with self.assertRaises(GachaError) as caught:
                client._fetch_page_with_retry("https://example.invalid/server/index.php/gacha/get_list",
                                               "限時劇目", 1, "", "token")
        self.assertEqual(caught.exception.code, "network_busy")
        self.assertEqual(self.sleeps, [0.4, 2.0] * 6 + [0.4])


class CaptureDirectFallbackTests(unittest.TestCase):
    def test_non_windows_and_missing_cache_are_reported_without_network(self):
        with patch.object(direct, "IS_WINDOWS", False), self.assertRaises(GachaError) as caught:
            capture_direct()
        self.assertEqual(caught.exception.code, "direct_unsupported")
        with patch.object(direct, "IS_WINDOWS", True), patch.object(direct, "discover_sessions", return_value=[]):
            with self.assertRaises(GachaError) as caught:
                capture_direct()
        self.assertEqual(caught.exception.code, "direct_no_session")

    def test_tries_next_cache_only_after_expired_login(self):
        sessions = [make_session(score=2), make_session(score=1)]
        wanted = Snapshot(rows=[{"item_name": "甲", "item_type": "角色", "pool_type": "限时剧目",
                                 "occurred_at": "2026-05-01 00:00:00", "level": 3}], pages=1, total_pages=1,
                          account_key="abcdef123456")
        attempts = []

        class DummyClient:
            def __init__(self, session):
                self.session = session

            def capture(self):
                attempts.append(self.session.score)
                if len(attempts) == 1:
                    raise GachaError("direct_login_expired", "已失效", "请重新登录")
                return wanted

        with patch.object(direct, "IS_WINDOWS", True), patch.object(direct, "discover_sessions", return_value=sessions), patch.object(direct, "DirectGachaClient", DummyClient):
            self.assertIs(capture_direct(), wanted)
        self.assertEqual(attempts, [2, 1])


class DirectServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Database(Path(self.temp.name) / "ledger.sqlite3")
        self.rows = [
            {"item_name": "甲", "item_type": "角色", "pool_type": "限时剧目",
             "occurred_at": "2026-05-01 00:00:00", "level": 3},
            {"item_name": "乙", "item_type": "角色", "pool_type": "限时剧目",
             "occurred_at": "2026-05-02 00:00:00", "level": 4},
        ]
        self.snapshot = Snapshot(rows=self.rows, pages=2, total_pages=2, account_key="abcdef123456")

    def service(self, importer=None):
        return LedgerService(
            self.db,
            cache_locator=lambda _: None,
            direct_status_reader=lambda: {"supported": True, "ready": True, "count": 1, "message": "已找到"},
            direct_importer=importer or (lambda: self.snapshot),
        )

    def test_bootstrap_exposes_direct_only_for_desktop(self):
        service = self.service()
        self.assertEqual(service.bootstrap()["direct"]["count"], 1)
        self.assertIsNone(service.bootstrap(include_cache=False)["direct"])
        self.assertIsNotNone(service.bootstrap()["cache"])

    def test_import_direct_replaces_and_failed_import_keeps_previous_rows(self):
        service = self.service()
        result = service.import_direct()
        self.assertEqual(result["source"], "direct")
        self.assertEqual(result["pull_count"], 2)
        self.assertEqual(self.db.get_rows("abcdef123456"), [{**row, "seq": index} for index, row in enumerate(self.rows, 1)])

        def fail():
            raise GachaError("network_error", "网络失败", "未写入")

        service.direct_importer = fail
        with self.assertRaises(GachaError):
            service.import_direct()
        self.assertEqual(len(self.db.get_rows("abcdef123456")), 2)


if __name__ == "__main__":
    unittest.main()
