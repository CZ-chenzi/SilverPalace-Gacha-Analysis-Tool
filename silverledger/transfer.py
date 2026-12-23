"""导入由破幕观测站导出的 CSV / JSON 记录文件。

文件内容先在内存中完整校验，全部通过后才交给数据库原子写入；错误提示不回显
文件正文。导入只保留分析所需的抽卡事实，不恢复下载链接、令牌或浏览器信息。
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any


MAX_IMPORT_CHARS = 4 * 1024 * 1024
MAX_IMPORT_ROWS = 100_000
FILE_LABEL_SUFFIX = " · 导入"


class ImportFileError(ValueError):
    """用户选择的 CSV / JSON 无法安全导入。"""

    def __init__(self, message: str, hint: str = ""):
        super().__init__(message)
        self.code = "invalid_import_file"
        self.message = message
        self.hint = hint


def _fail(message: str, hint: str = "") -> None:
    raise ImportFileError(message, hint)


_QUALITY_LEVELS = {
    "三星": 0,
    "四星": 1,
    "常驻五星": 3,
    "限定五星": 4,
    # 兼容早期版本导出的品质名称。
    "普通": 0,
    "紫色": 1,
    "紫色·标记": 2,
    "紫色-标记": 2,
    "金色": 3,
    "金色·标记": 4,
    "金色-标记": 4,
}
_LABEL_LEVELS = {0: "三星", 1: "四星", 2: "四星", 3: "常驻五星", 4: "限定五星"}
_REQUIRED_CSV_COLUMNS = ("物品类型", "名称", "破幕类型", "品质", "破幕时间")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")


def _clean_text(value: Any, what: str, limit: int) -> str:
    if not isinstance(value, str):
        _fail(f"{what}格式不正确。")
    value = value.strip()
    if not value:
        _fail(f"{what}不能为空。")
    if len(value) > limit:
        _fail(f"{what}过长（最多 {limit} 个字符）。")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        _fail(f"{what}包含不支持的控制字符。")
    return value


def _clean_time(value: Any, where: str) -> str:
    if not isinstance(value, str):
        _fail(f"{where}的破幕时间格式不正确。")
    value = value.strip()
    if not _DATE_RE.match(value):
        _fail(f"{where}的破幕时间应为 YYYY-MM-DD HH:MM:SS。")
    try:
        datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        _fail(f"{where}的破幕时间不是有效日期。")
    return value


def _quality_to_level(value: Any, where: str) -> int:
    if not isinstance(value, str):
        _fail(f"{where}的品质不正确。")
    label = value.strip()
    if label not in _QUALITY_LEVELS:
        _fail(f"{where}的品质无法识别。", "可用品质：三星、四星、常驻五星、限定五星。")
    return _QUALITY_LEVELS[label]


def _parse_level(value: Any, quality: Any, where: str) -> int:
    if value is None or value == "":
        return _quality_to_level(quality, where)
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 4:
        _fail(f"{where}的品质等级不正确。")
    if quality not in (None, ""):
        by_label = _quality_to_level(quality, where)
        if _LABEL_LEVELS[value] != _LABEL_LEVELS[by_label]:
            _fail(f"{where}的品质与等级不一致。")
    # 两种旧四星档位在界面与分析中已合并，导入后统一为同一规范等级。
    return 1 if value == 2 else value


def _parse_seq(value: Any, where: str) -> int:
    if isinstance(value, bool):
        _fail(f"{where}的序号不正确。")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
    else:
        _fail(f"{where}的序号不正确。")
    if number < 1:
        _fail(f"{where}的序号必须从 1 开始。")
    return number


def _finish_rows(numbered: list[tuple[int, dict[str, Any]]]) -> list[dict[str, Any]]:
    if not numbered:
        _fail("文件里没有可导入的抽卡记录。", "请选择由破幕观测站导出的 CSV 或 JSON 文件。")
    if len(numbered) > MAX_IMPORT_ROWS:
        _fail(f"记录过多，单次最多导入 {MAX_IMPORT_ROWS} 条。")
    numbered.sort(key=lambda pair: pair[0])
    return [row for _, row in numbered]


def _parse_csv(text: str) -> list[dict[str, Any]]:
    if "\x00" in text:
        _fail("CSV 文件格式不正确。")
    try:
        table = list(csv.reader(io.StringIO(text, newline="")))
    except csv.Error:
        _fail("CSV 文件无法解析，请确认文件没有损坏。")
    if not table:
        _fail("CSV 文件是空的。")

    headers = [cell.strip().lstrip("\ufeff") for cell in table[0]]
    if len(set(headers)) != len(headers) or any(not header for header in headers):
        _fail("CSV 表头不正确，请使用破幕观测站导出的原始文件。")
    missing = [column for column in _REQUIRED_CSV_COLUMNS if column not in headers]
    if missing:
        _fail("CSV 缺少所需的列。", "缺少：" + "、".join(missing) + "。")
    positions = {name: index for index, name in enumerate(headers)}
    data_rows = table[1:]
    if len(data_rows) > MAX_IMPORT_ROWS + 1:
        _fail(f"记录过多，单次最多导入 {MAX_IMPORT_ROWS} 条。")

    numbered: list[tuple[int, dict[str, Any]]] = []
    seen_seq: set[int] = set()
    has_seq = "序号" in positions
    for row_number, cells in enumerate(data_rows, 2):
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) > len(headers) and any(cell.strip() for cell in cells[len(headers):]):
            _fail(f"CSV 第 {row_number} 行的列数多于表头。")
        where = f"CSV 第 {row_number} 行"

        def cell(name: str) -> str:
            index = positions[name]
            return cells[index] if index < len(cells) else ""

        seq = _parse_seq(cell("序号"), where) if has_seq else row_number - 1
        if seq in seen_seq:
            _fail(f"{where}的序号重复。", "请保留每条记录唯一的序号。")
        seen_seq.add(seq)
        level = _quality_to_level(cell("品质"), where)
        numbered.append(
            (
                seq,
                {
                    "item_name": _clean_text(cell("名称"), f"{where}的「名称」", 120),
                    "item_type": _clean_text(cell("物品类型"), f"{where}的「物品类型」", 30),
                    "pool_type": _clean_text(cell("破幕类型"), f"{where}的「破幕类型」", 40),
                    "occurred_at": _clean_time(cell("破幕时间"), where),
                    "level": level,
                },
            )
        )
    return _finish_rows(numbered)


def _parse_json(text: str) -> tuple[list[dict[str, Any]], str | None]:
    try:
        bundle = json.loads(text)
    except json.JSONDecodeError:
        _fail("JSON 文件无法解析，请确认文件没有损坏。")
    if not isinstance(bundle, dict) or bundle.get("schema") != "silver-ledger/v2":
        _fail("这不是破幕观测站导出的 JSON 文件。", "请选择由本工具导出的 JSON 备份。")
    pulls = bundle.get("pulls")
    if not isinstance(pulls, list):
        _fail("JSON 文件缺少抽卡记录列表。")
    if len(pulls) > MAX_IMPORT_ROWS:
        _fail(f"记录过多，单次最多导入 {MAX_IMPORT_ROWS} 条。")

    numbered: list[tuple[int, dict[str, Any]]] = []
    seen_seq: set[int] = set()
    for index, raw in enumerate(pulls, 1):
        where = f"JSON 第 {index} 条记录"
        if not isinstance(raw, dict):
            _fail(f"{where}格式不正确。")
        seq = _parse_seq(raw.get("seq", index), where)
        if seq in seen_seq:
            _fail(f"{where}的序号重复。", "请保留每条记录唯一的序号。")
        seen_seq.add(seq)
        numbered.append(
            (
                seq,
                {
                    "item_name": _clean_text(raw.get("item_name"), f"{where}的「名称」", 120),
                    "item_type": _clean_text(raw.get("item_type"), f"{where}的「物品类型」", 30),
                    "pool_type": _clean_text(raw.get("pool_type"), f"{where}的「破幕类型」", 40),
                    "occurred_at": _clean_time(raw.get("occurred_at"), where),
                    "level": _parse_level(raw.get("level"), raw.get("quality"), where),
                },
            )
        )

    account = bundle.get("account")
    label = None
    if isinstance(account, dict) and isinstance(account.get("label"), str):
        candidate = account["label"].strip()
        if candidate and len(candidate) <= 60 and not any(ord(ch) < 32 or ord(ch) == 127 for ch in candidate):
            label = candidate
    return _finish_rows(numbered), label


def _file_name(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        _fail("没有选中要导入的文件。")
    name = value.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not name or len(name) > 180 or any(ord(ch) < 32 or ord(ch) == 127 for ch in name):
        _fail("文件名不正确。")
    return name


def _display_label(base: str) -> str:
    base = base.strip()
    if base.lower().endswith(".csv") or base.lower().endswith(".json"):
        base = PurePosixPath(base).stem
    # 重复导入自己导出的 JSON 时，不再层层追加“· 导入”。
    while base.endswith(FILE_LABEL_SUFFIX):
        base = base[: -len(FILE_LABEL_SUFFIX)].rstrip()
    base = base[:36].strip() or "导入档案"
    return base + FILE_LABEL_SUFFIX


def parse_import_file(filename: Any, text: Any) -> dict[str, Any]:
    """校验并规范化导出文件；不会访问网络或写数据库。"""
    name = _file_name(filename)
    suffix = PurePosixPath(name).suffix.lower()
    if suffix not in {".csv", ".json"}:
        _fail("仅支持导入 .csv 或 .json 文件。")
    if not isinstance(text, str) or not text.strip():
        _fail("文件是空的。", "请选择由破幕观测站导出的 CSV 或 JSON 文件。")
    if len(text) > MAX_IMPORT_CHARS:
        _fail("文件过大，无法导入。", "请确认文件是破幕观测站导出的记录备份。")

    if suffix == ".csv":
        rows = _parse_csv(text.lstrip("\ufeff"))
        fmt = "csv"
        base = PurePosixPath(name).stem
    else:
        rows, account_label = _parse_json(text.lstrip("\ufeff"))
        fmt = "json"
        base = account_label or PurePosixPath(name).stem
    return {
        "format": fmt,
        "filename": name,
        "label": _display_label(base),
        "rows": rows,
    }


def import_fingerprint(rows: list[dict[str, Any]]) -> str:
    """相同的有序抽卡事实生成同一个导入账簿标识，重复导入不会新增副本。"""
    canonical = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "file-" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
