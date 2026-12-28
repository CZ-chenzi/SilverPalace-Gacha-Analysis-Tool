"""应用服务层：把缓存发现、官方同步、本地账簿和分析串起来。"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, Callable

from . import __edition__, __game_version__, __version__
from .analytics import DEFAULT_RULES, LEVEL_LABEL, build_analysis, build_rules, filtered_gold_history, to_csv
from .art import art_manifest
from .cache import (
    CacheNotFound,
    describe_candidates,
    find_cache_root,
    locate_game_cache,
    scan_candidates,
    sync_from_candidates,
)
from .clipboard import ClipboardCollector, ClipboardError, parse_clipboard_html, read_clipboard_html
from .db import Database, now_local
from .direct import capture_direct, direct_status as read_direct_status
from .gacha import GachaClient, GachaError, normalize_official_link_input, official_link_timestamp
from .transfer import import_fingerprint, parse_import_file
from .update import UpdateChecker


class SettingsError(ValueError):
    """玩家输入了无效设置。"""


def _merge_pool_rows(
    previous_rows: list[dict[str, Any]], incoming_rows: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """只替换本次导入的破幕类型，其它已保存的类型原样保留。"""
    incoming_types = {row["pool_type"] for row in incoming_rows}
    preserved_rows = [
        {
            "item_name": row["item_name"],
            "item_type": row["item_type"],
            "pool_type": row["pool_type"],
            "occurred_at": row["occurred_at"],
            "level": row["level"],
        }
        for row in previous_rows
        if row["pool_type"] not in incoming_types
    ]
    merged_rows = sorted(
        [*preserved_rows, *incoming_rows],
        key=lambda row: row["occurred_at"],
    )
    return (
        merged_rows,
        sorted(incoming_types),
        sorted({row["pool_type"] for row in preserved_rows}),
    )


class LedgerService:
    def __init__(
        self,
        db: Database,
        *,
        client_factory: Callable[[], GachaClient] | None = None,
        cache_locator: Callable[[str | None], Path | None] = locate_game_cache,
        clipboard: ClipboardCollector | None = None,
        clipboard_reader: Callable[[], str | None] | None = None,
        direct_status_reader: Callable[[], dict[str, Any]] | None = None,
        direct_importer: Callable[[], Any] | None = None,
        update_checker: UpdateChecker | None = None,
    ):
        self.db = db
        self.client_factory = client_factory or (lambda: GachaClient())
        self.cache_locator = cache_locator
        self.clipboard = clipboard or ClipboardCollector()
        self.clipboard_reader = clipboard_reader or read_clipboard_html
        self.direct_status_reader = direct_status_reader or read_direct_status
        self.direct_importer = direct_importer or capture_direct
        self.update_checker = update_checker or UpdateChecker(db)
        self.lock = threading.RLock()

    # ---------- 读取 ----------
    def _rules(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return build_rules({row["pool_type"] for row in rows})

    def _analysis_for(self, account_key: str) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
        if not account_key or not self.db.get_account(account_key):
            return None, []
        rows = self.db.get_rows(account_key)
        rules = self._rules(rows)
        return build_analysis(rows, rules), rows

    def _configured_cache_dir(self) -> str:
        return self.db.get_setting("cache_dir", "") or ""

    def inspect_cache(self, *, with_candidates: bool = True) -> dict[str, Any]:
        configured = self._configured_cache_dir()
        found = self.cache_locator(configured or None)
        if not found:
            message = (
                "设置中的路径没有找到可读取的破幕记录缓存。"
                if configured
                else "尚未自动找到游戏记录缓存。可以在「导入数据」里手动指定游戏存档目录。"
            )
            return {
                "found": False,
                "cache_path": configured,
                "configured": bool(configured),
                "candidates": [],
                "message": message,
            }
        candidates = describe_candidates(scan_candidates(found)) if with_candidates else []
        return {
            "found": True,
            "cache_path": str(found),
            "configured": bool(configured),
            "candidates": candidates,
            "message": (
                f"找到 {len(candidates)} 条游戏记录页痕迹，最新一条生成于 {candidates[0]['cached_at'][:16].replace('T', ' ')}。"
                if candidates
                else "找到了游戏缓存，但其中还没有破幕记录链接。请先在游戏内打开「破幕记录」等待列表加载完成。"
            ),
        }

    def bootstrap(self, account_key: str = "", *, include_cache: bool = True) -> dict[str, Any]:
        with self.lock:
            accounts = self.db.list_accounts()
            keys = {account["account_key"] for account in accounts}
            selected_key = account_key if account_key in keys else (accounts[0]["account_key"] if accounts else "")
            analysis, _ = self._analysis_for(selected_key)
            selected = next((a for a in accounts if a["account_key"] == selected_key), None)
            return {
                "version": __version__,
                "game_version": __game_version__,
                "edition": __edition__,
                "accounts": accounts,
                "selected_account": selected,
                "analytics": analysis,
                "rules": self._rules([]) if analysis is None else analysis["rules"],
                "cache": self.inspect_cache() if include_cache else None,
                "direct": self.direct_status_reader() if include_cache else None,
                "default_rules": DEFAULT_RULES,
                "art": art_manifest(),
                "update": self.update_checker.status(),
            }

    # ---------- 同步 ----------
    def _official_label(self, account_key: str) -> str:
        return f"官方档案 {account_key[:6].upper()}"

    def _official_import(
        self, snapshot: Any, source: str, *, preserve_other_pools: bool = False
    ) -> dict[str, Any]:
        # 官方页按旧→新保存，DB 按给定顺序建立序号。直连一次读取所有池，
        # 整份替换；链接和缓存每次通常只读取一个池，只替换本次读取到的池，
        # 其它已保存的池原样保留。调用前客户端已经取完整快照，不会拼接半份数据。
        rows = snapshot.rows
        imported_pools = sorted({row["pool_type"] for row in rows})
        preserved_pools: list[str] = []
        if preserve_other_pools:
            rows, imported_pools, preserved_pools = _merge_pool_rows(
                self.db.get_rows(snapshot.account_key), rows
            )
        self.db.replace_account(
            account_key=snapshot.account_key,
            label=self._official_label(snapshot.account_key),
            kind="official",
            source=source,
            rows=rows,
        )
        account = self.db.get_account(snapshot.account_key) or {}
        result = {
            "ok": True,
            "account_key": snapshot.account_key,
            "label": account.get("label", ""),
            "pull_count": account.get("pull_count", len(rows)),
            "gold_count": account.get("gold_count", 0),
            "pages": snapshot.pages,
            "source": source,
            "synced_at": account.get("updated_at", now_local()),
        }
        if preserve_other_pools:
            result.update({
                "imported_pull_count": len(snapshot.rows),
                "imported_gold_count": sum(1 for row in snapshot.rows if int(row["level"]) >= 3),
                "imported_pools": imported_pools,
                "preserved_pools": preserved_pools,
                "note": (
                    f"已保存的 {'、'.join(preserved_pools)} 保持不动。"
                    if preserved_pools else ""
                ),
            })
        return result

    def import_from_cache(self) -> dict[str, Any]:
        with self.lock:
            configured = self._configured_cache_dir()
            found = self.cache_locator(configured or None)
            if not found:
                if configured:
                    raise CacheNotFound("设置中的路径没有找到可读取的破幕记录缓存。请检查路径或重新选择游戏存档目录。")
                raise CacheNotFound("还没有找到游戏记录缓存。请确认已安装《白银之城》，或到「导入数据」手动指定游戏存档目录。")
            candidates = scan_candidates(found)
            if not candidates:
                raise CacheNotFound("找到了游戏缓存，但里面还没有破幕记录痕迹。请先在游戏内打开「破幕记录」，等列表加载完成后再回来导入。")
            snapshot, _source = sync_from_candidates(candidates, self.client_factory)
            return self._official_import(snapshot, "cache", preserve_other_pools=True)

    def import_from_link(self, link: Any) -> dict[str, Any]:
        if not isinstance(link, str):
            raise GachaError("unsupported_link", "请粘贴一条完整的官方破幕记录链接。")
        # 安卓自动捕获拿到的是错误页整段文字：先取出并修复官方链接，再在进入网络客户端之前过白名单。
        link = normalize_official_link_input(link)
        with self.lock:
            try:
                snapshot = self.client_factory().import_from_link(link)
            except GachaError as error:
                # 仅补一条不含链接、签名或票据的时限线索，帮助区分旧错误页与提取错误。
                # 不根据未经官方承诺的 TTL 拦截：过期与否始终由官方响应决定。
                generated_at = official_link_timestamp(link)
                if generated_at is not None and error.code in {
                    "ticket_expired", "link_expired", "link_invalid",
                }:
                    age = max(0, int(time.time()) - generated_at)
                    note = f"补充线索：链接中的 timestamp 显示它生成于约 {age} 秒前。"
                    if age >= 90:
                        note += "短时记录凭证通常早已失效，不能通过刷新旧错误页来续期。"
                    error.hint = (note + " " + error.hint).strip()
                raise
            return self._official_import(snapshot, "link", preserve_other_pools=True)

    def import_direct(self) -> dict[str, Any]:
        """一键读取本机 Windows 官方缓存；五池完整快照成功后才一次性替换账簿。"""
        with self.lock:
            snapshot = self.direct_importer()
            return self._official_import(snapshot, "direct")

    def import_file(self, filename: Any, content: Any) -> dict[str, Any]:
        """把导出的 CSV / JSON 作为独立账簿保存；相同有序记录不会产生重复副本。"""
        parsed = parse_import_file(filename, content)
        rows = parsed["rows"]
        account_key = import_fingerprint(rows)
        with self.lock:
            existed = self.db.get_account(account_key) is not None
            self.db.replace_account(
                account_key=account_key,
                label=parsed["label"],
                kind="official",
                source="file",
                rows=rows,
            )
            account = self.db.get_account(account_key) or {}
            return {
                "ok": True,
                "account_key": account_key,
                "label": account.get("label", parsed["label"]),
                "pull_count": account.get("pull_count", len(rows)),
                "gold_count": account.get("gold_count", 0),
                "imported_pull_count": len(rows),
                "imported_gold_count": sum(1 for row in rows if int(row["level"]) >= 3),
                "pages": 0,
                "source": "file",
                "format": parsed["format"],
                "filename": parsed["filename"],
                "replaced": existed,
                "synced_at": account.get("updated_at", now_local()),
            }

    # ---------- 剪贴板记录页导入 ----------
    def clipboard_status(self) -> dict[str, Any]:
        return self.clipboard.status()

    def capture_clipboard(self) -> dict[str, Any]:
        """显式读取一次当前剪贴板；后台监听是主要方式，这里作为按钮备用。"""
        html = self.clipboard_reader()
        if not isinstance(html, str) or not html.strip():
            raise ClipboardError(
                "clipboard_empty",
                "没有在剪贴板里读到记录页。",
                "先在游戏「破幕记录」页按 Ctrl+A 全选，再按 Ctrl+C 复制整页，然后点击重新读取。",
            )
        page = parse_clipboard_html(html)
        result = self.clipboard.accept_page(page)
        return {"ok": True, "result": result, **self.clipboard.status()}

    def reset_clipboard(self) -> dict[str, Any]:
        self.clipboard.clear()
        return {"ok": True, **self.clipboard.status()}

    def import_clipboard(self) -> dict[str, Any]:
        with self.lock:
            rows, pages, skipped = self.clipboard.snapshot()
            if not rows:
                raise ClipboardError(
                    "clipboard_incomplete",
                    "还没有收齐任何一种破幕类型的全部记录页。",
                    "看下方进度条，把显示为收集中那一类的剩余页也复制进来；收齐一类就可以先导入。",
                )
            # 每个破幕类型各自是一份完整快照：本次收齐的类型更新自己的记录，
            # 尚未收齐的类型不写入，账簿里已经保存的其它类型原样保留。
            incoming_types = {row["pool_type"] for row in rows}
            previous_rows = self.db.get_rows("clipboard")
            preserved_rows = [
                {
                    "item_name": row["item_name"],
                    "item_type": row["item_type"],
                    "pool_type": row["pool_type"],
                    "occurred_at": row["occurred_at"],
                    "level": row["level"],
                }
                for row in previous_rows
                if row["pool_type"] not in incoming_types
            ]
            preserved_types = sorted({row["pool_type"] for row in preserved_rows})
            incoming_gold = sum(1 for row in rows if int(row["level"]) >= 3)
            merged_rows = sorted(
                [*preserved_rows, *rows],
                key=lambda row: row["occurred_at"],
            )
            self.db.replace_account(
                account_key="clipboard",
                label="剪贴板档案",
                kind="official",
                source="clipboard",
                rows=merged_rows,
            )
            account = self.db.get_account("clipboard") or {}
            notes = []
            if skipped:
                notes.append(f"尚未收齐的 {'、'.join(skipped)} 本次未带入")
            if preserved_types:
                notes.append(f"已保存的 {'、'.join(preserved_types)} 保持不动")
            note = f"本次收齐的类型已写入；{'；'.join(notes)}。" if notes else ""
            return {
                "ok": True,
                "account_key": "clipboard",
                "label": account.get("label", "剪贴板档案"),
                "pull_count": account.get("pull_count", len(merged_rows)),
                "gold_count": account.get("gold_count", 0),
                "imported_pull_count": len(rows),
                "imported_gold_count": incoming_gold,
                "imported_pools": sorted(incoming_types),
                "preserved_pools": preserved_types,
                "pages": pages,
                "source": "clipboard",
                "synced_at": account.get("updated_at", now_local()),
                "skipped_series": skipped,
                "note": note,
            }

    # ---------- 账簿管理 ----------
    def delete_account(self, account_key: str) -> dict[str, Any]:
        if not isinstance(account_key, str) or not account_key:
            raise SettingsError("没有指定要移除的账簿。")
        with self.lock:
            deleted = self.db.delete_account(account_key)
        return {"ok": True, "deleted": deleted}

    # ---------- 记录、导出与设置 ----------
    def records(
        self,
        account_key: str,
        *,
        scope: str = "gold",
        pool_type: str = "",
        query: str = "",
        limit: int = 100,
        offset: int = 0,
    ) -> dict[str, Any]:
        with self.lock:
            analysis, rows = self._analysis_for(account_key)
            if analysis is None:
                raise SettingsError("没有找到这个账簿，它可能已经被移除。")
            limit = max(1, min(int(limit), 300))
            offset = max(0, int(offset))
            if scope == "gold":
                items = filtered_gold_history(analysis, pool_type=pool_type, query=query)
                page = items[offset:offset + limit]
            else:
                needle = query.strip().lower()
                # 全部记录同样按实际抽取顺序从早到晚显示，序号 1…N 不随筛选跳号。
                filtered = [
                    {
                        **row,
                        "ordinal": ordinal,
                        "level_label": LEVEL_LABEL.get(int(row["level"]), "未知"),
                        "is_gold": int(row["level"]) >= 3,
                    }
                    for ordinal, row in enumerate(rows, 1)
                    if (not pool_type or row["pool_type"] == pool_type)
                    and (
                        not needle
                        or needle in row["item_name"].lower()
                        or needle in row["item_type"].lower()
                    )
                ]
                page = filtered[offset:offset + limit]
                items = filtered
            return {
                "account_key": account_key,
                "scope": "gold" if scope == "gold" else "all",
                "total": len(items),
                "offset": offset,
                "limit": limit,
                "items": page,
                "banners": [banner["pool_type"] for banner in analysis["banners"]],
            }

    def export(self, account_key: str, fmt: str = "json") -> tuple[str, str, str]:
        """返回 (MIME, 下载文件名, 内容)。内容不含任何凭证。"""
        with self.lock:
            account = self.db.get_account(account_key)
            analysis, rows = self._analysis_for(account_key)
            if account is None or analysis is None:
                raise SettingsError("没有找到这个账簿，它可能已经被移除。")
            prefix = f"pomu-observer-{account_key[:8]}"
            if fmt == "csv":
                return "text/csv; charset=utf-8", f"{prefix}.csv", to_csv(rows)
            bundle = {
                "schema": "silver-ledger/v2",
                "exported_at": now_local(),
                "account": {
                    "key": account["account_key"],
                    "label": account["label"],
                    "kind": account["kind"],
                },
                "source": "玩家主动导出",
                "rules": analysis["rules"],
                "summary": analysis["summary"],
                "quality_labels": {str(level): label for level, label in LEVEL_LABEL.items()},
                "pulls": [
                    {**row, "ordinal": ordinal, "quality": LEVEL_LABEL.get(int(row["level"]), "未知")}
                    for ordinal, row in enumerate(rows, 1)
                ],
                "gold_history": analysis["gold_history"],
            }
            return "application/json; charset=utf-8", f"{prefix}.json", json.dumps(bundle, ensure_ascii=False, indent=2)

    def save_settings(self, payload: Any) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise SettingsError("设置内容格式不正确。")
        if "rules" in payload:
            raise SettingsError("保底上限为内置固定口径，不再支持自行调整。")
        with self.lock:
            if "cache_dir" in payload:
                raw = payload.get("cache_dir")
                if raw is None or (isinstance(raw, str) and not raw.strip()):
                    self.db.set_setting("cache_dir", "")
                elif isinstance(raw, str):
                    value = raw.strip().strip('"')
                    if len(value) > 2000:
                        raise SettingsError("缓存路径过长，请填写游戏安装目录或 Saved 文件夹。")
                    resolved = find_cache_root(Path(value).expanduser())
                    if not resolved:
                        raise SettingsError("这个路径下没有找到破幕记录的缓存。请填写游戏安装目录、Saved 文件夹或 Cache_Data。")
                    self.db.set_setting("cache_dir", str(resolved))
                else:
                    raise SettingsError("缓存路径格式不正确。")
        return {"ok": True, "message": "缓存路径已保存。"}

    # ---------- 更新提醒 ----------
    def check_updates(self, manual: bool = False) -> dict[str, Any]:
        if not isinstance(manual, bool):
            raise SettingsError("更新检查参数格式不正确。")
        return self.update_checker.check(manual=manual)

    def save_update_settings(self, payload: Any) -> dict[str, Any]:
        if not isinstance(payload, dict) or not isinstance(payload.get("auto_check"), bool):
            raise SettingsError("自动检查更新的设置格式不正确。")
        self.update_checker.set_auto_check(payload["auto_check"])
        return self.update_checker.status()
