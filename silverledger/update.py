"""检查 GitHub 上的新版本：只读取公开清单并提醒，不下载或执行安装包。"""

from __future__ import annotations

import json
import re
import threading
import time
from datetime import date, datetime, timezone
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from . import __version__


REPOSITORY = "CZ-chenzi/SilverPalace-Gacha-Analysis-Tool"
MANIFEST_URL = f"https://raw.githubusercontent.com/{REPOSITORY}/main/release/update.json"
LATEST_RELEASE_API_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
RELEASES_URL = f"https://github.com/{REPOSITORY}/releases"
UPDATE_SCHEMA = "silver-ledger-update/v1"
CHECK_INTERVAL_SECONDS = 24 * 60 * 60
RETRY_INTERVAL_SECONDS = 4 * 60 * 60
REQUEST_TIMEOUT_SECONDS = 5.0
MAX_MANIFEST_BYTES = 256 * 1024
MAX_API_BYTES = 1024 * 1024
CACHE_SETTING = "update_cache_v1"
AUTO_CHECK_SETTING = "update_auto_check"

PLATFORM_ASSETS = {
    "windows-x64": "PomuObserver-{version}-windows-x64.exe",
    "android": "PomuObserver-{version}-android.apk",
}
_VERSION_RE = re.compile(r"^(\d{2})-(\d{2})(\d{2})$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class UpdateError(ValueError):
    """更新服务或更新清单不可用；文案可以直接展示给玩家。"""


def release_date(value: Any) -> date:
    """解析对外日期版本号，例如 ``26-1227`` → 2026-12-27。"""
    if not isinstance(value, str):
        raise ValueError("version must be a string")
    matched = _VERSION_RE.fullmatch(value)
    if not matched:
        raise ValueError("invalid version")
    year, month, day = matched.groups()
    return date(2000 + int(year), int(month[:2]), int(day))


def is_newer_version(candidate: Any, current: Any = __version__) -> bool:
    try:
        return release_date(candidate) > release_date(current)
    except ValueError:
        return False


def _validated_version(value: Any, *, source: str = "更新清单") -> str:
    try:
        release_date(value)
    except ValueError:
        raise UpdateError(f"{source}中的版本号无效。") from None
    return str(value)


def _official_url(value: Any, *, version: str, filename: str = "") -> str:
    """只接受本仓库 GitHub 发布页上的 HTTPS 地址。"""
    if not isinstance(value, str) or not value or len(value) > 500:
        raise UpdateError("更新清单中的下载地址无效。")
    try:
        parsed = urlsplit(value)
    except ValueError:
        raise UpdateError("更新清单中的下载地址无效。") from None
    if (
        parsed.scheme != "https"
        or parsed.netloc != "github.com"
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise UpdateError("更新清单中的下载地址不是本项目的 GitHub 发布页。")
    if filename:
        expected = f"/{REPOSITORY}/releases/download/{version}/{filename}"
    else:
        expected = f"/{REPOSITORY}/releases/tag/{version}"
    if parsed.path != expected:
        raise UpdateError("更新清单中的下载地址与版本或文件名不匹配。")
    return value


def _plain_note(value: Any, limit: int = 180) -> str:
    if not isinstance(value, str):
        raise UpdateError("更新说明格式不正确。")
    text = " ".join(value.split())
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def _normalize_notes(value: Any) -> list[str]:
    if not isinstance(value, list) or not 1 <= len(value) <= 8:
        raise UpdateError("更新清单中的更新说明格式不正确。")
    notes = [_plain_note(note) for note in value]
    if any(not note for note in notes):
        raise UpdateError("更新清单中的更新说明不能为空。")
    return notes


def normalize_manifest(payload: Any, *, require_integrity: bool = False) -> dict[str, Any]:
    """校验并只保留界面需要的字段；远端内容从不直接当作 HTML 使用。"""
    if not isinstance(payload, dict):
        raise UpdateError("更新清单格式不正确。")
    if payload.get("schema") != UPDATE_SCHEMA:
        raise UpdateError("更新清单版本不受支持。")
    version = _validated_version(payload.get("version"))
    notes = _normalize_notes(payload.get("notes"))
    release_url = _official_url(payload.get("release_url"), version=version)
    downloads = payload.get("downloads")
    if not isinstance(downloads, dict):
        raise UpdateError("更新清单缺少安装包信息。")
    result: dict[str, Any] = {
        "schema": UPDATE_SCHEMA,
        "version": version,
        "published_at": str(payload.get("published_at") or "")[:40],
        "release_url": release_url,
        "notes": notes,
        "downloads": {},
    }
    for platform, template in PLATFORM_ASSETS.items():
        item = downloads.get(platform)
        if not isinstance(item, dict):
            raise UpdateError(f"更新清单缺少 {platform} 安装包信息。")
        filename = template.format(version=version)
        if item.get("filename") != filename:
            raise UpdateError("更新清单中的安装包文件名不正确。")
        url = _official_url(item.get("url"), version=version, filename=filename)
        size = item.get("size")
        if isinstance(size, bool) or not isinstance(size, int) or not 0 < size <= 2 * 1024 * 1024 * 1024:
            raise UpdateError("更新清单中的安装包大小不正确。")
        download: dict[str, Any] = {"url": url, "filename": filename, "size": size}
        digest = item.get("sha256")
        if digest is not None:
            if not isinstance(digest, str) or not _SHA256_RE.fullmatch(digest):
                raise UpdateError("更新清单中的 SHA-256 格式不正确。")
            download["sha256"] = digest
        elif require_integrity:
            raise UpdateError("更新清单缺少安装包 SHA-256。")
        code = item.get("version_code")
        if code is not None:
            if platform != "android" or isinstance(code, bool) or not isinstance(code, int) or code < 1:
                raise UpdateError("更新清单中的 Android 构建号不正确。")
            download["version_code"] = code
        elif require_integrity and platform == "android":
            raise UpdateError("更新清单缺少 Android 构建号。")
        result["downloads"][platform] = download
    return result


def parse_manifest(payload: Any) -> dict[str, Any]:
    """发布用 update.json 的严格校验；必须带文件校验值和 Android 构建号。"""
    return normalize_manifest(payload, require_integrity=True)


def notes_from_markdown(markdown: str, limit: int = 5) -> list[str]:
    """从发布说明提取纯文本摘要，供更新提示卡展示。"""
    notes: list[str] = []
    for raw in markdown.splitlines():
        line = raw.strip()
        if (
            not line
            or line.startswith("#")
            or line.startswith("|")
            or line.startswith("```")
            or line.startswith("<")
            or line.startswith("发布附件")
            or not line.strip("-*_ ")
        ):
            continue
        line = re.sub(r"^[-*]\s+", "", line)
        line = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", line)
        line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
        line = line.replace("**", "").replace("`", "").strip()
        if line:
            notes.append(_plain_note(line))
        if len(notes) >= limit:
            break
    if not notes:
        raise UpdateError("发布说明中没有可用于更新提示的文字。")
    return notes


def manifest_from_github_release(payload: Any) -> dict[str, Any]:
    """把 GitHub ``releases/latest`` 响应转换成与 update.json 相同的结构。"""
    if not isinstance(payload, dict):
        raise UpdateError("更新服务返回了无法识别的数据。")
    if payload.get("draft") or payload.get("prerelease"):
        raise UpdateError("更新服务没有返回正式版本。")
    tag = payload.get("tag_name")
    version = _validated_version(tag[1:] if isinstance(tag, str) and tag.startswith("v") else tag, source="更新服务")
    assets = payload.get("assets")
    if not isinstance(assets, list):
        raise UpdateError("更新服务没有返回安装包信息。")
    downloads: dict[str, Any] = {}
    for platform, template in PLATFORM_ASSETS.items():
        filename = template.format(version=version)
        found = next((asset for asset in assets if isinstance(asset, dict) and asset.get("name") == filename), None)
        if not found:
            raise UpdateError("最新版本还没有上传全部安装包。")
        item: dict[str, Any] = {
            "filename": filename,
            "url": found.get("browser_download_url"),
            "size": found.get("size"),
        }
        digest = found.get("digest")
        if isinstance(digest, str) and digest.startswith("sha256:"):
            item["sha256"] = digest[7:]
        downloads[platform] = item
    try:
        notes = notes_from_markdown(str(payload.get("body") or ""))
    except UpdateError:
        notes = [f"发现新版本 {version}，欢迎查看更新说明。"]
    html_url = payload.get("html_url")
    return normalize_manifest(
        {
            "schema": UPDATE_SCHEMA,
            "version": version,
            "published_at": payload.get("published_at") or "",
            "release_url": html_url,
            "notes": notes,
            "downloads": downloads,
        }
    )


def _fetch_json(url: str, limit: int) -> Any:
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": f"SilverLedger/{__version__} update-check",
            "Cache-Control": "no-cache",
        },
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            raw_length = response.headers.get("Content-Length")
            if raw_length:
                try:
                    if int(raw_length) > limit:
                        raise UpdateError("更新信息过大，已忽略。")
                except ValueError:
                    pass
            raw = response.read(limit + 1)
    except UpdateError:
        raise
    except HTTPError:
        raise
    except (URLError, TimeoutError, OSError):
        raise UpdateError("暂时无法连接更新服务，请检查网络后再试。") from None
    if len(raw) > limit:
        raise UpdateError("更新信息过大，已忽略。")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise UpdateError("更新服务返回了无法识别的数据。") from None


def fetch_latest_manifest() -> dict[str, Any]:
    """先读静态清单（不占 GitHub API 配额），不可用时再回退到 Release API。"""
    first_error: UpdateError
    try:
        return parse_manifest(_fetch_json(MANIFEST_URL, MAX_MANIFEST_BYTES))
    except HTTPError as error:
        first_error = UpdateError(f"更新服务返回 HTTP {error.code}，请稍后再试。")
    except UpdateError as error:
        first_error = error
    try:
        return manifest_from_github_release(_fetch_json(LATEST_RELEASE_API_URL, MAX_API_BYTES))
    except HTTPError as error:
        raise UpdateError(f"更新服务返回 HTTP {error.code}，请稍后再试。") from None
    except UpdateError as error:
        # 清单不存在时以 GitHub API 的结果为准；清单损坏或网络失败时保留更具体的提示。
        if "HTTP 404" in str(first_error):
            raise error
        raise first_error


def _timestamp(value: float) -> str:
    return datetime.fromtimestamp(value, tz=timezone.utc).astimezone().isoformat(timespec="seconds")


class UpdateChecker:
    """带缓存、冷却与失败退避的更新检查；网络请求不持有应用的业务锁。"""

    def __init__(
        self,
        db: Any,
        *,
        fetcher: Callable[[], dict[str, Any]] | None = None,
        now: Callable[[], float] | None = None,
        check_interval: int = CHECK_INTERVAL_SECONDS,
        retry_interval: int = RETRY_INTERVAL_SECONDS,
    ):
        self.db = db
        self.fetcher = fetcher or fetch_latest_manifest
        self.now = now or time.time
        self.check_interval = check_interval
        self.retry_interval = retry_interval
        self._lock = threading.Lock()

    def _read_cache(self) -> dict[str, Any]:
        raw = self.db.get_setting(CACHE_SETTING, "")
        if not raw:
            return {}
        try:
            value = json.loads(raw)
            return value if isinstance(value, dict) else {}
        except (TypeError, json.JSONDecodeError):
            return {}

    def _cached_manifest(self, cache: dict[str, Any]) -> dict[str, Any] | None:
        try:
            return normalize_manifest(cache.get("manifest"))
        except UpdateError:
            return None

    def auto_check_enabled(self) -> bool:
        return self.db.get_setting(AUTO_CHECK_SETTING, "1") != "0"

    def set_auto_check(self, enabled: bool) -> None:
        if not isinstance(enabled, bool):
            raise ValueError("auto_check must be a boolean")
        self.db.set_setting(AUTO_CHECK_SETTING, "1" if enabled else "0")

    def _status_locked(self) -> dict[str, Any]:
        cache = self._read_cache()
        manifest = self._cached_manifest(cache)
        latest = manifest["version"] if manifest is not None else ""
        available = bool(latest and is_newer_version(latest))
        now = self.now()
        attempt = cache.get("last_attempt_at")
        try:
            attempt_value = float(attempt) if attempt is not None else 0.0
        except (TypeError, ValueError):
            attempt_value = 0.0
        successful = cache.get("last_success_at")
        try:
            was_success = successful is not None and float(successful) == attempt_value and attempt_value > 0
        except (TypeError, ValueError):
            was_success = False
        interval = self.check_interval if was_success else self.retry_interval
        due = attempt_value <= 0 or now - attempt_value >= interval
        return {
            "current_version": __version__,
            "latest_version": latest,
            "available": available,
            "manifest": manifest if available else None,
            "checked_at": str(cache.get("checked_at") or ""),
            "last_attempt_at": _timestamp(attempt_value) if attempt_value > 0 else "",
            "auto_check": self.auto_check_enabled(),
            "due": due,
            "error": str(cache.get("error") or "") if cache.get("last_result") == "error" else "",
            "last_result": str(cache.get("last_result") or ""),
        }

    def status(self) -> dict[str, Any]:
        with self._lock:
            return self._status_locked()

    def check(self, *, manual: bool = False) -> dict[str, Any]:
        """手动检查忽略开关与冷却；自动检查遵守开关并缓存 24 小时。"""
        if not isinstance(manual, bool):
            raise ValueError("manual must be a boolean")
        with self._lock:
            current = self._status_locked()
            if not manual and (not current["auto_check"] or not current["due"]):
                return {**current, "outcome": "skipped"}
            cache = self._read_cache()
            now = self.now()
            try:
                manifest = normalize_manifest(self.fetcher())
            except UpdateError as error:
                cache.update(last_attempt_at=now, last_result="error", error=str(error))
                self.db.set_setting(CACHE_SETTING, json.dumps(cache, ensure_ascii=False))
                outcome = "error"
            else:
                now = self.now()
                outcome = "available" if is_newer_version(manifest["version"]) else "up_to_date"
                self.db.set_setting(
                    CACHE_SETTING,
                    json.dumps(
                        {
                            "manifest": manifest,
                            "last_attempt_at": now,
                            "last_success_at": now,
                            "checked_at": _timestamp(now),
                            "last_result": outcome,
                            "error": "",
                        },
                        ensure_ascii=False,
                    ),
                )
            return {**self._status_locked(), "outcome": outcome}
