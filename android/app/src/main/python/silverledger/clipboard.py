"""读取游戏「破幕记录」页的剪贴板内容，按页收集并在收齐后生成导入快照。

这里不登录、不调用游戏接口，也不保存剪贴板原文。浏览器复制表格时会在
HTML Format 里保留品质色对应的 class，正好与官方页面使用的 class 一致。
"""

from __future__ import annotations

import ctypes
import os
import re
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser
from typing import Any, Callable


LEVEL_BY_CLASS = {
    "normal": 0,
    "purple": 1,
    "purple-up": 2,
    "yellow": 3,
    "yellow-up": 4,
}
_COLUMN_KEYS = {
    "col-type": "item_type",
    "col-name": "item_name",
    "col-pool": "pool_type",
    "col-date": "occurred_at",
}
_COLUMN_CLASSES = tuple(_COLUMN_KEYS)
_PAGE_RE = re.compile(r"(?<!\d)(\d{1,3})\s*/\s*(\d{1,3})(?!\d)")
_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
MAX_HTML_BYTES = 16 * 1024 * 1024


class ClipboardError(ValueError):
    """剪贴板里没有可用的记录页，或页面格式不完整。"""

    def __init__(self, code: str, message: str, hint: str = ""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message, "hint": self.hint}


def _clean(text: str) -> str:
    return " ".join(text.replace("\u200b", "").split())


class _RecordHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._stack: list[str] = []
        self._all_text: list[str] = []
        self._row_depth: int | None = None
        self._row: dict[str, str] = {}
        self._quality: str | None = None
        self._col_key: str | None = None
        self._col_depth: int | None = None
        self._buf: list[str] = []
        self.rows: list[dict[str, Any]] = []
        self.malformed_rows = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in _VOID_TAGS:
            return
        classes = set(next((value for name, value in attrs if name.lower() == "class"), "") .split())
        self._stack.append(tag)
        depth = len(self._stack)
        if self._row_depth is None:
            if "table-row" in classes:
                self._row_depth = depth
                self._row = {}
                self._quality = None
            return
        if self._col_key is None:
            for column in _COLUMN_CLASSES:
                if column in classes:
                    self._col_key = column
                    self._col_depth = depth
                    self._buf = []
                    break
        if self._col_key == "col-name" and self._quality is None:
            for name in LEVEL_BY_CLASS:
                if name in classes:
                    self._quality = name
                    break

    def handle_data(self, data: str) -> None:
        if self._row_depth is None:
            if not any(tag in {"script", "style"} for tag in self._stack):
                self._all_text.append(data)
        elif self._col_key is not None:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if not self._stack:
            return
        self._stack.pop()
        depth = len(self._stack) + 1
        if self._row_depth is None:
            return
        if self._col_key is not None and depth == self._col_depth:
            self._row[self._col_key] = _clean("".join(self._buf))
            self._col_key = None
            self._col_depth = None
            self._buf = []
        if depth == self._row_depth and self._col_key is None:
            values = [self._row.get(column, "") for column in _COLUMN_CLASSES]
            if not all(values) or self._quality not in LEVEL_BY_CLASS:
                self.malformed_rows += 1
            else:
                kind, name, pool, date = values
                try:
                    parsed = datetime.strptime(date, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    self.malformed_rows += 1
                else:
                    self.rows.append(
                        {
                            "item_type": kind[:60],
                            "item_name": name[:160],
                            "pool_type": pool[:80],
                            "occurred_at": parsed.strftime("%Y-%m-%d %H:%M:%S"),
                            "level": LEVEL_BY_CLASS[self._quality],
                        }
                    )
            self._row_depth = None
            self._row = {}
            self._quality = None


@dataclass(frozen=True)
class ClipboardPage:
    page: int
    total_pages: int
    rows: tuple[dict[str, Any], ...]
    pool_types: tuple[str, ...]

    @property
    def label(self) -> str:
        return " / ".join(self.pool_types)


def looks_like_record(html: str) -> bool:
    """先做便宜的初筛，不让普通剪贴板内容触发记录页解析或错误提示。"""
    return "破幕" in html and "table-row" in html and "col-name" in html


def parse_clipboard_html(html: str) -> ClipboardPage:
    """解析一页记录；只取五列文本、品质 class、页码，丢弃其余 HTML。"""
    if not isinstance(html, str) or not html.strip():
        raise ClipboardError(
            "clipboard_empty",
            "剪贴板里没有找到可用的破幕记录页。",
            "先在游戏「破幕记录」里按 Ctrl+A，再按 Ctrl+C；回到这里就会自动收录这一页。",
        )
    parser = _RecordHTMLParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        raise ClipboardError("clipboard_format_changed", "无法解析剪贴板里的记录页。", "请在游戏记录页重新全选并复制；不要复制聊天或网页内容。") from None
    visible = _clean(" ".join(parser._all_text))
    if not looks_like_record(html) or not parser.rows and not parser.malformed_rows:
        raise ClipboardError(
            "clipboard_not_record",
            "当前剪贴板里不是「破幕记录」页面。",
            "回到游戏「破幕记录」页，等表格显示出来后按 Ctrl+A，再按 Ctrl+C。",
        )
    if parser.malformed_rows:
        raise ClipboardError(
            "clipboard_format_changed",
            "这一页的记录格式不完整，本次没有收录。",
            "请重新复制整页，确保包含类型、名称、破幕类型、时间和品质颜色；如果游戏刚更新过界面，请保留这一页截图反馈。",
        )
    if not 1 <= len(parser.rows) <= 200:
        raise ClipboardError("clipboard_format_changed", "这一页的记录条数看起来不正确，本次没有收录。", "请只复制记录表格所在的一页，不要复制多页或其它内容。")
    page_numbers = list(_PAGE_RE.finditer(visible))
    if not page_numbers:
        raise ClipboardError("clipboard_page_missing", "没有读到记录页的页码，本次没有收录。", "请从表格顶部一直选到页码所在位置，再按 Ctrl+C。")
    page, total = (int(value) for value in page_numbers[-1].groups())
    if not (1 <= page <= total <= 200):
        raise ClipboardError("clipboard_page_missing", "这一页的页码看起来不正确，本次没有收录。", "请在游戏记录页重新全选并复制当前页。")
    pools = tuple(sorted({row["pool_type"] for row in parser.rows}))
    if len(pools) != 1:
        raise ClipboardError("clipboard_mixed_pools", "这一页混有多种破幕类型，本次没有收录。", "请切到一种破幕类型后单独复制；破幕观测站会按类型分别收齐。")
    return ClipboardPage(page=page, total_pages=total, rows=tuple(parser.rows), pool_types=pools)


@dataclass
class _SeriesState:
    total_pages: int
    pages: dict[int, tuple[dict[str, Any], ...]] = field(default_factory=dict)


def _row_signature(rows: tuple[dict[str, Any], ...]) -> tuple[tuple[str, str, str, str, int], ...]:
    return tuple(
        (row["item_type"], row["item_name"], row["pool_type"], row["occurred_at"], int(row["level"]))
        for row in rows
    )


class ClipboardCollector:
    """线程安全的会话内暂存区；只有完整收齐的类型才会被导入账簿。"""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._series: dict[tuple[str, ...], _SeriesState] = {}
        self._last_event: dict[str, str] | None = None

    def _event(self, kind: str, message: str, hint: str = "") -> None:
        self._last_event = {
            "kind": kind,
            "message": message,
            "hint": hint,
            "at": datetime.now().strftime("%H:%M:%S"),
        }

    def note_error(self, error: ClipboardError) -> None:
        with self._lock:
            self._event("error", error.message, error.hint)

    def accept_page(self, page: ClipboardPage) -> str:
        context = tuple(page.pool_types)
        label = page.label
        incoming = tuple(dict(row) for row in page.rows)
        with self._lock:
            series = self._series.get(context)
            reset = False
            if series is not None and series.total_pages != page.total_pages:
                series = _SeriesState(total_pages=page.total_pages)
                self._series[context] = series
                reset = True
                self._event("reset", f"「{label}」的分页已变化（现在共 {page.total_pages} 页），已清空这一类进度。", "请从最新第 1 页开始重新复制。")
            elif series is None:
                series = _SeriesState(total_pages=page.total_pages)
                self._series[context] = series
            assert series is not None
            previous = series.pages.get(page.page)
            if previous is not None:
                if _row_signature(previous) == _row_signature(incoming):
                    self._event("duplicate", f"「{label}」第 {page.page}/{series.total_pages} 页已经收录，无需重复复制。")
                    return "duplicate"
                series.pages.clear()
                reset = True
                self._event("reset", f"「{label}」第 {page.page} 页的内容发生了变化，已清空这一类进度。", "请从最新第 1 页开始重新复制。")
            series.pages[page.page] = incoming
            count = len(series.pages)
            if reset:
                return "reset"
            if count == series.total_pages and all(index in series.pages for index in range(1, series.total_pages + 1)):
                self._event("complete", f"已收齐「{label}」全部 {series.total_pages} 页，可以导入并分析了。")
                return "complete"
            self._event("page_added", f"已记下「{label}」第 {page.page}/{series.total_pages} 页（已收 {count}/{series.total_pages} 页）。")
            return "page_added"

    def clear(self) -> None:
        with self._lock:
            self._series.clear()
            self._event("reset", "已清空本次收集进度，账簿里的数据不受影响。")

    def status(self) -> dict[str, Any]:
        with self._lock:
            series_list: list[dict[str, Any]] = []
            complete_pages = 0
            ready_rows = 0
            ready_gold = 0
            ready = False
            for context in sorted(self._series):
                series = self._series[context]
                total = series.total_pages
                missing = [index for index in range(1, total + 1) if index not in series.pages]
                complete = not missing and total > 0
                row_count = sum(len(rows) for rows in series.pages.values())
                gold_count = sum(1 for rows in series.pages.values() for row in rows if int(row["level"]) >= 3)
                series_list.append(
                    {
                        "label": " / ".join(context),
                        "collected_pages": len(series.pages),
                        "total_pages": total,
                        "complete": complete,
                        "row_count": row_count,
                        "gold_count": gold_count,
                        "missing_pages": missing[:30],
                        "missing_count": len(missing),
                    }
                )
                if complete:
                    ready = True
                    complete_pages += total
                    ready_rows += row_count
                    ready_gold += gold_count
            return {
                "ready": ready,
                "series": series_list,
                "complete_pages": complete_pages,
                "row_count": ready_rows,
                "gold_count": ready_gold,
                "last_event": dict(self._last_event) if self._last_event else None,
            }

    def snapshot(self) -> tuple[list[dict[str, Any]], int, list[str]]:
        """返回 (由旧到新的行, 完整页数, 尚未收齐的类型名)。"""
        with self._lock:
            all_rows: list[dict[str, Any]] = []
            pages = 0
            skipped: list[str] = []
            for context in sorted(self._series):
                series = self._series[context]
                total = series.total_pages
                if len(series.pages) != total or any(index not in series.pages for index in range(1, total + 1)):
                    skipped.append(" / ".join(context))
                    continue
                display_order: list[dict[str, Any]] = []
                for index in range(1, total + 1):
                    display_order.extend(series.pages[index])
                # 游戏记录页第 1 页在最新端；接口/账簿约定为旧→新。同一次十连的时间可能完全相同，绝不据此去重。
                all_rows.extend(reversed(display_order))
                pages += total
            all_rows.sort(key=lambda row: row["occurred_at"])
            return [dict(row) for row in all_rows], pages, skipped


# ---------- Windows 剪贴板读取（只读原生 HTML Format） ----------
def _extract_html_fragment(raw: bytes) -> str:
    start_match = re.search(rb"StartFragment:(\d+)", raw[:4096])
    end_match = re.search(rb"EndFragment:(\d+)", raw[:4096])
    if start_match and end_match:
        start, end = int(start_match.group(1)), int(end_match.group(1))
        if 0 <= start <= end <= len(raw):
            raw = raw[start:end]
    return raw.decode("utf-8", errors="replace").rstrip("\x00")


if os.name == "nt":
    from ctypes import wintypes

    class _WindowsClipboardReader:
        def __init__(self) -> None:
            self.user32 = ctypes.WinDLL("user32", use_last_error=True)
            self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            self.user32.OpenClipboard.argtypes = [wintypes.HWND]
            self.user32.OpenClipboard.restype = wintypes.BOOL
            self.user32.CloseClipboard.restype = wintypes.BOOL
            self.user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
            self.user32.RegisterClipboardFormatW.restype = wintypes.UINT
            self.user32.GetClipboardData.argtypes = [wintypes.UINT]
            self.user32.GetClipboardData.restype = wintypes.HANDLE
            self.user32.GetClipboardSequenceNumber.restype = wintypes.DWORD
            self.kernel32.GlobalLock.argtypes = [wintypes.HANDLE]
            self.kernel32.GlobalLock.restype = ctypes.c_void_p
            self.kernel32.GlobalUnlock.argtypes = [wintypes.HANDLE]
            self.kernel32.GlobalUnlock.restype = wintypes.BOOL
            self.kernel32.GlobalSize.argtypes = [wintypes.HANDLE]
            self.kernel32.GlobalSize.restype = ctypes.c_size_t
            self.html_format = int(self.user32.RegisterClipboardFormatW("HTML Format"))

        def sequence_number(self) -> int:
            return int(self.user32.GetClipboardSequenceNumber())

        def read_html(self) -> str | None:
            if not self.html_format:
                return None
            for _ in range(6):
                if not self.user32.OpenClipboard(None):
                    time.sleep(0.015)
                    continue
                try:
                    handle = self.user32.GetClipboardData(self.html_format)
                    if not handle:
                        return None
                    size = int(self.kernel32.GlobalSize(handle))
                    if not 0 < size <= MAX_HTML_BYTES:
                        return None
                    pointer = self.kernel32.GlobalLock(handle)
                    if not pointer:
                        return None
                    try:
                        raw = ctypes.string_at(pointer, size)
                    finally:
                        self.kernel32.GlobalUnlock(handle)
                finally:
                    self.user32.CloseClipboard()
                return _extract_html_fragment(raw)
            return None

    _windows_reader: _WindowsClipboardReader | None = None
    _reader_lock = threading.Lock()

    def _get_reader() -> _WindowsClipboardReader:
        global _windows_reader
        with _reader_lock:
            if _windows_reader is None:
                _windows_reader = _WindowsClipboardReader()
            return _windows_reader

    def clipboard_sequence_number() -> int:
        return _get_reader().sequence_number()

    def read_clipboard_html() -> str | None:
        return _get_reader().read_html()

else:
    def clipboard_sequence_number() -> int:
        return 0

    def read_clipboard_html() -> str | None:
        return None


def clipboard_available() -> bool:
    return os.name == "nt"


class ClipboardWatcher:
    """后台监听剪贴板变化，只把完整的破幕记录页交给收集器。"""

    def __init__(
        self,
        collector: ClipboardCollector,
        *,
        reader: Callable[[], str | None] = read_clipboard_html,
        sequence_number: Callable[[], int] = clipboard_sequence_number,
        poll_interval: float = 0.25,
    ) -> None:
        self.collector = collector
        self.reader = reader
        self.sequence_number = sequence_number
        self.poll_interval = poll_interval
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._last_sequence: int | None = None

    def start(self) -> bool:
        if not clipboard_available():
            return False
        if self._thread is not None and self._thread.is_alive():
            return True
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="silver-ledger-clipboard", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)

    def poll_once(self) -> str | None:
        sequence = self.sequence_number()
        if sequence == self._last_sequence:
            return None
        html = self.reader()
        if html is None:
            return None
        self._last_sequence = sequence
        if not looks_like_record(html):
            return None
        try:
            page = parse_clipboard_html(html)
        except ClipboardError as error:
            self.collector.note_error(error)
            return "error"
        return self.collector.accept_page(page)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.poll_once()
            except Exception as error:  # 剪贴板被别的程序占用不能拖垮本地服务
                if os.environ.get("SILVER_LEDGER_DEBUG"):
                    print(f"[silver-ledger] clipboard watcher: {type(error).__name__}", file=sys.stderr)
            self._stop.wait(self.poll_interval)
