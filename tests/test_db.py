import sqlite3
import tempfile
import unittest
from pathlib import Path

from silverledger.db import Database


def rows():
    return [
        {"item_name": "甲", "item_type": "角色", "pool_type": "限时剧目", "occurred_at": "2026-06-01 10:00:00", "level": 0},
        {"item_name": "乙", "item_type": "角色", "pool_type": "限时剧目", "occurred_at": "2026-06-01 10:01:00", "level": 4},
        {"item_name": "丙", "item_type": "动机", "pool_type": "限时独白", "occurred_at": "2026-06-01 10:02:00", "level": 3},
    ]


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Database(Path(self.temp.name) / "ledger.sqlite3")

    def save(self, key="acc-1", label="测试账簿", data=None):
        self.db.replace_account(account_key=key, label=label, kind="official", source="file-test", rows=rows() if data is None else data)

    def test_replace_account_stores_rows_and_counts(self):
        self.save()
        account = self.db.get_account("acc-1")
        self.assertEqual(account["label"], "测试账簿")
        self.assertEqual(account["pull_count"], 3)
        self.assertEqual(account["gold_count"], 2)
        self.assertEqual(account["first_pull_at"], "2026-06-01 10:00:00")
        self.assertEqual(account["last_pull_at"], "2026-06-01 10:02:00")
        stored = self.db.get_rows("acc-1")
        self.assertEqual([row["seq"] for row in stored], [1, 2, 3])
        self.assertEqual(stored, [{**row, "seq": index} for index, row in enumerate(rows(), 1)])

    def test_replace_is_a_full_replacement(self):
        self.save()
        replacement = [rows()[1]]
        self.save(label="新名字", data=replacement)
        self.assertEqual(len(self.db.list_accounts()), 1)
        account = self.db.get_account("acc-1")
        self.assertEqual(account["label"], "新名字")
        self.assertEqual(account["pull_count"], 1)
        self.assertEqual(account["gold_count"], 1)
        self.assertEqual([row["item_name"] for row in self.db.get_rows("acc-1")], ["乙"])
        self.assertEqual(self.db.get_rows("acc-1")[0]["seq"], 1)

    def test_failed_replacement_keeps_previous_snapshot(self):
        self.save(data=[rows()[0], rows()[1]])
        before_account = self.db.get_account("acc-1")
        before_rows = self.db.get_rows("acc-1")
        broken = [rows()[0], {**rows()[1], "level": 9}]
        with self.assertRaises(sqlite3.IntegrityError):
            self.save(label="不应保留", data=broken)
        self.assertEqual(self.db.get_account("acc-1"), before_account)
        self.assertEqual(self.db.get_rows("acc-1"), before_rows)
        self.assertEqual(len(self.db.list_accounts()), 1)

    def test_other_account_kinds_are_rejected(self):
        with self.assertRaises(ValueError):
            self.db.replace_account(account_key="demo", label="演示", kind="demo", source="", rows=[])
        self.assertIsNone(self.db.get_account("demo"))

    def test_delete_account_cascades_and_is_idempotent(self):
        self.save("acc-1")
        self.save("acc-2", "第二个", [rows()[0]])
        self.assertTrue(self.db.delete_account("acc-1"))
        self.assertIsNone(self.db.get_account("acc-1"))
        self.assertEqual(self.db.get_rows("acc-1"), [])
        self.assertEqual(len(self.db.get_rows("acc-2")), 1)
        self.assertFalse(self.db.delete_account("acc-1"))

    def test_settings_are_isolated_per_key(self):
        self.assertIsNone(self.db.get_setting("cache_dir"))
        self.assertEqual(self.db.get_setting("cache_dir", "default"), "default")
        self.db.set_setting("cache_dir", r"D:\cache")
        self.db.set_setting("cache_dir", r"E:\cache")
        self.db.set_setting("other", "value")
        self.assertEqual(self.db.get_setting("cache_dir"), r"E:\cache")
        self.assertEqual(self.db.get_setting("other"), "value")

    def test_list_accounts_returns_newest_update_first(self):
        self.save("older", "较早")
        # updated_at has second precision, so make the ordering deterministic in the database itself.
        connection = sqlite3.connect(self.db.path)
        try:
            connection.execute("UPDATE accounts SET updated_at = ? WHERE account_key = ?", ("2026-01-01T00:00:00+08:00", "older"))
            connection.commit()
        finally:
            connection.close()
        self.save("newer", "较新")
        self.assertEqual([account["account_key"] for account in self.db.list_accounts()[:2]], ["newer", "older"])

    def test_api_returns_plain_dicts(self):
        self.save()
        self.assertIsInstance(self.db.get_account("acc-1"), dict)
        self.assertIsInstance(self.db.get_rows("acc-1")[0], dict)
        self.assertIsInstance(self.db.list_accounts()[0], dict)


if __name__ == "__main__":
    unittest.main()
