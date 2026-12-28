"""破幕观测站 HTTP 服务：桌面回环访问，以及凭随机链接进入的局域网手机页面。"""

from __future__ import annotations

import hmac
import ipaddress
import json
import os
import secrets
import sys
import threading
import traceback
from http.cookies import CookieError, SimpleCookie
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import __edition__, __game_version__, __version__
from .art import resolve_art_request
from .cache import CacheNotFound
from .clipboard import ClipboardError
from .gacha import GachaError
from .network import lan_addresses
from .service import LedgerService, SettingsError
from .transfer import ImportFileError


WEB_DIR = Path(__file__).resolve().parent / "web"
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/qrcode.js": ("qrcode.js", "text/javascript; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
    "/author-avatar.webp": ("author-avatar.webp", "image/webp"),
    "/thanks-avatar.webp": ("thanks-avatar.webp", "image/webp"),
}
NEWS_FILES = {
    "/assets/news/version-1.webp": ("version-1.webp", "image/webp"),
    "/assets/news/version-2.webp": ("version-2.webp", "image/webp"),
}
PAGE_PATHS = {"/", "/index.html", "/m", "/m/", "/m/index.html"}
LOOPBACK_HOSTS = {"127.0.0.1", "localhost"}
MOBILE_COOKIE = "pomu_mobile_session"
MOBILE_GET = {"/api/health", "/api/bootstrap", "/api/records", "/api/export"}
UPDATE_POST = {"/api/update/check", "/api/update/settings"}
# Android 独立 App 可以使用更新检查；同一组地址对局域网手机仍会被拒绝。
MOBILE_POST = {"/api/import/link", "/api/import/file", *UPDATE_POST}
# 4M 字符的最坏情况 JSON 编码（逐字符 \uXXXX）约为 24MB，另留少量 JSON 外壳空间。
# 解出的文本由 transfer 层限制为 4M 字符、10 万行；请求体上限只防呆，不代替内容校验。
MAX_BODY_BYTES = 26 * 1024 * 1024


def _mobile_auth_page(title: str, message: str, hint: str) -> bytes:
    """无需 Cookie 也能显示的独立提示页；只插入本模块的固定文案。"""
    return (
        "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<meta name=\"color-scheme\" content=\"dark\"><title>"
        + title
        + " · 破幕观测站</title><style>"
        "html{color-scheme:dark}body{margin:0;min-height:100vh;display:grid;place-items:center;padding:24px;"
        "box-sizing:border-box;background:#130f0c;color:#f4ede3;font-family:\"Microsoft YaHei\",\"PingFang SC\",system-ui,sans-serif}"
        "main{max-width:430px;padding:28px 24px;border:1px solid rgba(255,232,199,.12);border-radius:16px;"
        "background:#211a14;box-shadow:0 18px 50px rgba(0,0,0,.3)}h1{margin:0 0 12px;font-size:22px;color:#ecbb50}"
        "p{margin:10px 0;line-height:1.8;font-size:15px}.hint{color:#b9aa99;font-size:13px}"
        "</style></head><body><main role=\"main\"><h1>"
        + title
        + "</h1><p>"
        + message
        + "</p><p class=\"hint\">"
        + hint
        + "</p></main></body></html>"
    ).encode("utf-8")


MOBILE_LINK_INVALID = _mobile_auth_page(
    "手机访问链接无效",
    "这条链接无效，或已经被刷新。",
    "请回到电脑上的破幕观测站，打开「导入数据」，重新扫描最新的手机端二维码。",
)
MOBILE_SESSION_REQUIRED = _mobile_auth_page(
    "手机访问凭证已失效",
    "为了安全，手机需要从电脑「导入数据」页面展示的二维码或专属链接进入。",
    "请回到电脑上的破幕观测站，打开「导入数据」，扫描最新二维码；若页面仍提示失效，可点「刷新手机链接」。",
)
EMBEDDED_LINK_INVALID = _mobile_auth_page(
    "本机访问凭证无效",
    "应用内的本地服务入口没有通过验证。",
    "请完全退出并重新打开破幕观测站。",
)
EMBEDDED_SESSION_REQUIRED = _mobile_auth_page(
    "本机访问凭证已失效",
    "应用内的本地服务需要重新建立会话。",
    "请完全退出并重新打开破幕观测站；账簿仍保存在这台手机上。",
)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, hint: str = ""):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.hint = hint


class LedgerServer(ThreadingHTTPServer):
    daemon_threads = True
    # Windows 的 SO_REUSEADDR 允许多个进程绑定同一端口；此时必须独占监听，
    # 启动入口才能在同端口已有实例时按设计顺延到下一个端口。
    allow_reuse_address = os.name != "nt"

    def __init__(
        self,
        address: tuple[str, int],
        service: LedgerService,
        web_dir: Path = WEB_DIR,
        mobile_enabled: bool = False,
        embedded_mobile: bool = False,
    ):
        self.service = service
        self.web_dir = web_dir
        self.clipboard_watcher = None
        self.embedded_mobile = bool(embedded_mobile)
        if self.embedded_mobile and (not address or address[0] not in LOOPBACK_HOSTS):
            raise ValueError("内嵌手机端只能监听回环地址。")
        # 独立 App 复用手机端的最小权限接口和随机凭证，但只能从回环地址进入。
        self.mobile_enabled = bool(mobile_enabled) or self.embedded_mobile
        self._mobile_lock = threading.Lock()
        self._mobile_token = ""
        self._mobile_session = ""
        if self.mobile_enabled:
            self._new_mobile_credentials()
        super().__init__(address, Handler)
        self.mobile_base = f"http://{self.server_address[0]}:{self.server_address[1]}"

    def _new_mobile_credentials(self) -> None:
        with self._mobile_lock:
            self._mobile_token = secrets.token_urlsafe(24)
            self._mobile_session = secrets.token_urlsafe(24)

    def mobile_token_matches(self, token: str) -> bool:
        with self._mobile_lock:
            return bool(self.mobile_enabled and self._mobile_token and hmac.compare_digest(token, self._mobile_token))

    def mobile_session_matches(self, session: str) -> bool:
        with self._mobile_lock:
            return bool(self.mobile_enabled and self._mobile_session and hmac.compare_digest(session, self._mobile_session))

    def mobile_session(self) -> str:
        with self._mobile_lock:
            return self._mobile_session

    def mobile_entry_url(self, host: str | None = None) -> str:
        """返回带本次随机入口凭证的手机端地址；凭证不会离开本机。"""
        with self._mobile_lock:
            token = self._mobile_token
        if not token:
            return ""
        return f"http://{host or self.server_address[0]}:{self.server_address[1]}/m/{token}"

    def mobile_access(self) -> dict[str, Any]:
        with self._mobile_lock:
            token = self._mobile_token
        port = self.server_address[1]
        addresses = lan_addresses() if self.mobile_enabled else []
        return {
            "enabled": self.mobile_enabled,
            "urls": [f"http://{address}:{port}/m/{token}" for address, _ in addresses],
            "addresses": [{"address": address, "name": name} for address, name in addresses],
        }

    def rotate_mobile_access(self) -> dict[str, Any]:
        if self.mobile_enabled:
            self._new_mobile_credentials()
        return self.mobile_access()

    def handle_error(self, request: Any, client_address: Any) -> None:
        # 浏览器关闭闲置连接或刷新页面时可能重置套接字；这不是服务故障。
        if isinstance(sys.exc_info()[1], (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    server: LedgerServer
    server_version = "SilverLedger/" + __version__
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # 不输出查询串、请求体或任何可能包含临时票据的内容。
        pass

    # ---------- 响应辅助 ----------
    def _send(self, status: int, body: bytes, content_type: str, extra: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        if extra:
            for key, value in extra.items():
                self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _error(self, status: int, code: str, message: str, hint: str = "") -> None:
        self._json(status, {"ok": False, "error": {"code": code, "message": message, "hint": hint}})

    def _body(self) -> dict[str, Any]:
        raw_length = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_length)
        except ValueError:
            raise ApiError(400, "bad_request", "请求格式不正确。") from None
        if length < 0 or length > MAX_BODY_BYTES:
            # 没有读取超限请求体，不能在这个连接上继续解析下一条请求。
            self.close_connection = True
            raise ApiError(413, "bad_request", "请求内容过大，已拒绝。")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiError(400, "bad_request", "请求不是有效的 JSON。") from None
        if not isinstance(value, dict):
            raise ApiError(400, "bad_request", "请求格式不正确。")
        return value

    def _host_info(self) -> tuple[str, int] | None:
        """解析 Host，拒绝带用户信息、路径或多余端口的畸形值。"""
        raw = self.headers.get("Host", "")
        try:
            parsed = urlsplit("//" + raw)
            if (
                not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path not in {"", "/"}
                or parsed.query
                or parsed.fragment
            ):
                return None
            return parsed.hostname.lower(), parsed.port
        except ValueError:
            return None

    def _client_is_loopback(self) -> bool:
        try:
            return ipaddress.ip_address(self.client_address[0]).is_loopback
        except ValueError:
            return False

    def _is_desktop_request(self, host_info: tuple[str, int] | None) -> bool:
        """桌面权限同时要求回环客户端与回环 Host，不能只靠可伪造的 Host。"""
        return bool(
            host_info
            and self._client_is_loopback()
            and host_info[0] in LOOPBACK_HOSTS
            and host_info[1] == self.server.server_address[1]
        )

    def _is_lan_request(self, host_info: tuple[str, int] | None) -> bool:
        """手机只在 Host 正是本次连接的局域网接口地址时进入，阻止 DNS 重绑定。"""
        if not self.server.mobile_enabled or not host_info:
            return False
        host, port = host_info
        if port != self.server.server_address[1] or host in LOOPBACK_HOSTS:
            return False
        try:
            host_ip = ipaddress.IPv4Address(host)
            local_ip = ipaddress.IPv4Address(self.connection.getsockname()[0])
        except (OSError, ValueError):
            return False
        return bool(host_ip == local_ip and not host_ip.is_loopback and not host_ip.is_link_local)

    def _same_origin(self, host_info: tuple[str, int]) -> bool:
        """有 Origin 的浏览器写请求必须与当前页的 Host 完全同源。"""
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        try:
            parsed = urlsplit(origin)
            return (
                parsed.scheme == "http"
                and (parsed.hostname or "").lower() == host_info[0]
                and parsed.port == host_info[1]
                and parsed.username is None
                and parsed.password is None
                and parsed.path == ""
                and parsed.query == ""
                and parsed.fragment == ""
            )
        except ValueError:
            return False

    def _has_mobile_session(self) -> bool:
        raw = "; ".join(self.headers.get_all("Cookie") or [])
        if not raw:
            return False
        try:
            jar = SimpleCookie()
            jar.load(raw)
        except CookieError:
            return False
        morsel = jar.get(MOBILE_COOKIE)
        return bool(morsel and self.server.mobile_session_matches(morsel.value))

    def _discard_unread_body(self) -> None:
        """拒绝带请求体的跨站请求前先排空小请求体，避免 Windows 回环连接被重置。"""
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return
        if 0 < length <= MAX_BODY_BYTES:
            try:
                self.rfile.read(length)
            except (OSError, ValueError):
                pass

    def _dispatch(self, method: str) -> None:
        parts = urlsplit(self.path)
        path = parts.path
        query = parse_qs(parts.query, keep_blank_values=True)
        host_info = self._host_info()
        desktop_request = self._is_desktop_request(host_info)
        lan_request = self._is_lan_request(host_info)
        # Android 独立版只监听回环，但仍必须持有本次进程的随机入口凭证。
        # 不能因为请求来自 localhost 就授予桌面权限：同一台手机上的其他 App
        # 也可能访问回环端口，所以这里仍按手机端的最小权限范围处理。
        embedded_request = self.server.embedded_mobile and desktop_request
        if host_info is None or not (desktop_request or lan_request):
            self._discard_unread_body()
            self.close_connection = True
            self._error(403, "forbidden_host", "这个地址不能访问破幕观测站。", "请使用启动窗口显示的本地地址；手机请重新扫描电脑端「导入数据」里的二维码。")
            return

        # 专属链接是进入手机页面的唯一入口：校验成功后换成 HttpOnly 会话 Cookie。
        if method == "GET" and path.startswith("/m/") and path not in {"/m/", "/m/index.html"}:
            token = path[3:]
            if self.server.mobile_token_matches(token):
                self._send(
                    303,
                    b"",
                    "text/plain; charset=utf-8",
                    {
                        "Location": "/m",
                        "Set-Cookie": f"{MOBILE_COOKIE}={self.server.mobile_session()}; Path=/; HttpOnly; SameSite=Strict",
                    },
                )
            else:
                page = EMBEDDED_LINK_INVALID if embedded_request else MOBILE_LINK_INVALID
                self._send(404, page, "text/html; charset=utf-8")
            return

        mobile_request = lan_request or embedded_request
        if mobile_request:
            if not self._has_mobile_session():
                if method == "POST":
                    self._discard_unread_body()
                if path.startswith("/api/"):
                    if embedded_request:
                        self._error(
                            401,
                            "mobile_auth_required",
                            "本机访问凭证已失效。",
                            "请完全退出并重新打开破幕观测站；账簿仍保存在这台手机上。",
                        )
                    else:
                        self._error(
                            401,
                            "mobile_auth_required",
                            "手机访问链接已失效。",
                            "请回到电脑上的破幕观测站，打开「导入数据」刷新手机链接，再用手机重新扫描二维码。",
                        )
                else:
                    page = EMBEDDED_SESSION_REQUIRED if embedded_request else MOBILE_SESSION_REQUIRED
                    self._send(401, page, "text/html; charset=utf-8")
                return
            if not embedded_request and path in UPDATE_POST:
                if method == "POST":
                    self._discard_unread_body()
                self._error(
                    403,
                    "desktop_only",
                    "更新检查只能在电脑端或 Android 独立版使用。",
                    "请回到电脑上的破幕观测站或打开 Android App 的「关于」页。",
                )
                return
            if method == "GET" and path in {"/", "/index.html"}:
                self._send(302, b"", "text/plain; charset=utf-8", {"Location": "/m"})
                return
            if method == "GET":
                mobile_static = {
                    "/m", "/m/", "/m/index.html", "/app.css", "/app.js", "/qrcode.js", "/favicon.svg", "/author-avatar.webp",
                    "/thanks-avatar.webp",
                }
                if path.startswith("/api/"):
                    if path not in MOBILE_GET:
                        self._error(403, "desktop_only", "这个功能只能在电脑端使用。", "手机端只开放导入和查看记录，请回到电脑端操作此功能。")
                        return
                elif path not in mobile_static and not path.startswith("/assets/art/") and path not in NEWS_FILES:
                    self._send(404, b"Not Found", "text/plain; charset=utf-8")
                    return
            elif method == "POST" and path not in MOBILE_POST:
                self._discard_unread_body()
                self.close_connection = True
                self._error(403, "desktop_only", "这个功能只能在电脑端使用。", "手机端只开放导入和查看记录，请回到电脑端操作此功能。")
                return

        if method == "POST" and ((mobile_request and not self.headers.get("Origin")) or not self._same_origin(host_info)):
            self._discard_unread_body()
            self.close_connection = True
            self._error(403, "forbidden_origin", "已拒绝来自其他网页的请求。")
            return
        service = self.server.service
        try:
            if method == "GET" and path in PAGE_PATHS:
                name, content_type = STATIC_FILES["/"]
                file_path = (self.server.web_dir / name).resolve()
                if file_path.parent != self.server.web_dir.resolve() or not file_path.is_file():
                    self._send(404, b"Not Found", "text/plain; charset=utf-8")
                    return
                self._send(200, file_path.read_bytes(), content_type)
                return
            if method == "GET" and path in STATIC_FILES:
                name, content_type = STATIC_FILES[path]
                file_path = (self.server.web_dir / name).resolve()
                if file_path.parent != self.server.web_dir.resolve() or not file_path.is_file():
                    self._send(404, b"Not Found", "text/plain; charset=utf-8")
                    return
                self._send(200, file_path.read_bytes(), content_type)
                return
            if method == "GET" and path.startswith("/assets/art/"):
                art_file, content_type = resolve_art_request(path, self.server.web_dir)
                if art_file is None:
                    self._send(404, b"Not Found", "text/plain; charset=utf-8")
                    return
                self._send(200, art_file.read_bytes(), content_type)
                return
            if method == "GET" and path in NEWS_FILES:
                name, content_type = NEWS_FILES[path]
                news_root = (self.server.web_dir / "assets" / "news").resolve()
                file_path = (news_root / name).resolve()
                if file_path.parent != news_root or not file_path.is_file():
                    self._send(404, b"Not Found", "text/plain; charset=utf-8")
                    return
                self._send(200, file_path.read_bytes(), content_type)
                return
            if method == "GET" and path == "/api/health":
                self._json(200, {"ok": True, "app": "silver-ledger", "version": __version__, "game_version": __game_version__, "edition": __edition__})
                return
            if method == "GET" and path == "/api/bootstrap":
                account = (query.get("account") or [""])[0]
                self._json(200, {"ok": True, **service.bootstrap(account, include_cache=not mobile_request)})
                return
            if method == "GET" and path == "/api/mobile/access":
                self._json(200, {"ok": True, **self.server.mobile_access()})
                return
            if method == "GET" and path == "/api/clipboard/status":
                self._json(200, {"ok": True, **service.clipboard_status()})
                return
            if method == "GET" and path == "/api/records":
                def one(name: str, default: str = "") -> str:
                    return (query.get(name) or [default])[0]
                try:
                    limit = int(one("limit", "100"))
                    offset = int(one("offset", "0"))
                except ValueError:
                    raise ApiError(400, "bad_request", "分页参数不正确。") from None
                result = service.records(
                    one("account"),
                    scope=one("scope", "gold"),
                    pool_type=one("pool_type"),
                    query=one("q")[:100],
                    limit=limit,
                    offset=offset,
                )
                self._json(200, {"ok": True, **result})
                return
            if method == "GET" and path == "/api/export":
                fmt = (query.get("format") or ["json"])[0]
                if fmt not in {"json", "csv"}:
                    raise ApiError(400, "bad_request", "不支持的导出格式。")
                mime, filename, content = service.export((query.get("account") or [""])[0], fmt)
                self._send(
                    200, content.encode("utf-8"), mime,
                    {"Content-Disposition": f'attachment; filename="{filename}"'},
                )
                return
            if method == "POST":
                body = self._body()
                if path == "/api/mobile/rotate":
                    self._json(200, {"ok": True, **self.server.rotate_mobile_access()})
                    return
                if path == "/api/update/check":
                    self._json(200, {"ok": True, "update": service.check_updates(body.get("manual", False))})
                    return
                if path == "/api/update/settings":
                    self._json(200, {"ok": True, "update": service.save_update_settings(body)})
                    return
                if path == "/api/import/direct":
                    result = service.import_direct()
                elif path == "/api/import/cache":
                    result = service.import_from_cache()
                elif path == "/api/import/link":
                    result = service.import_from_link(body.get("link"))
                elif path == "/api/import/file":
                    result = service.import_file(body.get("filename"), body.get("content"))
                elif path == "/api/clipboard/capture":
                    result = service.capture_clipboard()
                elif path == "/api/clipboard/import":
                    result = service.import_clipboard()
                elif path == "/api/clipboard/reset":
                    result = service.reset_clipboard()
                elif path == "/api/account/delete":
                    result = service.delete_account(body.get("account_key", ""))
                elif path == "/api/settings":
                    result = service.save_settings(body)
                else:
                    raise ApiError(404, "not_found", "没有这个接口。")
                self._json(200, result)
                return
            raise ApiError(404, "not_found", "没有这个页面或接口。")
        except GachaError as error:
            status = 502 if error.code in {"bad_response", "network_error", "unexpected_redirect"} else (503 if error.code == "network_busy" else 422)
            self._error(status, error.code, error.message, error.hint)
        except ImportFileError as error:
            self._error(422, error.code, error.message, error.hint)
        except ClipboardError as error:
            self._error(422, error.code, error.message, error.hint)
        except CacheNotFound as error:
            self._error(422, "cache_not_found", str(error), "打开游戏记录页后稍等片刻，再试一次。")
        except SettingsError as error:
            self._error(400, "invalid_request", str(error))
        except ApiError as error:
            self._error(error.status, error.code, error.message, error.hint)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception:
            # 只在控制台记录异常类型和本地栈，不打印请求体或 URL 参数。
            print("[silver-ledger] 未处理的请求错误:", file=sys.stderr)
            traceback.print_exc(limit=4)
            try:
                self._error(500, "internal_error", "工具遇到意外问题，本次没有写入不完整的数据。", "请重试；若持续出现，可查看控制台信息。")
            except Exception:
                pass

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def do_HEAD(self) -> None:  # noqa: N802
        self._dispatch("GET")


def make_server(
    service: LedgerService,
    host: str = "127.0.0.1",
    port: int = 8765,
    web_dir: Path = WEB_DIR,
    *,
    mobile_enabled: bool | None = None,
    embedded_mobile: bool = False,
) -> LedgerServer:
    if embedded_mobile and host not in LOOPBACK_HOSTS:
        raise ValueError("内嵌手机端只能监听回环地址。")
    if mobile_enabled is None:
        mobile_enabled = host in {"0.0.0.0", "::"} or embedded_mobile
    return LedgerServer(
        (host, port),
        service,
        web_dir,
        mobile_enabled=mobile_enabled,
        embedded_mobile=embedded_mobile,
    )
