"""发现游戏内嵌记录页在本机留下的临时链接。

这里只读取本机《白银之城》的 CEF 缓存文件，不修改游戏目录，不注入进程。
链接里带有一次性/短时票据，因此链接原文只在本模块与网络客户端之间流转，
任何状态接口只返回“找到了几条、何时缓存”之类的脱敏信息。
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .gacha import GachaError, OFFICIAL_HOST, validate_official_link


class CacheNotFound(Exception):
    pass


@dataclass(frozen=True)
class CacheCandidate:
    url: str
    cached_at: float
    pool_id: str


def _is_cache_data(path: Path) -> bool:
    return path.is_dir() and path.name.lower() == "cache_data"


def find_cache_root(raw_path: str | os.PathLike[str] | None) -> Path | None:
    """把游戏根目录 / Saved / webcache / Cache_Data 等位置归一为 Cache_Data。"""
    if not raw_path:
        return None
    try:
        path = Path(os.path.expandvars(str(raw_path))).expanduser()
    except (OSError, ValueError):
        return None
    if not path.exists():
        return None
    if _is_cache_data(path):
        return path
    if path.is_file():
        path = path.parent
    if not path.is_dir():
        return None

    # 针对几种常见层级先做有界查找，避免对大型游戏目录做无边界递归。
    bases: list[Path] = []
    current = path
    for _ in range(7):
        bases.append(current)
        if current.parent == current:
            break
        current = current.parent
    for base in bases:
        patterns = (
            "webcache_*/Default/Cache/Cache_Data",
            "Default/Cache/Cache_Data",
            "Saved/webcache_*/Default/Cache/Cache_Data",
            "SilverPalace/Saved/webcache_*/Default/Cache/Cache_Data",
            "Silver Palace/SilverPalace/Saved/webcache_*/Default/Cache/Cache_Data",
        )
        for pattern in patterns:
            try:
                for match in base.glob(pattern):
                    if _is_cache_data(match):
                        return match
            except (OSError, PermissionError):
                continue
    # 用户直接选择了游戏安装根目录时再做一次有界深度遍历。
    try:
        for root, dirs, files in os.walk(path):
            depth = len(Path(root).relative_to(path).parts)
            if depth > 8:
                dirs[:] = []
                continue
            if Path(root).name.lower() == "cache_data" and "Default" in Path(root).parts:
                return Path(root)
            # 跳过明显无关或巨大的目录。
            dirs[:] = [d for d in dirs if d.lower() not in {"content", "paks", "binaries", "logs", "crashreportclient"}]
    except (OSError, PermissionError):
        return None
    return None


def _registry_candidates() -> list[Path]:
    """在 Windows 的卸载注册表里寻找可能指向游戏的安装位置。"""
    if sys.platform != "win32":
        return []
    found: list[Path] = []
    try:
        import winreg  # type: ignore[import-not-found]

        names = ("Silver Palace", "SilverPalace", "白银之城")
        roots = (
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        )
        for hive, key_path in roots:
            try:
                with winreg.OpenKey(hive, key_path) as root_key:
                    for index in range(winreg.QueryInfoKey(root_key)[0]):
                        try:
                            with winreg.OpenKey(root_key, winreg.EnumKey(root_key, index)) as sub:
                                display = ""
                                location = ""
                                for value_name in ("DisplayName", "InstallLocation"):
                                    try:
                                        value, _ = winreg.QueryValueEx(sub, value_name)
                                        if value_name == "DisplayName":
                                            display = str(value)
                                        else:
                                            location = str(value)
                                    except OSError:
                                        pass
                                if location and any(name.lower() in display.lower() for name in names):
                                    found.append(Path(location))
                        except OSError:
                            continue
            except OSError:
                continue
    except Exception:
        return found
    return found


def _common_candidates() -> list[Path]:
    paths: list[Path] = []
    env = os.environ
    for variable in ("SILVER_PALACE_SAVED", "SILVER_PALACE_PATH", "SILVER_PALACE_CACHE"):
        if env.get(variable):
            paths.append(Path(env[variable]))
    for base in (env.get("LOCALAPPDATA"), env.get("APPDATA"), env.get("PROGRAMFILES"), env.get("PROGRAMFILES(X86)")):
        if not base:
            continue
        base_path = Path(base)
        for relative in (
            "SilverPalaceLauncherCN/Silver Palace/SilverPalace/Saved",
            "Silver Palace/SilverPalace/Saved",
            "SilverPalace/Saved",
            "Silver Palace/Saved",
            "SilverPalaceLauncherCN",
        ):
            paths.append(base_path / relative)
    if sys.platform == "win32":
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            drive = Path(f"{letter}:\\")
            if not drive.exists():
                continue
            for relative in (
                "SilverPalaceLauncherCN/Silver Palace/SilverPalace/Saved",
                "Silver Palace/SilverPalace/Saved",
                "Program Files/Silver Palace/SilverPalace/Saved",
                "Program Files (x86)/Silver Palace/SilverPalace/Saved",
                "Games/Silver Palace/SilverPalace/Saved",
                "SteamLibrary/steamapps/common/Silver Palace/SilverPalace/Saved",
                "SteamLibrary/steamapps/common/SilverPalace/SilverPalace/Saved",
            ):
                paths.append(drive / relative)
    return paths


def locate_game_cache(configured: str | None = None) -> Path | None:
    """先看玩家设置的路径，再自动寻找本机游戏的 Cache_Data。"""
    if configured:
        found = find_cache_root(configured)
        if found:
            return found
    for candidate in _registry_candidates():
        found = find_cache_root(candidate)
        if found:
            return found
    for candidate in _common_candidates():
        found = find_cache_root(candidate)
        if found:
            return found
    return None


def _url_pattern(host: str) -> re.Pattern[bytes]:
    host_bytes = re.escape(host.encode("ascii"))
    return re.compile(
        rb"https://" + host_bytes + rb"/gacha/redirect\?[^\x00-\x20\"'<>\\]+"
    )


def scan_candidates(cache_dir: str | os.PathLike[str], host: str = OFFICIAL_HOST, max_candidates: int = 12) -> list[CacheCandidate]:
    """在游戏内嵌浏览器的本地数据中寻找官方跳转链接，并按生成时间从新到旧排序。

    不依赖第三方缓存解析库。官方通常把链接留在 History、Top Sites、ukm_db，
    部分版本也会放进 blockfile 缓存或 CEF 日志；这里对这些文件做只读字节扫描。
    链接里的 timestamp 是生成时的时间，用它排序比文件修改时间准确。
    若找不到，只能说当前缓存没有留下可用链接，不会修改游戏文件。
    """
    directory = Path(cache_dir)
    if not _is_cache_data(directory):
        raise CacheNotFound("未找到游戏内嵌记录页的缓存目录。")
    pattern = _url_pattern(host)
    by_url: dict[str, CacheCandidate] = {}
    source_files: list[Path] = []
    try:
        source_files.extend(p for p in directory.iterdir() if p.is_file())
    except (OSError, PermissionError):
        raise CacheNotFound("无法读取游戏缓存目录。") from None

    # Cache_Data -> Cache -> Default -> webcache_xxxx。同级还有 Chromium 的
    # History / Top Sites，游戏日志目录则与 webcache_xxxx 的父目录同级。
    webcache_root: Path | None = None
    parents = directory.parents
    if len(parents) >= 3 and parents[1].name.lower() == "default":
        webcache_root = parents[2]
        for relative in ("Default/History", "Default/History-journal", "Default/Top Sites", "segmentation_platform/ukm_db"):
            candidate = webcache_root / relative
            if candidate.is_file():
                source_files.append(candidate)
        logs_dir = webcache_root.parent / "Logs"
        try:
            source_files.extend(
                p for p in logs_dir.glob("cef3*.log") if p.is_file()
            )
        except (OSError, PermissionError):
            pass

    seen_files: set[Path] = set()
    for entry in source_files:
        try:
            resolved = entry.resolve()
            stat = entry.stat()
        except OSError:
            continue
        if resolved in seen_files or not entry.is_file():
            continue
        seen_files.add(resolved)
        if stat.st_size <= 0 or stat.st_size > 64 * 1024 * 1024:
            continue
        try:
            data = entry.read_bytes()
        except (OSError, PermissionError):
            continue
        for raw in pattern.findall(data):
            try:
                url = raw.decode("ascii").replace("&amp;", "&")
                validate_official_link(url, host)
            except (UnicodeDecodeError, GachaError):
                continue
            query = parse_qs(urlsplit(url).query)
            # Chromium 的 History 页有时会把网页标题紧贴在 URL 后面存储，
            # 例如 "...&sign=<32位十六进制>Gacha Records"。这种文本不是链接，
            # 不能把标题片段当作 sign 的一部分带进请求；只保留格式正确的候选。
            sign = (query.get("sign") or [""])[0]
            if sign and re.fullmatch(r"[0-9A-Fa-f]{32}", sign) is None:
                continue
            pool_id = (query.get("pool_id") or [""])[0][:20]
            try:
                timestamp = float((query.get("timestamp") or [""])[0])
                # 官方当前使用 10 位秒级时间；如未来改为毫秒则自动归一。
                if timestamp > 10**12:
                    timestamp /= 1000.0
                if timestamp <= 0:
                    raise ValueError
                cached_at = timestamp
            except (TypeError, ValueError):
                cached_at = stat.st_mtime
            if url in by_url:
                existing = by_url[url]
                if cached_at > existing.cached_at:
                    by_url[url] = CacheCandidate(url, cached_at, existing.pool_id)
                continue
            by_url[url] = CacheCandidate(url, cached_at, pool_id)
    candidates = sorted(by_url.values(), key=lambda c: c.cached_at, reverse=True)
    return candidates[:max_candidates]


def describe_candidates(candidates: list[CacheCandidate]) -> list[dict[str, str | int | float]]:
    """给前端看的安全摘要：不包含 URL、ticket、账号 ID。"""
    return [
        {
            "cached_at": datetime.fromtimestamp(c.cached_at).astimezone().isoformat(timespec="seconds"),
            "pool_id": c.pool_id,
        }
        for c in candidates
    ]


def sync_from_candidates(candidates: list[CacheCandidate], client_factory) -> tuple[object, str]:
    """依次尝试最新缓存候选，返回 (快照, 来源说明)。

    只把官方的“会话过期/无效”当作可以尝试下一条候选的情况；网络错误直接返回，
    避免在无网络时无意义地重放多个短时链接。
    """
    if not candidates:
        raise CacheNotFound("还没有找到游戏里的破幕记录。请先在游戏内打开一次「破幕记录」页面。")
    last_error: GachaError | None = None
    for candidate in candidates[:6]:
        try:
            snapshot = client_factory().import_from_link(candidate.url)
            return snapshot, "cache"
        except GachaError as error:
            if error.code in {"ticket_expired", "link_expired", "link_invalid"}:
                last_error = error
                continue
            raise
    if last_error:
        raise last_error
    raise CacheNotFound("没有找到可用的游戏记录链接。")
