import hashlib
import json
import unittest
from urllib.parse import parse_qs, urlsplit

from silverledger.gacha import (
    LIST_PATH,
    OFFICIAL_HOST,
    GachaError,
    account_key_from_link,
    parse_list_payload,
    parse_record_page,
    validate_official_link,
)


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
        rows, total_pages, cursor = parse_list_payload(self.payload(), 1)
        self.assertEqual(total_pages, 2)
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
        rows2, total2, cursor2 = parse_list_payload(page2, 2)
        self.assertEqual(len(rows2), 1)
        self.assertEqual(total2, 2)
        self.assertIsNone(cursor2)

    def test_rejects_broken_pagination(self):
        cases = {}
        missing_cursor = self.payload()
        del missing_cursor["data"]["next_cursor"]
        cases["missing_cursor"] = (missing_cursor, 1)

        too_many_pages = self.payload()
        too_many_pages["data"]["total_page"] = 201
        cases["too_many_pages"] = (too_many_pages, 1)

        zero_pages = self.payload()
        zero_pages["data"]["total_page"] = 0
        cases["zero_pages"] = (zero_pages, 1)

        cases["not_a_dict"] = ([], 1)
        for name, (payload, page) in cases.items():
            with self.subTest(name=name), self.assertRaises(GachaError) as caught:
                parse_list_payload(payload, page)
            self.assertEqual(caught.exception.code, "bad_response")

    def test_rejects_bad_rows(self):
        bad_levels = [True, -1, 5, "高", None]
        for level in bad_levels:
            payload = self.payload()
            payload["data"]["log_data"][0]["level"] = level
            with self.subTest(level=level), self.assertRaises(GachaError) as caught:
                parse_list_payload(payload, 1)
            self.assertEqual(caught.exception.code, "bad_response")

        payload = self.payload()
        del payload["data"]["log_data"][0]["item_name"]
        with self.assertRaises(GachaError):
            parse_list_payload(payload, 1)

    def test_official_error_codes_are_mapped(self):
        for code, name, desc in [(401, "ticket_expired", "invalid_ticket"),
                                 (500, "network_busy", "network_busy"),
                                 (123, "official_rejected", "some_official_error")]:
            payload = {"code": code, "desc": desc}
            with self.subTest(desc=desc), self.assertRaises(GachaError) as caught:
                parse_list_payload(payload, 1)
            self.assertEqual(caught.exception.code, name)


if __name__ == "__main__":
    unittest.main()
