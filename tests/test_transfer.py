import json
import unittest

from silverledger.analytics import to_csv
from silverledger.transfer import (
    MAX_IMPORT_CHARS,
    ImportFileError,
    import_fingerprint,
    parse_import_file,
)


def rows():
    return [
        {"item_name": "角色甲", "item_type": "角色", "pool_type": "限时剧目", "occurred_at": "2026-06-01 10:00:00", "level": 0},
        {"item_name": "角色乙", "item_type": "角色", "pool_type": "限时剧目", "occurred_at": "2026-06-01 10:01:00", "level": 1},
        {"item_name": "动机丙", "item_type": "动机", "pool_type": "限时独白", "occurred_at": "2026-06-01 10:02:00", "level": 3},
        {"item_name": "限定丁", "item_type": "角色", "pool_type": "固定剧目", "occurred_at": "2026-06-01 10:03:00", "level": 4},
    ]


class ImportFileTests(unittest.TestCase):
    def test_csv_round_trip(self):
        parsed = parse_import_file("月度记录.csv", to_csv(rows()))
        self.assertEqual(parsed["format"], "csv")
        self.assertEqual(parsed["filename"], "月度记录.csv")
        self.assertEqual(parsed["label"], "月度记录 · 导入")
        self.assertEqual([row["level"] for row in parsed["rows"]], [0, 1, 3, 4])
        self.assertEqual(parsed["rows"][0]["occurred_at"], "2026-06-01 10:00:00")
        self.assertEqual(set(parsed["rows"][0]), {"item_name", "item_type", "pool_type", "occurred_at", "level"})

    def test_csv_accepts_bom_windows_path_and_out_of_order_rows(self):
        text = (
            "\ufeff名称,物品类型,破幕类型,品质,破幕时间,序号\r\n"
            "后面,角色,限时剧目,四星,2026-01-02 03:04:05,8\r\n"
            "前面,动机,限时独白,限定五星,2026-01-01 00:00:00,2\r\n"
            "\r\n"
        )
        parsed = parse_import_file(r"C:\fakepath\导出.csv", text)
        self.assertEqual(parsed["label"], "导出 · 导入")
        self.assertEqual([row["item_name"] for row in parsed["rows"]], ["前面", "后面"])
        self.assertEqual([row["level"] for row in parsed["rows"]], [4, 1])
        self.assertEqual(parsed["filename"], "导出.csv")

    def test_csv_rejects_bad_files(self):
        valid_header = "物品类型,名称,破幕类型,品质,破幕时间\n"
        cases = {
            "missing_column": valid_header.replace(",破幕时间", "") + "角色,A,限时剧目,三星,2026-01-01 00:00:00\n",
            "unknown_quality": valid_header + "角色,A,限时剧目,六星,2026-01-01 00:00:00\n",
            "duplicate_seq": "序号," + valid_header + "1,角色,A,限时剧目,三星,2026-01-01 00:00:00\n1,角色,B,限时剧目,三星,2026-01-01 00:00:00\n",
            "bad_date": valid_header + "角色,A,限时剧目,三星,2026-02-30 00:00:00\n",
            "extra_cell": valid_header + "角色,A,限时剧目,三星,2026-01-01 00:00:00,多余\n",
        }
        for name, text in cases.items():
            with self.subTest(name=name), self.assertRaises(ImportFileError) as caught:
                parse_import_file("bad.csv", text)
            self.assertEqual(caught.exception.code, "invalid_import_file")

    def test_json_round_trip_and_normalization(self):
        bundle = {
            "schema": "silver-ledger/v2",
            "account": {"label": "我的记录"},
            "exported_at": "2026-06-02T00:00:00+08:00",
            "meta": {"ignored": True},
            "pulls": [
                {"seq": "3", "item_name": "后", "item_type": "角色", "pool_type": "限时剧目",
                 "occurred_at": "2026-06-02 10:00:00", "level": 4, "download_url": "不保留"},
                {"seq": 1, "item_name": "前", "item_type": "角色", "pool_type": "限时剧目",
                 "occurred_at": "2026-06-01 10:00:00", "quality": "四星", "level": 2},
            ],
        }
        parsed = parse_import_file("export.json", json.dumps(bundle, ensure_ascii=False))
        self.assertEqual(parsed["label"], "我的记录 · 导入")
        self.assertEqual([row["item_name"] for row in parsed["rows"]], ["前", "后"])
        self.assertEqual([row["level"] for row in parsed["rows"]], [1, 4])
        self.assertNotIn("download_url", parsed["rows"][1])
        self.assertEqual(set(parsed["rows"][1]), {"item_name", "item_type", "pool_type", "occurred_at", "level"})

    def test_json_omitted_seq_and_level_quality(self):
        bundle = {
            "schema": "silver-ledger/v2",
            "pulls": [
                {"item_name": "甲", "item_type": "角色", "pool_type": "固定剧目",
                 "occurred_at": "2026-06-01 10:00:00", "quality": "常驻五星"},
                {"item_name": "乙", "item_type": "角色", "pool_type": "固定剧目",
                 "occurred_at": "2026-06-01 10:01:00", "level": 0},
            ],
        }
        parsed = parse_import_file(r"C:\download\export.json", json.dumps(bundle, ensure_ascii=False))
        self.assertEqual([row["level"] for row in parsed["rows"]], [3, 0])
        self.assertEqual(parsed["label"], "export · 导入")

    def test_json_rejects_bad_files(self):
        valid_row = {"item_name": "甲", "item_type": "角色", "pool_type": "固定剧目",
                     "occurred_at": "2026-06-01 10:00:00", "level": 4}
        cases = {
            "wrong_schema": {"schema": "other/v1", "pulls": [valid_row]},
            "missing_pulls": {"schema": "silver-ledger/v2"},
            "empty_pulls": {"schema": "silver-ledger/v2", "pulls": []},
            "bool_seq": {"schema": "silver-ledger/v2", "pulls": [{**valid_row, "seq": True}]},
            "zero_seq": {"schema": "silver-ledger/v2", "pulls": [{**valid_row, "seq": 0}]},
            "bad_level": {"schema": "silver-ledger/v2", "pulls": [{**valid_row, "level": 5}]},
            "mismatched_quality": {"schema": "silver-ledger/v2", "pulls": [{**valid_row, "quality": "四星"}]},
            "missing_field": {"schema": "silver-ledger/v2", "pulls": [{k: v for k, v in valid_row.items() if k != "pool_type"}]},
            "bad_time": {"schema": "silver-ledger/v2", "pulls": [{**valid_row, "occurred_at": "2026-06-01T10:00:00"}]},
        }
        for name, bundle in cases.items():
            with self.subTest(name=name), self.assertRaises(ImportFileError):
                parse_import_file("bad.json", json.dumps(bundle, ensure_ascii=False))

    def test_unsupported_filenames_and_oversized_text(self):
        for name in ("export.txt", "export.js", "", "bad\nname.csv", "a" * 181 + ".csv"):
            with self.subTest(name=name), self.assertRaises(ImportFileError):
                parse_import_file(name, "{}")
        with self.assertRaises(ImportFileError):
            parse_import_file("empty.csv", " \n")
        with self.assertRaises(ImportFileError):
            parse_import_file("large.csv", "x" * (MAX_IMPORT_CHARS + 1))

    def test_label_does_not_pile_up_import_suffixes(self):
        bundle = {"schema": "silver-ledger/v2", "account": {"label": "旧账簿 · 导入"},
                  "pulls": [{"item_name": "甲", "item_type": "角色", "pool_type": "固定剧目",
                             "occurred_at": "2026-06-01 10:00:00", "level": 4}]}
        parsed = parse_import_file("旧账簿 · 导入.json", json.dumps(bundle, ensure_ascii=False))
        self.assertEqual(parsed["label"], "旧账簿 · 导入")

    def test_fingerprint_is_stable_and_order_sensitive(self):
        first = import_fingerprint(rows())
        self.assertEqual(first, import_fingerprint(rows()))
        self.assertRegex(first, r"^file-[0-9a-f]{16}$")
        moved = rows()
        moved[0], moved[1] = moved[1], moved[0]
        self.assertNotEqual(first, import_fingerprint(moved))
        changed = rows()
        changed[0]["item_name"] = "改名"
        self.assertNotEqual(first, import_fingerprint(changed))


if __name__ == "__main__":
    unittest.main()
