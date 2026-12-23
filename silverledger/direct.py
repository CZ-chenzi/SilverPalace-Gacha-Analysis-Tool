"""Windows 桌面端一键读取《白银之城》官方破幕记录。

这条通道只读取本机游戏客户端已保存的 HeSDK 登录缓存（经 DPAPI 与 AES-192-CBC
保护），在内存中换取一次性官方凭证并拉取五个官方卡池，然后只把规范化后的抽卡
记录交给账簿。登录令牌、票据、临时访问令牌不会写入数据库或错误消息，也不会
启动游戏、修改游戏文件或安装证书。
"""

from __future__ import annotations

import base64
import binascii
import gzip
import hashlib
import json
import os
import re
import secrets
import ssl
import time
import uuid
import zlib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import (
    HTTPRedirectHandler,
    HTTPSHandler,
    ProxyHandler,
    Request,
    build_opener,
)

from .direct_crypto import (
    CryptoError,
    aes_cbc_decrypt,
    aes_gcm_decrypt,
    aes_gcm_encrypt,
    derive_ticket_key,
    p256_generate_keypair,
)
from .gacha import (
    LIST_PATH,
    MAX_PAGES,
    MAX_RESPONSE_BYTES,
    RECORD_PATH_PREFIX,
    GachaError,
    Snapshot,
    _normalise_row,
    account_key_for,
    parse_record_page,
    validate_list_response,
)


IS_WINDOWS = os.name == "nt"

GLOBAL_SDK_BASE = "https://login.elementagames.com/v3/"
GLOBAL_DC_APP_ID = "silver_pcen_prod"
CN_SDK_BASE = "https://loginapi.leyuansu.com/v3/"
CN_DC_APP_ID = "silver_pccn_prod"
CN_GACHA_HOST = "pd-release-cn-gacha.happyelement.com.cn"
GLOBAL_GACHA_TEMPLATE = "pd-release-{region}-gacha.silverpalacegame.com"

# 官方桌面客户端使用的公开应用标识（授权请求的签名密钥与服务器短期公钥）。
# 这些值只用于查询玩家自己的记录，不应当被用作任何越权访问。
GACHA_SIGN_SECRET = "x8flJNZFMnUbEoJtueR2cyr0ytNEfs7h"
SDK_SERVER_PUB_SPKI_B64 = (
    "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEkd8yy112w3su3dipez5r14KmsZ1U7Yz4l"
    "WB6KOwQgbSg5i2/c6c1qwPaVvNngZq5TNw6itYAlIn7U5MrLcT5GQ=="
)
DIRECT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
)

OFFICIAL_POOLS: tuple[tuple[str, str, str], ...] = (
    ("2001", "限時劇目", "限定角色 · 100 大保底"),
    ("3001", "限時獨白", "限定专武 · 80 抽不歪"),
    ("1001", "固定劇目", "常驻角色 · 80 保底"),
    ("1002", "固定獨白", "常驻动机 · 80 保底"),
    ("4001", "首演劇目", "新手限定 50 抽（含已关闭补抓）"),
)
_POOL_NAME_MAP = {
    "限時劇目": "限时剧目",
    "限時獨白": "限时独白",
    "固定劇目": "固定剧目",
    "固定獨白": "固定独白",
    "首演劇目": "首演剧目",
}

_ALLOWED_GLOBAL_REGIONS = {"na", "us", "eu", "jp", "kr", "tw", "asia", "sea"}
_NOTIFY_REGION_RE = re.compile(r"official_([a-z0-9]+)$", re.IGNORECASE)
_BINDING_PATH_RE = re.compile(r'"([^"]*(?:Silver\s*Palace|SilverPalace)[^"]*)"', re.IGNORECASE)
_RETRY_BACKOFF_SECONDS = (1.5, 3.0, 6.0, 10.0, 15.0, 20.0)
_RATE_LIMIT_RE = re.compile(
    r"429|too many|rate.?limit|frequen|頻繁|频繁|過多|过多", re.IGNORECASE
)


# ---------------------------------------------------------------------------
# 可读取的数据模型
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SessionLocation:
    data_dir: Path
    game_root: Path
    is_global_hint: bool
    source_label: str


@dataclass(frozen=True, slots=True)
class HeSdkSession:
    data_dir: Path
    game_root: Path
    source_label: str
    is_global: bool
    role_id: str
    server_id: str
    user_id: str
    channel_name: str
    channel_token: str = field(repr=False)
    hei_token: str = field(repr=False)
    udid: str = field(repr=False)
    install_key: str = field(repr=False)
    bundle_id: str
    notify_id: str
    version: str
    hotfix_version: str
    region: str
    gacha_host: str
    lang: str
    score: int

    @property
    def sdk_base(self) -> str:
        return GLOBAL_SDK_BASE if self.is_global else CN_SDK_BASE

    @property
    def dc_app_id(self) -> str:
        return GLOBAL_DC_APP_ID if self.is_global else CN_DC_APP_ID


@dataclass(frozen=True, slots=True)
class PoolCredential:
    pool_id: str
    origin: str
    list_url: str
    token: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class HttpResponse:
    status: int
    body: bytes
    url: str
    headers: Mapping[str, str] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# 本机安装与登录缓存发现（只读）
# ---------------------------------------------------------------------------


def _looks_like_game_root(path: Path) -> bool:
    saved = path / "Saved"
    if not saved.is_dir():
        return False
    if (saved / "HeSDKGlobal" / "Data").is_dir():
        return True
    return (saved / "HeSDK" / "Data").is_dir()


def _normalise_game_root(raw_path: Any) -> Path | None:
    if not isinstance(raw_path, str) or not raw_path.strip():
        return None
    text = raw_path.strip().strip("\"'")
    comma = text.find(",")
    if comma > 0:
        text = text[:comma].strip().strip('"')
    if not text:
        return None
    try:
        path = Path(os.path.expandvars(text)).expanduser()
        path = Path(os.path.abspath(str(path)))
    except (OSError, ValueError):
        return None
    if path.is_file():
        path = path.parent
    current = path
    for _ in range(5):
        for candidate in (
            current,
            current / "SilverPalace",
            current / "Silver Palace" / "SilverPalace",
            current / "Silver Palace Epic" / "SilverPalace",
        ):
            if _looks_like_game_root(candidate):
                return Path(os.path.abspath(str(candidate)))
        parent = current.parent
        if parent == current:
            break
        current = parent
    return None


def _winreg_module():
    import winreg  # type: ignore[import-not-found]

    return winreg


def _registry_strings(root: Any, subkey: str, names: Sequence[str]) -> list[str]:
    values: list[str] = []
    winreg = _winreg_module()
    try:
        with winreg.OpenKey(root, subkey) as key:
            for name in names:
                try:
                    value, _kind = winreg.QueryValueEx(key, name)
                except OSError:
                    continue
                if value is not None:
                    text = str(value).strip()
                    if text:
                        values.append(text)
    except OSError:
        pass
    return values


def discover_game_roots() -> list[tuple[Path, str]]:
    """按官服/Epic/国服启动器线索查找游戏根目录；任何单一路径失败都跳过。"""
    seen: set[str] = set()
    results: list[tuple[Path, str]] = []

    def add(raw_path: Any, label: str) -> None:
        path = _normalise_game_root(raw_path)
        if path is None:
            return
        marker = os.path.normcase(str(path))
        if marker in seen:
            return
        seen.add(marker)
        results.append((path, label))

    add(os.environ.get("SILVER_PALACE_GAME"), "自定义环境变量")

    appdata = os.environ.get("APPDATA")
    if appdata:
        base = Path(appdata)
        for filename, label in (
            ("SilverPalaceLauncherGlobal", "国际服官服"),
            ("Epic GamesSilverPalaceLauncherEpic", "国际服 Epic 版"),
            ("SilverPalaceLauncherCN", "国服官服"),
        ):
            binding = base / filename / "game_install_binding.conf.dat"
            try:
                if not binding.is_file():
                    continue
                text = binding.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for match in _BINDING_PATH_RE.finditer(text):
                add(match.group(1).replace("\\\\", "\\"), label)

    if IS_WINDOWS:
        winreg = _winreg_module()
        uninstall_roots = (
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        )
        for root, path in uninstall_roots:
            try:
                with winreg.OpenKey(root, path) as key:
                    index = 0
                    while True:
                        try:
                            subkey_name = winreg.EnumKey(key, index)
                        except OSError:
                            break
                        index += 1
                        try:
                            with winreg.OpenKey(key, subkey_name) as subkey:
                                display_name = winreg.QueryValueEx(subkey, "DisplayName")[0]
                        except OSError:
                            continue
                        name = str(display_name or "")
                        lowered = name.casefold()
                        if not (
                            "白銀之城" in lowered
                            or "白银之城" in lowered
                            or "silver palace" in lowered
                        ):
                            continue
                        lowered_key = subkey_name.casefold()
                        if "epic" in lowered_key:
                            label = "国际服 Epic 版"
                        elif "cn" in lowered_key:
                            label = "国服官服"
                        else:
                            label = "国际服官服"
                        for value_name in ("InstallLocation", "InstallPath", "DisplayIcon"):
                            try:
                                value = winreg.QueryValueEx(subkey, value_name)[0]
                            except OSError:
                                continue
                            add(value, label)
            except OSError:
                continue

        for drive in ("C:", "D:", "E:", "F:"):
            for suffix, label in (
                (r"\Program Files\SilverPalaceLauncherGlobal\Silver Palace\SilverPalace", "国际服官服"),
                (r"\SilverPalaceLauncherGlobal\Silver Palace\SilverPalace", "国际服官服"),
                (
                    r"\Program Files\Epic Games\SilverPalaceLauncherEpic\epic\Game\Silver Palace Epic\SilverPalace",
                    "国际服 Epic 版",
                ),
                (r"\SilverPalaceLauncherCN\Silver Palace\SilverPalace", "国服官服"),
                (r"\downloads\SilverPalaceLauncherCN\Silver Palace\SilverPalace", "国服官服"),
            ):
                add(drive + suffix, label)

    return results


def find_session_locations() -> list[SessionLocation]:
    """返回所有具备 HeSDK/CRC/DPAPI 三件套的数据目录，不读取令牌。"""
    if not IS_WINDOWS:
        return []
    seen: set[str] = set()
    results: list[SessionLocation] = []
    for game_root, label in discover_game_roots():
        for relative, is_global in (
            (Path("Saved") / "HeSDKGlobal" / "Data", True),
            (Path("Saved") / "HeSDK" / "Data", False),
        ):
            data_dir = game_root / relative
            if not (
                (data_dir / "HeSDK").is_file()
                and (data_dir / "HeSDK.crc").is_file()
                and (data_dir / ".kv_mk.bin").is_file()
            ):
                continue
            marker = os.path.normcase(os.path.abspath(str(data_dir)))
            if marker in seen:
                continue
            seen.add(marker)
            results.append(
                SessionLocation(
                    data_dir=data_dir,
                    game_root=game_root,
                    is_global_hint=is_global,
                    source_label=label,
                )
            )
    return results


def _read_shared_bytes(path: Path) -> bytes:
    # Python 的二进制读取在 Windows 上不阻止游戏继续写文件。
    with open(path, "rb") as handle:
        return handle.read()


def _read_varint(data: bytes, position: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while position < len(data) and shift < 70:
        byte = data[position]
        position += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if byte < 0x80:
            break
    return value, position


def _decode_kv_string(value: bytes) -> str:
    if not value:
        return ""
    length, position = _read_varint(value, 0)
    if length <= 0 or position + length > len(value):
        return ""
    try:
        return value[position : position + length].decode("utf-8")
    except UnicodeDecodeError:
        return ""


def _parse_hesdk_kv(data: bytes, crc: bytes) -> dict[str, str]:
    """读取 HeSDK 的 LevelDB 风格追加日志；字段名准确对应官方桌面客户端。"""
    if len(data) < 8 or len(crc) < 16:
        return {}
    if len(crc) >= 36 and int.from_bytes(crc[4:8], "little") >= 4:
        primary = int.from_bytes(crc[28:32], "little")
        secondary = int.from_bytes(crc[32:36], "little")
        length = primary if primary and 4 + primary <= len(data) else secondary
    else:
        length = int.from_bytes(data[0:4], "little")
    limit = min(len(data), 4 + length)
    position = 4
    _, position = _read_varint(data, position)
    values: dict[str, str] = {}
    while position < limit:
        key_length, position = _read_varint(data, position)
        if key_length <= 0 or key_length > 300 or position + key_length > limit:
            break
        try:
            key = data[position : position + key_length].decode("utf-8")
        except UnicodeDecodeError:
            break
        position += key_length
        value_length, position = _read_varint(data, position)
        if value_length < 0 or position + value_length > limit:
            break
        raw_value = data[position : position + value_length]
        position += value_length
        value = _decode_kv_string(raw_value)
        if value:
            values[key] = value
    return values


def _dpapi_unprotect(encrypted: bytes) -> bytes:
    """调用 Windows CryptUnprotectData 解开当前用户范围的 .kv_mk.bin。"""
    if not IS_WINDOWS:
        raise CryptoError("仅 Windows 支持 DPAPI")
    import ctypes
    from ctypes import wintypes

    class DataBlob(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_byte)),
        ]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    unprotect = crypt32.CryptUnprotectData
    unprotect.argtypes = [
        ctypes.POINTER(DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(DataBlob),
    ]
    unprotect.restype = wintypes.BOOL
    local_free = kernel32.LocalFree
    local_free.argtypes = [ctypes.c_void_p]
    local_free.restype = ctypes.c_void_p

    if not encrypted:
        raise CryptoError("DPAPI 密文为空")
    input_buffer = ctypes.create_string_buffer(encrypted, len(encrypted))
    input_blob = DataBlob(len(encrypted), ctypes.cast(input_buffer, ctypes.POINTER(ctypes.c_byte)))
    output_blob = DataBlob()
    if not unprotect(
        ctypes.byref(input_blob),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(output_blob),
    ):
        raise CryptoError(f"DPAPI 解密失败 (Win32={ctypes.get_last_error()})")
    try:
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        if output_blob.pbData:
            local_free(output_blob.pbData)


def _json_string(root: Mapping[str, Any], key: str) -> str:
    value = root.get(key)
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return ""


def _resolve_device_udid(is_global: bool, fallback_install_key: str) -> str:
    if IS_WINDOWS:
        winreg = _winreg_module()
        if is_global:
            names = (
                r"Software\Happyelements\SilverPalaceLauncherGlobal",
                r"Software\WOW6432Node\Happyelements\SilverPalaceLauncherGlobal",
                r"Software\Happyelements\Epic GamesSilverPalaceLauncherEpic",
            )
        else:
            names = (
                r"Software\Happyelements\SilverPalaceLauncherCN",
                r"Software\WOW6432Node\Happyelements\SilverPalaceLauncherCN",
            )
        roots: tuple[tuple[Any, str], ...] = tuple(
            (root, name) for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER) for name in names
        )
        for root, name in roots:
            values = _registry_strings(root, name, ("DeviceUDID",))
            if values:
                return values[0].strip()
        for root, name in roots:
            values = _registry_strings(root, name, ("installKey",))
            if values:
                cleaned = values[0].replace("-", "").strip()
                if cleaned:
                    return cleaned
    return fallback_install_key.replace("-", "").strip()


def _infer_global_region(notify_id: str) -> str:
    match = _NOTIFY_REGION_RE.search(notify_id.strip()) if notify_id else None
    if match:
        region = match.group(1).lower()
        if region in _ALLOWED_GLOBAL_REGIONS:
            return region
    return "asia"


def _freshness_score(game_root: Path, data_dir: Path, hotfix_version: str) -> int:
    version_number = 0
    for component in hotfix_version.split(".")[:4]:
        try:
            value = int(component)
        except ValueError:
            continue
        version_number = version_number * 1000 + max(0, min(999, value))
    latest = 0
    try:
        logs = game_root / "Saved" / "Logs"
        if logs.is_dir():
            for item in logs.iterdir():
                try:
                    if item.is_file():
                        latest = max(latest, item.stat().st_mtime)
                except OSError:
                    continue
        latest = max(latest, (data_dir / "HeSDK").stat().st_mtime)
    except OSError:
        pass
    return int(max(0, latest)) * 10000 + (version_number % 10000)


def load_session(location: SessionLocation) -> HeSdkSession:
    """解密一个位置的登录缓存；失败时抛出 CryptoError/ValueError/OSError。"""
    data = _read_shared_bytes(location.data_dir / "HeSDK")
    crc = _read_shared_bytes(location.data_dir / "HeSDK.crc")
    values = _parse_hesdk_kv(data, crc)
    one_key = values.get("HeSDKAccount.HeSDKUserInfo_onekey", "").strip()
    if not one_key:
        raise CryptoError("登录缓存中缺少用户信息")
    try:
        encrypted_user = base64.b64decode(one_key, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise CryptoError("登录缓存用户信息编码无效") from exc
    master = _dpapi_unprotect(_read_shared_bytes(location.data_dir / ".kv_mk.bin"))
    digest = hashlib.sha256(master).hexdigest()
    key = digest[:24].encode("ascii")
    iv = digest[24:40].encode("ascii")
    plaintext = aes_cbc_decrypt(key, iv, encrypted_user)
    try:
        user = json.loads(plaintext.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CryptoError("登录缓存内容不是有效 JSON") from exc
    if not isinstance(user, dict):
        raise CryptoError("登录缓存用户信息结构无效")
    channel_token = _json_string(user, "ChannelToken").strip()
    hei_token = _json_string(user, "HeiToken").strip()
    channel_name = _json_string(user, "ChannelName").strip()
    role_id = values.get("HeSDKUserInfo.HeSDKGameRoleId", "").strip()
    server_id = values.get("HeSDKUserInfo.HeSDKGameServerId", "").strip()
    user_id = values.get("HeSDKUserInfo.HeSDKGameUserId", "").strip()
    notify_id = values.get("HeSDKUserInfo.HeSDKGameNotifyId", "").strip()
    bundle_id = values.get("HeSDKMetaInfo.LastBundleId", "").strip()
    version = values.get("HeSDKMetaInfo.LastVersion", "").strip() or "1.0.1.0"
    hotfix_version = values.get("HeSDKMetaInfo.LastGameHotfixVersion", "").strip() or version
    install_key = values.get("HeSDKDC.InstallKey", "").strip()
    if not channel_token or not hei_token or not role_id or not user_id:
        raise CryptoError("登录缓存缺少必要字段")
    is_global = (
        location.is_global_hint
        or "elementagames" in bundle_id.casefold()
        or (bool(notify_id) and "_cn" not in notify_id.casefold())
    )
    if not channel_name:
        channel_name = "google" if is_global else "he"
    region = _infer_global_region(notify_id) if is_global else "cn"
    if is_global:
        gacha_host = GLOBAL_GACHA_TEMPLATE.format(region=region)
        lang = "c_zhtw"
    else:
        gacha_host = CN_GACHA_HOST
        lang = "c_zh"
    udid = _resolve_device_udid(is_global, install_key)
    if not udid:
        raise CryptoError("无法确定设备标识")
    return HeSdkSession(
        data_dir=location.data_dir,
        game_root=location.game_root,
        source_label=location.source_label,
        is_global=is_global,
        role_id=role_id,
        server_id=server_id,
        user_id=user_id,
        channel_name=channel_name,
        channel_token=channel_token,
        hei_token=hei_token,
        udid=udid,
        install_key=install_key,
        bundle_id=bundle_id,
        notify_id=notify_id,
        version=version,
        hotfix_version=hotfix_version,
        region=region,
        gacha_host=gacha_host,
        lang=lang,
        score=_freshness_score(location.game_root, location.data_dir, hotfix_version),
    )


def discover_sessions() -> list[HeSdkSession]:
    """读取全部可用登录缓存；损坏/过期/无权限的候选会被静默跳过。"""
    if not IS_WINDOWS:
        return []
    sessions: list[HeSdkSession] = []
    for location in find_session_locations():
        try:
            sessions.append(load_session(location))
        except (CryptoError, OSError, ValueError, json.JSONDecodeError):
            continue
    sessions.sort(key=lambda session: session.score, reverse=True)
    return sessions


def direct_status() -> dict[str, Any]:
    """供桌面首页展示状态；只检查是否有候选文件，不发起网络请求、不解密令牌。"""
    if not IS_WINDOWS:
        return {
            "supported": False,
            "ready": False,
            "count": 0,
            "message": "一键读取仅支持 Windows 桌面版，请使用下方的备用导入通道。",
        }
    try:
        count = len(find_session_locations())
    except Exception:
        count = 0
    if count:
        message = f"已找到 {count} 份本机登录缓存，可一键读取全部五个官方卡池。"
    else:
        message = "未找到本机游戏登录缓存。请先启动游戏并登录，打开一次「破幕记录」，或使用下方备用通道。"
    return {"supported": True, "ready": bool(count), "count": count, "message": message}


# ---------------------------------------------------------------------------
# 仅连接官方 HTTPS 的轻量传输层
# ---------------------------------------------------------------------------


class _OfficialRedirectHandler(HTTPRedirectHandler):
    def __init__(self, allowed_hosts: set[str]):
        super().__init__()
        self.allowed_hosts = allowed_hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        from urllib.parse import urljoin

        parts = urlsplit(urljoin(req.full_url, newurl))
        if (
            parts.scheme.lower() != "https"
            or (parts.hostname or "").lower() not in self.allowed_hosts
            or parts.port is not None
        ):
            raise GachaError(
                "unexpected_redirect",
                "官方接口返回了不受信任的跳转，已停止读取且未写入任何数据。",
                "请稍后重试；如果问题持续出现，请使用下方备用通道。",
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _decode_body(raw: bytes, encoding: str) -> bytes:
    encoding = (encoding or "").lower()
    if not raw or ("gzip" not in encoding and "deflate" not in encoding):
        return raw
    wbits = 16 + zlib.MAX_WBITS if "gzip" in encoding else zlib.MAX_WBITS
    try:
        decompressor = zlib.decompressobj(wbits)
        output = decompressor.decompress(raw, MAX_RESPONSE_BYTES + 1)
        if len(output) > MAX_RESPONSE_BYTES or decompressor.unconsumed_tail:
            raise GachaError("bad_response", "官方接口返回的内容过大，已停止读取。")
        tail = decompressor.flush()
        if len(output) + len(tail) > MAX_RESPONSE_BYTES:
            raise GachaError("bad_response", "官方接口返回的内容过大，已停止读取。")
        return output + tail
    except zlib.error:
        raise GachaError("bad_response", "官方接口返回了无法解压的内容，已停止读取。") from None


class HttpTransport:
    """不继承系统代理的 HTTPS 传输层；证书校验始终开启。"""

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        data: bytes | None = None,
        timeout: float = 15.0,
        allowed_hosts: set[str] | None = None,
    ) -> HttpResponse:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        allowed = {item.lower() for item in (allowed_hosts or {host})}
        if parts.scheme.lower() != "https" or host not in allowed or parts.port is not None:
            raise GachaError("bad_response", "已停止：请求地址不是受信任的官方 HTTPS 接口。")
        request_headers = {
            "User-Agent": DIRECT_UA,
            "Accept": "*/*",
            "Accept-Encoding": "identity",
        }
        if headers:
            request_headers.update(headers)
        opener = build_opener(
            ProxyHandler({}),
            HTTPSHandler(context=ssl.create_default_context()),
            _OfficialRedirectHandler(allowed),
        )
        request = Request(url, data=data, headers=request_headers, method=method)
        response = None
        try:
            try:
                response = opener.open(request, timeout=timeout)
            except HTTPError as error:
                response = error
            status = int(getattr(response, "status", None) or response.getcode())
            final_url = response.geturl() or url
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise GachaError("bad_response", "官方接口返回的内容过大，已停止读取。")
            response_headers = {key.lower(): value for key, value in response.headers.items()}
            body = _decode_body(raw, response_headers.get("content-encoding", ""))
            return HttpResponse(status=status, body=body, url=final_url, headers=response_headers)
        except GachaError:
            raise
        except (URLError, TimeoutError, OSError) as exc:
            reason = getattr(exc, "reason", None)
            if isinstance(reason, GachaError):
                raise reason from None
            raise GachaError(
                "network_error",
                "没有成功连接到官方服务器，本次未写入任何数据。",
                "请检查网络后重试；已录入的账簿不受影响。",
            ) from None
        finally:
            if response is not None:
                try:
                    response.close()
                except Exception:
                    pass


# ---------------------------------------------------------------------------
# 授权交换与五个卡池的读取
# ---------------------------------------------------------------------------


def _is_rate_limited(payload: Any) -> bool:
    if not isinstance(payload, dict):
        return False
    try:
        code = int(payload.get("code", 0))
    except (TypeError, ValueError):
        return False
    if code == 0:
        return False
    if code == 429:
        return True
    description = payload.get("desc") or payload.get("message") or ""
    return isinstance(description, str) and bool(_RATE_LIMIT_RE.search(description))


def _record_official_id(raw_item: Any) -> str | None:
    """只认官方行里明确给出的唯一 ID；没有 ID 时不能拿字段猜测重复。"""
    if not isinstance(raw_item, dict):
        return None
    raw_id = raw_item.get("id")
    if isinstance(raw_id, (str, int)) and not isinstance(raw_id, bool):
        text = str(raw_id).strip()
        if text:
            return text[:512]
    return None


def _merge_record_rows(
    collected: Sequence[tuple[dict[str, Any], Any]]
) -> list[dict[str, Any]]:
    """仅在官方提供唯一 id 时按其去重，并统一成从旧到新的顺序。

    官方“破幕记录”列表目前不返回单条记录的唯一 ID。十连中同一秒出现的
    同名三星物品是彼此独立的抽卡记录，不能因为展示字段相同而被合并。
    """
    seen_ids: set[str] = set()
    rows: list[dict[str, Any]] = []
    for row, raw_item in collected:
        official_id = _record_official_id(raw_item)
        if official_id is not None:
            if official_id in seen_ids:
                continue
            seen_ids.add(official_id)
        normalised = dict(row)
        normalised["pool_type"] = _POOL_NAME_MAP.get(normalised["pool_type"], normalised["pool_type"])
        rows.append(normalised)
    return sorted(rows, key=lambda row: row["occurred_at"])


class DirectGachaClient:
    """使用内存中的本机登录缓存会话，顺序读取全部五个官方卡池。"""

    PAGE_DELAY_SECONDS = 0.4

    def __init__(
        self,
        session: HeSdkSession,
        *,
        transport: Any | None = None,
        server_pub_spki: str = SDK_SERVER_PUB_SPKI_B64,
        sleep: Callable[[float], None] = time.sleep,
        now_ms: Callable[[], int] | None = None,
        max_pages: int = MAX_PAGES,
    ):
        self.session = session
        self.transport = transport or HttpTransport()
        self.server_pub_spki = server_pub_spki
        self._sleep = sleep
        self._now_ms = now_ms or (lambda: int(time.time() * 1000))
        self.max_pages = max_pages

    @property
    def _headers_base(self) -> dict[str, str]:
        return {"Accept-Language": "zh-CN,zh;q=0.9"}

    def build_redirect_url(
        self,
        pool_id: str,
        ticket: str,
        *,
        timestamp: int | None = None,
        time_offset: int | None = None,
    ) -> str:
        """按官方桌面客户端的字段顺序和规则生成卡池跳转地址（仅内存使用）。"""
        if timestamp is None:
            timestamp = int(time.time())
        if time_offset is None:
            local_offset = datetime.now().astimezone().utcoffset()
            time_offset = int(local_offset.total_seconds()) if local_offset is not None else 0
        params = {
            "inapp": "1",
            "lang": self.session.lang,
            "packtype": "release",
            "pool_id": pool_id,
            "region": self.session.region,
            "role_id": self.session.role_id,
            "ticket": ticket,
            "timeoffset": str(time_offset),
            "timestamp": str(timestamp),
            "udid": self.session.udid,
            "user_id": self.session.user_id,
            "world_id": self.session.server_id,
        }
        formatted = "&".join(
            f"{key}={quote(params[key], safe='-._~')}" for key in sorted(params)
        )
        signature = hashlib.md5((formatted + GACHA_SIGN_SECRET).encode("utf-8")).hexdigest()
        return f"https://{self.session.gacha_host}/gacha/redirect?{formatted}&sign={signature}"

    def request_ticket(self) -> str:
        private_key, client_spki = p256_generate_keypair()
        sym_key = derive_ticket_key(private_key, self.server_pub_spki)
        plaintext = json.dumps(
            {
                "channelToken": self.session.channel_token,
                "heiToken": self.session.hei_token,
                "udid": self.session.udid,
                "channelName": self.session.channel_name,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        nonce = secrets.token_bytes(12)
        payload = base64.b64encode(nonce + aes_gcm_encrypt(sym_key, nonce, plaintext)).decode("ascii")
        url = self.session.sdk_base.rstrip("/") + "/api/v3/passport/authorize"
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "Lys-Service": "app",
            "Lys-Client-Pub": client_spki,
            "lys-request-base64encoded": "true",
            "sdk-udid": self.session.udid,
            "sdk-appid": "silver",
            "sdk-channelname": self.session.channel_name,
            "sdk-gameversion": self.session.version,
            "sdk-platform": "windows",
            "Lys-TraceId": uuid.uuid4().hex,
            "Lys-DcAppId": self.session.dc_app_id,
            "Lys-SessionId": uuid.uuid4().hex.upper(),
            "Lys-PageSource": "login",
            **self._headers_base,
        }
        response = self.transport.request(
            "POST",
            url,
            headers=headers,
            data=payload.encode("utf-8"),
            timeout=20.0,
            allowed_hosts={urlsplit(url).hostname or ""},
        )
        expired = GachaError(
            "direct_login_expired",
            "本机缓存的游戏登录状态已失效，未写入任何数据。",
            "请启动游戏并登录，重新打开一次「破幕记录」后再点击一键读取；也可以使用下方备用通道。",
        )
        if response.status in (401, 403):
            raise expired
        if response.status < 200 or response.status >= 300:
            raise GachaError(
                "network_error",
                f"官方登录验证服务暂时不可用（HTTP {response.status}），未写入任何数据。",
                "请稍后重试；已录入的账簿不受影响。",
            )
        try:
            answer = json.loads(response.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise GachaError(
                "bad_response", "官方登录验证服务返回了无法识别的内容，未写入任何数据。"
            ) from None
        if not isinstance(answer, dict):
            raise GachaError("bad_response", "官方登录验证服务返回了无法识别的内容，未写入任何数据。")
        try:
            code = int(answer.get("code"))
        except (TypeError, ValueError):
            code = -1
        if code != 0:
            raise expired
        encrypted_text = answer.get("data")
        if not isinstance(encrypted_text, str) or not encrypted_text:
            raise GachaError("bad_response", "官方登录验证响应缺少必要数据，未写入任何数据。")
        try:
            encrypted = base64.b64decode(encrypted_text.encode("ascii"), validate=True)
            if len(encrypted) < 29:
                raise ValueError
            ticket_json = aes_gcm_decrypt(sym_key, encrypted[:12], encrypted[12:]).decode("utf-8")
            ticket_doc = json.loads(ticket_json)
        except (ValueError, binascii.Error, CryptoError, UnicodeDecodeError, json.JSONDecodeError):
            raise GachaError(
                "direct_login_expired",
                "无法验证本机游戏登录状态，未写入任何数据。",
                "请启动游戏并登录，重新打开一次「破幕记录」后再试；也可以使用下方备用通道。",
            ) from None
        ticket = ticket_doc.get("ticket") if isinstance(ticket_doc, dict) else None
        if not isinstance(ticket, str) or not ticket.strip():
            raise GachaError("bad_response", "官方没有返回可用的破幕凭证，未写入任何数据。")
        return ticket.strip()

    def acquire_pool_credential(self, pool_id: str) -> PoolCredential:
        ticket = self.request_ticket()
        url = self.build_redirect_url(pool_id, ticket)
        host = self.session.gacha_host
        response = self.transport.request(
            "GET",
            url,
            headers={**self._headers_base, "Referer": f"https://{host}/"},
            timeout=20.0,
            allowed_hosts={host},
        )
        if response.status == 429:
            raise GachaError(
                "network_busy", "官方记录入口请求较多，本次未写入任何数据。", "请稍等片刻再试。"
            )
        if response.status in (401, 403):
            raise GachaError(
                "ticket_expired", "官方破幕入口拒绝了这次会话，未写入任何数据。",
                "请重新点击一键读取；若仍失败，请在游戏内重新打开一次「破幕记录」。",
            )
        if response.status < 200 or response.status >= 300:
            raise GachaError(
                "network_error",
                f"官方破幕入口暂时不可用（HTTP {response.status}），未写入任何数据。",
                "请稍后重试；已录入的账簿不受影响。",
            )
        html = response.body.decode("utf-8", "replace")
        final_url = response.url or url
        token, list_url = parse_record_page(html, final_url, host, "https")
        return PoolCredential(pool_id=pool_id, origin=f"https://{host}", list_url=list_url, token=token)

    def _retry_after_seconds(self, response: HttpResponse) -> float | None:
        raw = response.headers.get("retry-after")
        if raw is None:
            for name, value in response.headers.items():
                if str(name).lower() == "retry-after":
                    raw = value
                    break
        try:
            seconds = float(str(raw).strip())
        except (TypeError, ValueError):
            return None
        return max(1.0, min(60.0, seconds))

    def _fetch_page_with_retry(
        self,
        list_url: str,
        pool_label: str,
        page: int,
        cursor: str,
        token: str,
    ) -> Any:
        retries = len(_RETRY_BACKOFF_SECONDS)
        for attempt in range(retries + 1):
            self._sleep(self.PAGE_DELAY_SECONDS)
            url = (
                f"{list_url}?page={page}&cursor={quote(cursor, safe='-._~')}"
                f"&t={self._now_ms()}"
            )
            headers = {
                **self._headers_base,
                "Accept": "application/json, text/plain, */*",
                "Authorization": f"Bearer {token}",
                "Referer": f"https://{self.session.gacha_host}{RECORD_PATH_PREFIX}",
            }
            try:
                response = self.transport.request(
                    "GET",
                    url,
                    headers=headers,
                    timeout=15.0,
                    allowed_hosts={self.session.gacha_host},
                )
            except GachaError as error:
                if error.code == "network_error" and attempt < retries:
                    self._sleep(_RETRY_BACKOFF_SECONDS[attempt])
                    continue
                raise
            status = response.status
            if status == 429 and attempt < retries:
                wait = self._retry_after_seconds(response)
                self._sleep(wait if wait is not None else _RETRY_BACKOFF_SECONDS[attempt])
                continue
            if status in (500, 502, 503, 504) and attempt < retries:
                wait = self._retry_after_seconds(response)
                self._sleep(wait if wait is not None else _RETRY_BACKOFF_SECONDS[attempt])
                continue
            if status in (401, 403):
                raise GachaError(
                    "ticket_expired",
                    f"{pool_label}的官方破幕凭证已失效，未写入任何数据。",
                    "请重新点击一键读取，工具会为每个卡池换取新的短期凭证。",
                )
            if status == 429:
                raise GachaError(
                    "network_busy", "官方记录服务正在繁忙，未写入任何数据。", "请稍后再试。"
                )
            if not 200 <= status < 300:
                raise GachaError(
                    "network_error",
                    f"官方记录接口返回 HTTP {status}，未写入任何数据。",
                    "请稍后重试；已录入的账簿不受影响。",
                )
            try:
                payload = json.loads(response.body.decode("utf-8-sig"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise GachaError(
                    "bad_response", "官方记录接口返回了非 JSON 内容，未写入任何数据。"
                ) from None
            if _is_rate_limited(payload):
                if attempt < retries:
                    self._sleep(_RETRY_BACKOFF_SECONDS[attempt])
                    continue
                raise GachaError(
                    "network_busy", "官方记录服务正在繁忙，未写入任何数据。", "请稍后再试。"
                )
            return payload
        raise GachaError("network_busy", "官方记录服务正在繁忙，未写入任何数据。", "请稍后再试。")

    def fetch_pool(
        self, pool_id: str, pool_label: str, credential: PoolCredential
    ) -> tuple[list[tuple[dict[str, Any], Any]], int]:
        collected: list[tuple[dict[str, Any], Any]] = []
        page = 1
        cursor = ""
        seen_cursors: set[str] = set()
        while True:
            payload = self._fetch_page_with_retry(
                credential.list_url, pool_label, page, cursor, credential.token
            )
            # 一键读取不使用 total_page 判断完毕：官方桌面端接口第 2 页会把
            # total_page 返回为 1（后续页仍带 next_cursor），因此只认游标。
            data = validate_list_response(payload)
            raw_items = data["log_data"]
            rows = [_normalise_row(item) for item in raw_items]
            if len(rows) != len(raw_items):
                raise GachaError("bad_response", "官方记录的分页内容无法识别，未写入任何数据。")
            collected.extend(zip(rows, raw_items))
            if not raw_items:
                break
            value = data.get("next_cursor")
            if value is None:
                break
            next_cursor = value if isinstance(value, str) else json.dumps(
                value, ensure_ascii=False, separators=(",", ":")
            )
            if not next_cursor:
                break
            if next_cursor in seen_cursors:
                raise GachaError(
                    "bad_response", "官方记录的分页游标重复，本次未写入任何数据。", "请稍后重试。"
                )
            if page >= self.max_pages:
                raise GachaError(
                    "bad_response",
                    f"官方记录超过单次读取的 {self.max_pages} 页上限，本次未写入任何数据。",
                    "请稍后重试，或使用下方的备用导入通道。",
                )
            seen_cursors.add(next_cursor)
            cursor = next_cursor
            page += 1
        # 官方列表第 1 页在最新端，同一秒的十连行也按新→旧返回。与剪贴板、
        # 官方链接两条路径保持一致，先翻回旧→新，再做稳定排序；否则同秒内
        # 的五星位置会被算错，即使记录条数已经完全正确。
        if collected and collected[0][0]["occurred_at"] >= collected[-1][0]["occurred_at"]:
            collected.reverse()
        return collected, page

    def capture(self) -> Snapshot:
        """完整读取五个官方卡池；任一卡池失败都抛出错误，不会返回半份快照。"""
        all_records: list[tuple[dict[str, Any], Any]] = []
        total_pages = 0
        for pool_id, pool_label, _description in OFFICIAL_POOLS:
            credential = self.acquire_pool_credential(pool_id)
            records, pages = self.fetch_pool(pool_id, pool_label, credential)
            all_records.extend(records)
            total_pages += pages
        rows = _merge_record_rows(all_records)
        if not rows:
            raise GachaError(
                "no_records",
                "官方五个卡池都没有返回可读取的破幕记录，未改动现有账簿。",
                "如果最近确实没有抽卡记录，可以继续使用游戏内记录；否则请稍后重试或使用备用通道。",
            )
        account_key = account_key_for(self.session.gacha_host, self.session.server_id, self.session.role_id)
        return Snapshot(rows=rows, pages=total_pages, total_pages=total_pages, account_key=account_key)


def _safe_public_error(error: GachaError) -> GachaError:
    return GachaError(error.code, error.message, error.hint)


def capture_direct() -> Snapshot:
    """桌面端一键读取入口：尝试最新缓存，只对过期的登录态回退到下一份缓存。"""
    if not IS_WINDOWS:
        raise GachaError(
            "direct_unsupported",
            "一键读取目前仅支持 Windows 桌面版，未写入任何数据。",
            "请使用下方的备用导入通道。",
        )
    try:
        sessions = discover_sessions()
    except Exception:
        sessions = []
    if not sessions:
        raise GachaError(
            "direct_no_session",
            "没有找到可读取的本机游戏登录缓存，未写入任何数据。",
            "请先启动 Windows 游戏客户端并登录，打开一次「破幕记录」后重试；也可以使用下方备用通道。",
        )
    last_expired: GachaError | None = None
    for session in sessions:
        try:
            return DirectGachaClient(session).capture()
        except GachaError as error:
            if error.code in ("direct_login_expired", "ticket_expired"):
                last_expired = _safe_public_error(error)
                continue
            raise
    if last_expired is not None:
        raise last_expired
    raise GachaError("direct_no_session", "本机游戏登录缓存暂时不可用，未写入任何数据。")
