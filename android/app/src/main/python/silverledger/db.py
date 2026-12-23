"""本地 SQLite 账簿：只存公开的抽卡结果，不存链接、票据、令牌或账号数字 ID。"""

from __future__ import annotations

import os
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator


def now_local() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def default_data_dir() -> Path:
    override = os.environ.get("SILVER_LEDGER_DATA")
    if override:
        return Path(override).expanduser()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "data"
    return Path(__file__).resolve().parent.parent / "data"


class Database:
    def __init__(self, path: str | os.PathLike[str]):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.path), timeout=15, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 8000")
        return connection

    def _init_schema(self) -> None:
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    account_key TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    kind TEXT NOT NULL CHECK (kind = 'official'),
                    source TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    first_pull_at TEXT,
                    last_pull_at TEXT,
                    pull_count INTEGER NOT NULL DEFAULT 0,
                    gold_count INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS pulls (
                    account_key TEXT NOT NULL,
                    seq INTEGER NOT NULL,
                    item_name TEXT NOT NULL,
                    item_type TEXT NOT NULL,
                    pool_type TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    level INTEGER NOT NULL CHECK (level BETWEEN 0 AND 4),
                    PRIMARY KEY (account_key, seq),
                    FOREIGN KEY (account_key) REFERENCES accounts(account_key) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                -- v1.7 及更早版本内置过演示账簿；升级时移除，不触碰真实导入的账簿。
                DELETE FROM accounts WHERE kind <> 'official';
                """
            )
        finally:
            connection.close()

    @contextmanager
    def _read(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            yield connection
        finally:
            connection.close()

    def list_accounts(self) -> list[dict[str, Any]]:
        with self._read() as connection:
            rows = connection.execute(
                "SELECT * FROM accounts ORDER BY updated_at DESC, account_key ASC"
            ).fetchall()
        return [dict(row) for row in rows]

    def get_account(self, account_key: str) -> dict[str, Any] | None:
        with self._read() as connection:
            row = connection.execute("SELECT * FROM accounts WHERE account_key = ?", (account_key,)).fetchone()
        return dict(row) if row else None

    def get_rows(self, account_key: str) -> list[dict[str, Any]]:
        with self._read() as connection:
            rows = connection.execute(
                "SELECT seq, item_name, item_type, pool_type, occurred_at, level "
                "FROM pulls WHERE account_key = ? ORDER BY seq ASC",
                (account_key,),
            ).fetchall()
        return [dict(row) for row in rows]

    def replace_account(
        self,
        *,
        account_key: str,
        label: str,
        kind: str,
        source: str,
        rows: list[dict[str, Any]],
    ) -> None:
        """用一个官方完整快照原子替换该账号的数据；任何一步出错都回滚。"""
        if kind != "official":
            raise ValueError("unsupported account kind")
        timestamp = now_local()
        gold_count = sum(1 for row in rows if int(row["level"]) >= 3)
        first_at = rows[0]["occurred_at"] if rows else None
        last_at = rows[-1]["occurred_at"] if rows else None
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                INSERT INTO accounts
                    (account_key, label, kind, source, created_at, updated_at,
                     first_pull_at, last_pull_at, pull_count, gold_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(account_key) DO UPDATE SET
                    label = excluded.label,
                    kind = excluded.kind,
                    source = excluded.source,
                    updated_at = excluded.updated_at,
                    first_pull_at = excluded.first_pull_at,
                    last_pull_at = excluded.last_pull_at,
                    pull_count = excluded.pull_count,
                    gold_count = excluded.gold_count
                """,
                (
                    account_key, label, kind, source, timestamp, timestamp,
                    first_at, last_at, len(rows), gold_count,
                ),
            )
            connection.execute("DELETE FROM pulls WHERE account_key = ?", (account_key,))
            connection.executemany(
                "INSERT INTO pulls (account_key, seq, item_name, item_type, pool_type, occurred_at, level) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        account_key, seq, row["item_name"], row["item_type"],
                        row["pool_type"], row["occurred_at"], int(row["level"]),
                    )
                    for seq, row in enumerate(rows, 1)
                ],
            )
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    def delete_account(self, account_key: str) -> bool:
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute("DELETE FROM accounts WHERE account_key = ?", (account_key,))
            connection.execute("COMMIT")
            return cursor.rowcount > 0
        except Exception:
            connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        with self._read() as connection:
            row = connection.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        connection = self._connect()
        try:
            connection.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
        finally:
            connection.close()
