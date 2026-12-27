import hashlib
import json
import tempfile
import time
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from silverledger.gacha import (
    LIST_PATH,
    OFFICIAL_HOST,
    GachaClient,
    GachaError,
    Snapshot,
    account_key_from_link,
    normalize_official_link_input,
    official_link_timestamp,
    parse_list_payload,
    parse_record_page,
    validate_official_link,
)
from silverledger.db import Database
from silverledger.service import LedgerService


def official_link():
    return f"https://{OFFICIAL_HOST}/gacha/redirect?role_id=12345&world_id=99&sign=abc"


class OfficialLinkTests(unittest.TestCase):
    def test_accepts_only_the_official_redirect(self):
        self.assertEqual(validate_official_link(official_link()), official_link())
        rejected = [
            f"http://{OFFICIAL_HOST}/gacha/redirect?role_id=1&world_id=1",
            f"https://{OFFICIAL_HOST}:443/gacha/redirect?role_id=1&world_id=1",
            f"https://user@{OFFICIAL_HOST}/gacha/redirect?role_id=1&world_id=1",
            f"https://{OFFICIAL_HOST}/api/other?role_id=1&world_id=1",
            f"https://{OFFICIAL_HOST}.example.com/gacha/redirect?role_id=1&world_id=1",
            f"https://{OFFICIAL_HOST}/gacha/redirect?role_id=1",
            f"https://{OFFICIAL_HOST}/gacha/redirect?role_id=1&world_id=1\n&sign=abc",
            "javascript:alert(1)",
            "",
            None,
        ]
        for link in rejected:
            with self.subTest(link=link), self.assertRaises(GachaError) as caught:
                validate_official_link(link)
            self.assertEqual(caught.exception.code, "unsupported_link")

    def test_account_key_is_stable_and_contains_no_raw_ids(self):
        first = account_key_from_link(official_link())
        self.assertEqual(first, account_key_from_link(official_link().replace("&sign=abc", "")))
        self.assertEqual(len(first), 12)
        self.assertNotIn("12345", first)
        self.assertNotIn("99", first)
        other = account_key_from_link(official_link().replace("world_id=99", "world_id=100"))
        self.assertNotEqual(first, other)
        expected = hashlib.sha256(f"silver-ledger/account/v1|{OFFICIAL_HOST}|99|12345".encode()).hexdigest()[:12]
        self.assertEqual(first, expected)

    def test_extracts_official_link_from_copied_error_page_text(self):
        link = (
            f"https://{OFFICIAL_HOST}/gacha/redirect?role_id=007123&world_id=99"
            "&sign=0123456789abcdef0123456789abcdef&pool_id=42&region=cn"
        )
        copied = f"破幕记录读取失败\n发生错误，请稍后重试。\n记录链接：\n{link}\n© 白银之城"
        self.assertEqual(normalize_official_link_input(copied), link)

    def test_repairs_entities_and_soft_wraps_in_copied_text(self):
        link = (
            f"https://{OFFICIAL_HOST}/gacha/redirect?role_id=8&world_id=9"
            "&pool_id=7&sign=fedcba9876543210fedcba9876543210&region=cn"
        )
        wrapped = link[:70] + "\n  " + link[70:]
        mangled = wrapped.replace("&region=", "\u00aeion=").replace("&amp;", "&amp;amp;")
        self.assertEqual(normalize_official_link_input(mangled), link)
        escaped = link.replace("&", "&amp;").replace("&amp;region=", "\u00aeion=")
        self.assertEqual(normalize_official_link_input(escaped), link)
        amp = link.replace("&sign=", "&amp;sign=")
        self.assertEqual(normalize_official_link_input(amp), link)

    def test_repaired_timestamp_entity_stays_in_query(self):
        future = official_link().replace("&sign=abc", "&timestamp=1900000000")
        damaged = future.replace("&timestamp=", "\u00d7tamp=")
        self.assertEqual(normalize_official_link_input(damaged), future)

    def test_still_rejects_non_official_or_incomplete_text(self):
        original = official_link()
        rejected = [
            "页面只有错误提示，没有记录链接。",
            original.replace("&world_id=99", ""),
            original.replace(f"https://{OFFICIAL_HOST}", f"https://{OFFICIAL_HOST}.evil.test"),
            "x" * 32001,
        ]
        for copied in rejected:
            with self.subTest(copied=copied[:120]), self.assertRaises(GachaError) as caught:
                normalize_official_link_input(copied)
            self.assertEqual(caught.exception.code, "unsupported_link")
            self.assertNotIn("role_id=", caught.exception.message)
            self.assertNotIn("sign=", caught.exception.hint)

    def test_extracts_full_link_before_trailing_error_text(self):
        link = (
            f"https://{OFFICIAL_HOST}/gacha/redirect?inapp=1&lang=c_zh&packtype=release"
            "&pool_id=2001&region=cn&role_id=12345&ticket=0123456789abcdef0123456789abcdef"
            "&timeoffset=28800&timestamp=1900000000&udid=01234567-89ab-cdef-0123-456789abcdef"
            "&user_id=player123&world_id=99&sign=fedcba9876543210fedcba9876543210"
        )
        for tail in ("\n无法访问此网站\nERR_NAME_NOT_RESOLVED", "\nERR_NAME_NOT_RESOLVED", "。", "，"):
            with self.subTest(tail=tail):
                self.assertEqual(normalize_official_link_input(link + tail), link)
        for corrupted in (link + "x", link + "ERR_NAME_NOT_RESOLVED"):
            with self.subTest(corrupted=corrupted[-30:]):
                with self.assertRaises(GachaError) as caught:
                    normalize_official_link_input(corrupted)
                self.assertEqual(caught.exception.code, "unsupported_link")
    def test_link_timestamp_only_from_valid_official_link(self):
        link = official_link().replace("&sign=abc", "&timestamp=1900000000")
        self.assertEqual(official_link_timestamp(link), 1900000000)
        self.assertEqual(
            official_link_timestamp(link.replace("1900000000", "1900000000000")),
            1900000000,
        )
        self.assertIsNone(official_link_timestamp(official_link()))
        self.assertIsNone(official_link_timestamp(link.replace("1900000000", "123")))

    def test_expired_ticket_hint_includes_safe_link_age(self):
        class ExpiredClient:
            def import_from_link(self, link):
                raise GachaError("ticket_expired", "凭证失效。", "请重新取得链接。")

        generated_at = int(time.time()) - 125
        link = (
            f"https://{OFFICIAL_HOST}/gacha/redirect?role_id=8&world_id=9"
            f"&ticket=0123456789abcdef0123456789abcdef&sign=fedcba9876543210fedcba9876543210"
            f"&region=cn&timestamp={generated_at}"
        )
        with tempfile.TemporaryDirectory() as temp:
            service = LedgerService(
                Database(temp + "/ledger.sqlite3"), client_factory=ExpiredClient
            )
            with self.assertRaises(GachaError) as caught:
                service.import_from_link(link + "\n错误页尾部")
        error = caught.exception
        self.assertEqual(error.code, "ticket_expired")
        self.assertIn("约 125 秒前", error.hint)
        self.assertIn("通常早已失效", error.hint)
        for sensitive in ("ticket=", "sign=", "0123456789abcdef"):
            self.assertNotIn(sensitive, error.message)
            self.assertNotIn(sensitive, error.hint)


class RecordPageTests(unittest.TestCase):
    def test_extracts_token_and_normalizes_list_url(self):
        html = (
            "<script>window.GACHA_ACCESS_TOKEN = 'abc.DEF_123-+/=';\n"
            "window.GACHA_LIST_URL = '/server/index.php/gacha/get_list';</script>"
        )
        token, url = parse_record_page(html)
        self.assertEqual(token, "abc.DEF_123-+/=")
        self.assertEqual(url, f"https://{OFFICIAL_HOST}{LIST_PATH}")

    def test_rejects_cross_origin_list_url(self):
        html = "<script>window.GACHA_ACCESS_TOKEN = 'token'; window.GACHA_LIST_URL = '//evil.example/list';</script>"
        with self.assertRaises(GachaError) as caught:
            parse_record_page(html)
        self.assertEqual(caught.exception.code, "bad_response")

    def test_rejects_unexpected_list_path(self):
        html = "<script>window.GACHA_ACCESS_TOKEN = 'token'; window.GACHA_LIST_URL = '/server/index.php/other';</script>"
        with self.assertRaises(GachaError) as caught:
            parse_record_page(html)
        self.assertEqual(caught.exception.code, "bad_response")

    def test_reports_expired_session_without_leaking_url(self):
        link = official_link() + "&result=invalid_ticket"
        with self.assertRaises(GachaError) as caught:
            parse_record_page("<html>expired</html>", link)
        self.assertEqual(caught.exception.code, "ticket_expired")
        self.assertNotIn("role_id", caught.exception.message)
        self.assertNotIn("role_id", caught.exception.hint)

    def test_rejects_missing_token_and_missing_list_url(self):
        with self.assertRaises(GachaError) as caught:
            parse_record_page("<script>window.GACHA_ACCESS_TOKEN = '<bad>'; window.GACHA_LIST_URL = '/server/index.php/gacha/get_list';</script>")
        self.assertEqual(caught.exception.code, "ticket_expired")

        with self.assertRaises(GachaError) as caught:
            parse_record_page("<script>window.GACHA_ACCESS_TOKEN = 'token';</script>")
        self.assertEqual(caught.exception.code, "bad_response")

    def test_access_token_escapes_are_decoded(self):
        html = r"""<script>window.GACHA_ACCESS_TOKEN = "abc\u002D123"; window.GACHA_LIST_URL = "\/server\/index.php\/gacha\/get_list";</script>"""
        token, _ = parse_record_page(html)
        self.assertEqual(token, "abc-123")


class ListPayloadTests(unittest.TestCase):
    def payload(self):
        return {
            "code": 0,
            "data": {
                "total_page": 2,
                "next_cursor": "opaque",
                "log_data": [
                    {"item_name": "角色甲", "item_type_name": "角色", "pool_type_name": "限时剧目",
                     "date": "2026-06-01 10:00:00", "level": "4"},
                ],
            },
        }

    def test_normalizes_rows_and_cursor(self):
        rows, cursor = parse_list_payload(self.payload())
        self.assertEqual(cursor, "opaque")
        self.assertEqual(rows, [{
            "item_name": "角色甲",
            "item_type": "角色",
            "pool_type": "限时剧目",
            "occurred_at": "2026-06-01 10:00:00",
            "level": 4,
        }])
        page2 = self.payload()
        del page2["data"]["next_cursor"]
        rows2, cursor2 = parse_list_payload(page2)
        self.assertEqual(len(rows2), 1)
        self.assertIsNone(cursor2)

    def test_total_page_is_not_a_pagination_or_snapshot_boundary(self):
        missing_cursor = self.payload()
        del missing_cursor["data"]["next_cursor"]
        self.assertIsNone(parse_list_payload(missing_cursor)[1])

        too_many_pages = self.payload()
        too_many_pages["data"]["total_page"] = 201
        self.assertEqual(parse_list_payload(too_many_pages)[1], "opaque")

        zero_pages = self.payload()
        zero_pages["data"]["total_page"] = 0
        self.assertEqual(parse_list_payload(zero_pages)[1], "opaque")

        no_more = self.payload()
        no_more["data"]["next_cursor"] = ""
        self.assertIsNone(parse_list_payload(no_more)[1])

        structured = self.payload()
        structured["data"]["next_cursor"] = {"after": "甲", "id": 2}
        self.assertEqual(parse_list_payload(structured)[1], '{"after":"甲","id":2}')

    def test_rejects_non_object_response(self):
        for payload in ([], None, "bad"):
            with self.subTest(payload=payload), self.assertRaises(GachaError) as caught:
                parse_list_payload(payload)
            self.assertEqual(caught.exception.code, "bad_response")

    def test_rejects_bad_rows(self):
        bad_levels = [True, -1, 5, "高", None]
        for level in bad_levels:
            payload = self.payload()
            payload["data"]["log_data"][0]["level"] = level
            with self.subTest(level=level), self.assertRaises(GachaError) as caught:
                parse_list_payload(payload)
            self.assertEqual(caught.exception.code, "bad_response")

        payload = self.payload()
        del payload["data"]["log_data"][0]["item_name"]
        with self.assertRaises(GachaError):
            parse_list_payload(payload)

    def test_official_error_codes_are_mapped(self):
        for code, name, desc in [(401, "ticket_expired", "invalid_ticket"),
                                 (500, "network_busy", "network_busy"),
                                 (123, "official_rejected", "some_official_error")]:
            payload = {"code": code, "desc": desc}
            with self.subTest(desc=desc), self.assertRaises(GachaError) as caught:
                parse_list_payload(payload)
            self.assertEqual(caught.exception.code, name)


class CursorPaginationTests(unittest.TestCase):
    @staticmethod
    def page(date, total_page=1, cursor=""):
        data = {
            "total_page": total_page,
            "log_data": [{
                "item_name": "角色甲", "item_type_name": "角色", "pool_type_name": "限时剧目",
                "date": date, "level": "4",
            }],
        }
        if cursor is not None:
            data["next_cursor"] = cursor
        return {"code": 0, "data": data}

    class FakeClient(GachaClient):
        def __init__(self, pages, **kwargs):
            super().__init__(clock_ms=lambda: 1760000000000, **kwargs)
            self.pages = pages
            self.requests = []

        def _request(self, url, headers=None):
            parts = urlsplit(url)
            query = parse_qs(parts.query, keep_blank_values=True)
            page = int(query["page"][0])
            cursor = query["cursor"][0]
            self.requests.append((page, cursor, headers))
            return json.dumps(self.pages[page], ensure_ascii=False).encode("utf-8"), url

    def test_follows_cursor_even_when_later_pages_report_total_page_one(self):
        client = self.FakeClient({
            1: self.page("2026-06-03 10:00:00", total_page=3, cursor="cursor-2"),
            2: self.page("2026-06-02 10:00:00", total_page=1, cursor="cursor-3"),
            3: self.page("2026-06-01 10:00:00", total_page=1, cursor=None),
        })
        rows, pages = client._fetch_all("private-token", "https://example.test/get_list")
        self.assertEqual(pages, 3)
        self.assertEqual([row["occurred_at"] for row in rows], [
            "2026-06-01 10:00:00", "2026-06-02 10:00:00", "2026-06-03 10:00:00",
        ])
        self.assertEqual([(page, cursor) for page, cursor, _ in client.requests], [
            (1, ""), (2, "cursor-2"), (3, "cursor-3"),
        ])
        self.assertTrue(all(headers["Authorization"] == "Bearer private-token"
                            for _, _, headers in client.requests))

    def test_follows_cursor_even_when_every_page_reports_total_page_one(self):
        client = self.FakeClient({
            1: self.page("2026-06-02 10:00:00", total_page=1, cursor="cursor-2"),
            2: self.page("2026-06-01 10:00:00", total_page=1, cursor=None),
        })
        rows, pages = client._fetch_all("private-token", "https://example.test/get_list")
        self.assertEqual(pages, 2)
        self.assertEqual(len(rows), 2)

    def test_missing_cursor_ends_snapshot_even_if_total_page_claims_more(self):
        client = self.FakeClient({
            1: self.page("2026-06-01 10:00:00", total_page=9, cursor=None),
        })
        rows, pages = client._fetch_all("private-token", "https://example.test/get_list")
        self.assertEqual((len(rows), pages, len(client.requests)), (1, 1, 1))

    def test_repeated_cursor_aborts_without_writing_a_partial_snapshot(self):
        client = self.FakeClient({
            1: self.page("2026-06-02 10:00:00", total_page=2, cursor="same"),
            2: self.page("2026-06-01 10:00:00", total_page=1, cursor="same"),
        })
        with self.assertRaises(GachaError) as caught:
            client._fetch_all("private-token", "https://example.test/get_list")
        self.assertEqual(caught.exception.code, "bad_response")
        self.assertIn("游标重复", caught.exception.message)
        self.assertEqual(len(client.requests), 2)

    def test_rejects_snapshot_longer_than_configured_page_limit(self):
        client = self.FakeClient({
            1: self.page("2026-06-01 10:00:00", total_page=2, cursor="cursor-2"),
        }, max_pages=1)
        with self.assertRaises(GachaError) as caught:
            client._fetch_all("private-token", "https://example.test/get_list")
        self.assertEqual(caught.exception.code, "bad_response")
        self.assertIn("页上限", caught.exception.message)
        self.assertEqual(len(client.requests), 1)


class _RetryResponse:
    def __init__(self, body, url):
        self.body = body
        self.url = url

    def read(self, size=-1):
        return self.body if size < 0 else self.body[:size]

    def geturl(self):
        return self.url

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _ScriptedOpener:
    def __init__(self, *steps):
        self.steps = list(steps)
        self.calls = []

    def open(self, request, timeout=None):
        self.calls.append((request.full_url, {k.lower(): v for k, v in request.header_items()}, timeout))
        step = self.steps.pop(0)
        if isinstance(step, BaseException):
            raise step
        return step


class LinkImportRetryTests(unittest.TestCase):
    PAGE = (
        '<script>window.GACHA_ACCESS_TOKEN = "test-token"; '
        'window.GACHA_LIST_URL = "/server/index.php/gacha/get_list";</script>'
    )
    LIST_URL = f"https://{OFFICIAL_HOST}{LIST_PATH}"

    @staticmethod
    def list_json():
        payload = {
            "code": 0,
            "data": {
                "total_page": 1,
                "next_cursor": None,
                "log_data": [{
                    "item_name": "角色甲", "item_type_name": "角色",
                    "pool_type_name": "限时剧目", "date": "2026-06-01 10:00:00", "level": "4",
                }],
            },
        }
        return json.dumps(payload, ensure_ascii=False).encode("utf-8")

    @staticmethod
    def throttle(retry_after=None, status=429):
        headers = Message()
        if retry_after is not None:
            headers["Retry-After"] = str(retry_after)
        return HTTPError("https://example.test/", status, "Server error", headers, None)

    @staticmethod
    def opener(*steps):
        return _ScriptedOpener(*steps)

    @staticmethod
    def client(sleeps, opener):
        client = GachaClient(sleep=sleeps.append)
        client.opener = opener
        return client

    def test_429_on_link_uses_retry_after_then_imports_from_the_same_link(self):
        response = _RetryResponse(self.PAGE.encode("utf-8"), official_link())
        page = _RetryResponse(self.list_json(), self.LIST_URL)
        opener = self.opener(self.throttle("2"), response, page)
        sleeps = []
        snapshot = self.client(sleeps, opener).import_from_link(official_link())
        self.assertEqual(sleeps, [2.0])
        self.assertEqual([call[0] for call in opener.calls[:2]], [official_link(), official_link()])
        self.assertTrue(opener.calls[2][0].startswith(self.LIST_URL + "?"))
        self.assertEqual(opener.calls[-1][1].get("authorization"), "Bearer test-token")
        self.assertEqual([row["item_name"] for row in snapshot.rows], ["角色甲"])
        self.assertEqual((snapshot.pages, snapshot.total_pages), (1, 1))

    def test_429_on_a_page_retries_without_restarting_the_import(self):
        html = _RetryResponse(self.PAGE.encode("utf-8"), official_link())
        page = _RetryResponse(self.list_json(), self.LIST_URL)
        opener = self.opener(html, self.throttle("1.5"), page)
        sleeps = []
        snapshot = self.client(sleeps, opener).import_from_link(official_link())
        self.assertEqual(sleeps, [1.5])
        self.assertEqual(opener.calls[0][0], official_link())
        self.assertEqual(opener.calls[1][0], opener.calls[2][0])
        self.assertTrue(opener.calls[1][0].startswith(self.LIST_URL + "?"))
        self.assertEqual(opener.calls[1][1].get("authorization"), "Bearer test-token")
        self.assertEqual(len(snapshot.rows), 1)

    def test_429_without_retry_after_uses_exponential_backoff_and_retries(self):
        opener = self.opener(
            self.throttle(),
            self.throttle(retry_after="not-a-number"),
            _RetryResponse(b"ok", "https://example.test/list"),
        )
        sleeps = []
        body, url = self.client(sleeps, opener)._request("https://example.test/list")
        self.assertEqual((body, url), (b"ok", "https://example.test/list"))
        self.assertEqual(sleeps, [1.5, 3.0])
        self.assertEqual(len(opener.calls), 3)

    def test_retry_after_is_bounded_and_total_wait_stays_within_the_link_window(self):
        opener = self.opener(self.throttle("999"), self.throttle("999"), _RetryResponse(b"ok", "https://example.test/list"))
        sleeps = []
        self.client(sleeps, opener)._request("https://example.test/list")
        self.assertEqual(sleeps, [30.0, 10.0])
        self.assertEqual(sum(sleeps), 40.0)

    def test_exhausted_429_reports_network_busy_after_five_retries(self):
        sleeps = []
        opener = self.opener(*[self.throttle() for _ in range(6)])
        with self.assertRaises(GachaError) as caught:
            self.client(sleeps, opener).import_from_link(official_link())
        self.assertEqual(caught.exception.code, "network_busy")
        self.assertIn("自动重试", caught.exception.message)
        self.assertNotIn(OFFICIAL_HOST, caught.exception.message + caught.exception.hint)
        self.assertEqual(sleeps, [1.5, 3.0, 6.0, 10.0, 15.0])
        self.assertEqual(len(opener.calls), 6)

    def test_transient_gateway_error_uses_retry_after(self):
        opener = self.opener(self.throttle("1", status=503), _RetryResponse(b"ok", "https://example.test/list"))
        sleeps = []
        body, _ = self.client(sleeps, opener)._request("https://example.test/list")
        self.assertEqual(body, b"ok")
        self.assertEqual(sleeps, [1.0])

    def test_auth_and_ordinary_client_errors_are_not_retried(self):
        for status, expected in ((401, "ticket_expired"), (404, "network_error")):
            with self.subTest(status=status):
                sleeps = []
                opener = self.opener(self.throttle(status=status))
                with self.assertRaises(GachaError) as caught:
                    self.client(sleeps, opener)._request("https://example.test/list")
                self.assertEqual(caught.exception.code, expected)
                self.assertEqual(sleeps, [])
                self.assertEqual(len(opener.calls), 1)


class OfficialPoolMergeTests(unittest.TestCase):
    ACCOUNT = "abcdef123456"
    LIMITED = "限时剧目"
    MONOLOGUE = "限时独白"
    FIXED = "固定剧目"

    @staticmethod
    def row(name, pool, when, level=3):
        return {
            "item_name": name,
            "item_type": "角色",
            "pool_type": pool,
            "occurred_at": when,
            "level": level,
        }

    @staticmethod
    def snapshot(rows, pages=1, account_key=ACCOUNT):
        return Snapshot(rows=rows, pages=pages, total_pages=pages, account_key=account_key)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Database(Path(self.temp.name) / "ledger.sqlite3")
        self.outcomes = []

        class QueuedClient:
            def __init__(self, outcomes):
                self.outcomes = outcomes

            def import_from_link(self, link):
                outcome = self.outcomes.pop(0)
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome

        self.service = LedgerService(
            self.db,
            client_factory=lambda: QueuedClient(self.outcomes),
            cache_locator=lambda _: None,
        )

    def import_snapshot(self, snapshot):
        self.outcomes.append(snapshot)
        return self.service.import_from_link(official_link())

    def names(self, account_key=ACCOUNT):
        return [row["item_name"] for row in self.db.get_rows(account_key)]

    def test_importing_another_pool_keeps_the_previous_pool(self):
        first = self.import_snapshot(self.snapshot([
            self.row("旧甲", self.LIMITED, "2026-06-01 10:00:00", 4),
            self.row("旧乙", self.LIMITED, "2026-06-01 12:00:00", 4),
        ], pages=2))
        self.assertEqual(
            (first["imported_pull_count"], first["imported_gold_count"], first["pull_count"]),
            (2, 2, 2),
        )
        self.assertEqual(first["imported_pools"], [self.LIMITED])
        self.assertEqual(first["preserved_pools"], [])

        second = self.import_snapshot(self.snapshot([
            self.row("新独白", self.MONOLOGUE, "2026-06-01 11:00:00", 3),
        ]))
        self.assertEqual(
            (second["imported_pull_count"], second["imported_gold_count"], second["pull_count"], second["gold_count"]),
            (1, 1, 3, 3),
        )
        self.assertEqual(second["imported_pools"], [self.MONOLOGUE])
        self.assertEqual(second["preserved_pools"], [self.LIMITED])
        self.assertIn(self.LIMITED, second["note"])
        self.assertEqual(second["pages"], 1)
        self.assertEqual(second["source"], "link")
        self.assertEqual(self.names(), ["旧甲", "新独白", "旧乙"])

    def test_reimporting_one_pool_replaces_it_without_duplicates_or_deleting_others(self):
        self.import_snapshot(self.snapshot([
            self.row("剧目旧", self.LIMITED, "2026-06-01 10:00:00"),
            self.row("剧目旧二", self.LIMITED, "2026-06-01 12:00:00"),
        ]))
        self.import_snapshot(self.snapshot([
            self.row("独白一", self.MONOLOGUE, "2026-06-01 11:00:00"),
        ]))

        result = self.import_snapshot(self.snapshot([
            self.row("剧目新", self.LIMITED, "2026-06-01 14:00:00"),
        ]))
        self.assertEqual(result["imported_pull_count"], 1)
        self.assertEqual(result["pull_count"], 2)
        self.assertEqual(result["preserved_pools"], [self.MONOLOGUE])
        self.assertEqual(self.names(), ["独白一", "剧目新"])
        self.assertEqual([row["pool_type"] for row in self.db.get_rows(self.ACCOUNT)].count(self.LIMITED), 1)

    def test_multi_pool_snapshot_refreshes_each_included_pool_and_preserves_the_rest(self):
        self.import_snapshot(self.snapshot([self.row("剧目旧", self.LIMITED, "2026-06-01 09:00:00")]))
        self.import_snapshot(self.snapshot([self.row("独白旧", self.MONOLOGUE, "2026-06-01 10:00:00")]))

        result = self.import_snapshot(self.snapshot([
            self.row("固定一", self.FIXED, "2026-06-01 12:00:00", 1),
            self.row("剧目新", self.LIMITED, "2026-06-01 13:00:00", 4),
        ], pages=2))
        self.assertEqual(result["imported_pull_count"], 2)
        self.assertEqual(result["imported_gold_count"], 1)
        self.assertEqual(result["pull_count"], 3)
        self.assertEqual(result["imported_pools"], sorted([self.LIMITED, self.FIXED]))
        self.assertEqual(result["preserved_pools"], [self.MONOLOGUE])
        self.assertEqual(self.names(), ["独白旧", "固定一", "剧目新"])

    def test_empty_snapshot_does_not_clear_saved_pools(self):
        self.import_snapshot(self.snapshot([self.row("保留", self.LIMITED, "2026-06-01 09:00:00")]))
        result = self.import_snapshot(self.snapshot([], pages=1))
        self.assertEqual((result["imported_pull_count"], result["imported_gold_count"]), (0, 0))
        self.assertEqual(result["imported_pools"], [])
        self.assertEqual(result["preserved_pools"], [self.LIMITED])
        self.assertEqual(result["pull_count"], 1)
        self.assertEqual(self.names(), ["保留"])

    def test_failed_import_keeps_existing_pools(self):
        self.import_snapshot(self.snapshot([self.row("保留", self.LIMITED, "2026-06-01 09:00:00")]))
        self.outcomes.append(GachaError("network_error", "网络失败", "未写入"))
        with self.assertRaises(GachaError):
            self.service.import_from_link(official_link())
        self.assertEqual(self.names(), ["保留"])
        self.assertEqual(len(self.db.get_rows(self.ACCOUNT)), 1)

    def test_merge_is_scoped_to_the_same_character_account(self):
        self.import_snapshot(self.snapshot([self.row("甲角色", self.LIMITED, "2026-06-01 09:00:00")]))
        other = self.import_snapshot(self.snapshot(
            [self.row("乙角色", self.MONOLOGUE, "2026-06-01 10:00:00")],
            account_key="fedcba654321",
        ))
        self.assertEqual(other["preserved_pools"], [])
        self.assertEqual(other["pull_count"], 1)
        self.assertEqual(self.names(), ["甲角色"])
        self.assertEqual(self.names("fedcba654321"), ["乙角色"])

    def test_cache_import_also_keeps_other_pools(self):
        self.import_snapshot(self.snapshot([self.row("剧目已存", self.LIMITED, "2026-06-01 09:00:00")]))
        cached = self.snapshot([self.row("独白缓存", self.MONOLOGUE, "2026-06-01 10:00:00")])
        self.service.cache_locator = lambda _: Path(self.temp.name)
        with patch("silverledger.service.scan_candidates", return_value=[object()]), \
             patch("silverledger.service.sync_from_candidates", return_value=(cached, "cache")):
            result = self.service.import_from_cache()
        self.assertEqual(result["source"], "cache")
        self.assertEqual(result["imported_pull_count"], 1)
        self.assertEqual(result["preserved_pools"], [self.LIMITED])
        self.assertEqual(self.names(), ["剧目已存", "独白缓存"])


class AndroidGachaSourceTests(unittest.TestCase):
    def test_android_gacha_source_matches_desktop_retry_implementation(self):
        root = Path(__file__).resolve().parents[1]
        desktop = (root / "silverledger" / "gacha.py").read_bytes()
        android_copy = (
            root
            / "android"
            / "app"
            / "src"
            / "main"
            / "python"
            / "silverledger"
            / "gacha.py"
        ).read_bytes()
        self.assertEqual(android_copy, desktop)
        self.assertIn("_RETRY_BACKOFF_SECONDS", desktop.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
