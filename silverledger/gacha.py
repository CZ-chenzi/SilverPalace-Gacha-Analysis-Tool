"""官方破幕记录页的只读客户端。

这个模块只做三件事：校验玩家提供的官方临时链接、从官方记录页读取短时凭证、
按官方前端的游标方式取回最近六个月的破幕记录。凭证只保存在本次调用的内存里。
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from http.cookiejar import CookieJar
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import (
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    Request,
    build_opener,
)


OFFICIAL_HOST = "pd-release-cn-gacha.happyelement.com.cn"
OFFICIAL_SCHEME = "https"
REDIRECT_PATH = "/gacha/redirect"
RECORD_PATH_PREFIX = "/c_zh/gacha"
LIST_PATH = "/server/index.php/gacha/get_list"
MAX_PAGES = 200
MAX_RESPONSE_BYTES = 24 * 1024 * 1024
DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


class GachaError(Exception):
    """可直接展示给用户的导入错误；消息中绝不包含链接、票据或令牌。"""

    def __init__(self, code: str, message: str, hint: str = ""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message, "hint": self.hint}


REFRESH_HINT = "请回到游戏，重新打开一次「破幕记录」，等列表加载完成后，再回来点击导入。"

_RESULT_ERRORS = {
    "invalid_ticket": GachaError(
        "ticket_expired", "这张记录页凭证已失效，未写入任何数据。", REFRESH_HINT
    ),
    "gacha_login_expired": GachaError(
        "ticket_expired", "游戏登录状态已过期，未写入任何数据。", REFRESH_HINT
    ),
    "invalid_sign": GachaError(
        "link_invalid", "记录链接的签名没有通过官方校验。请重新打开「破幕记录」后再试。", REFRESH_HINT
    ),
    "invalid_time": GachaError(
        "link_expired", "记录链接的时间校验未通过，可能已经过期。", REFRESH_HINT
    ),
    "invalid_params": GachaError(
        "link_invalid", "官方页面没有接受这条记录链接的参数。", REFRESH_HINT
    ),
    "invalid_lang": GachaError(
        "link_invalid", "官方页面没有接受这条记录链接的语言参数。", REFRESH_HINT
    ),
    "network_busy": GachaError(
        "network_busy", "官方记录服务正在繁忙，请稍后再试。", "本次没有写入数据，稍后重试即可。"
    ),
}


def _refresh_error(message: str = "官方记录页没有返回可用的会话。") -> GachaError:
    return GachaError("ticket_expired", message + "未写入任何数据。", REFRESH_HINT)


def _error_for_result(result: str) -> GachaError:
    return _RESULT_ERRORS.get(result, GachaError(
        "ticket_expired",
        "官方记录页没有返回可用的登录状态，未写入任何数据。",
        REFRESH_HINT,
    ))


@dataclass(frozen=True)
class Snapshot:
    rows: list[dict[str, Any]]  # 已按时间从旧到新排列
    pages: int
    total_pages: int
    account_key: str


def account_key_for(host: str, world_id: Any, role_id: Any) -> str:
    """用角色和服务器 ID 的不可逆摘要区分账号，不保存原始 ID。

    官方链接导入与桌面端一键读取共用同一算法，确保同一角色归入同一账簿。
    """
    role_id = str(role_id).strip() if role_id is not None else ""
    world_id = str(world_id).strip() if world_id is not None else ""
    if not role_id or not world_id:
        raise GachaError(
            "unsupported_link",
            "这条链接缺少账号标识，无法安全地归档到独立账簿。",
            "请在游戏内重新打开「破幕记录」，使用最新生成的完整链接。",
        )
    material = f"silver-ledger/account/v1|{host}|{world_id}|{role_id}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()[:12]


def account_key_from_link(link: str, host: str = OFFICIAL_HOST) -> str:
    """用官方临时链接中的角色和服务器 ID 生成不可逆账簿键。"""
    parts = urlsplit(link)
    query = parse_qs(parts.query, keep_blank_values=True)
    role_id = (query.get("role_id") or [""])[0]
    world_id = (query.get("world_id") or [""])[0]
    return account_key_for(host, world_id, role_id)


def validate_official_link(raw_link: str, host: str = OFFICIAL_HOST, scheme: str = OFFICIAL_SCHEME) -> str:
    """只接受指向官方记录跳转页的 HTTPS 链接，拒绝任意 URL 抓取。"""
    if not isinstance(raw_link, str):
        raise GachaError("unsupported_link", "没有收到有效的记录链接。")
    link = raw_link.strip().replace("&amp;", "&")
    if not link or len(link) > 12000 or any(ch in link for ch in ("\r", "\n", "\x00")):
        raise GachaError("unsupported_link", "这不是一条有效的破幕记录链接。")
    try:
        parts = urlsplit(link)
        port = parts.port
    except ValueError:
        raise GachaError("unsupported_link", "链接格式不正确，请重新复制。") from None
    if (
        parts.scheme.lower() != scheme
        or (parts.hostname or "").lower() != host.lower()
        or port is not None
        or parts.username is not None
        or parts.password is not None
        or parts.path != REDIRECT_PATH
    ):
        raise GachaError(
            "unsupported_link",
            "这不是《白银之城》官方破幕记录链接，工具仅连接官方记录页。",
            "请使用从本机游戏记录里读取的链接，而不是其它网站或短链接。",
        )
    query = parse_qs(parts.query, keep_blank_values=True)
    if not query.get("role_id", [""])[0] or not query.get("world_id", [""])[0]:
        raise GachaError(
            "unsupported_link",
            "这条链接缺少账号标识，无法识别对应的账簿。",
            "请在游戏内重新打开「破幕记录」后再试。",
        )
    return link


def _unescape_js_string(value: str) -> str:
    """处理官方内嵌脚本可能出现的简单反斜杠转义。"""
    if "\\" not in value:
        return value
    try:
        return json.loads(f'"{value}"')
    except (ValueError, json.JSONDecodeError):
        return value


_TOKEN_RE = re.compile(r"""window\.GACHA_ACCESS_TOKEN\s*=\s*(["'])(.*?)\1\s*;?""")
_LIST_URL_RE = re.compile(r"""window\.GACHA_LIST_URL\s*=\s*(["'])(.*?)\1\s*;?""")
_TOKEN_OK = re.compile(r"^[A-Za-z0-9._~+/=-]{1,4096}$")


def parse_record_page(
    html: str,
    final_url: str = "",
    host: str = OFFICIAL_HOST,
    scheme: str = OFFICIAL_SCHEME,
) -> tuple[str, str]:
    """从成功的官方记录页解析短时 access token 和列表接口地址。

    返回 (token, list_url)。list_url 会被规范为官方 origin 下的同源绝对地址。
    """
    result = ""
    if final_url:
        result = (parse_qs(urlsplit(final_url).query).get("result") or [""])[0]
    if result and result != "success":
        raise _error_for_result(result)
    token_match = _TOKEN_RE.search(html)
    token = _unescape_js_string(token_match.group(2)).strip() if token_match else ""
    if not token or not _TOKEN_OK.fullmatch(token):
        # 过期页面会把 result 写在跳转后的查询串里，也写在给玩家看的提示中。
        for key in _RESULT_ERRORS:
            if key in (final_url or "") or key in html:
                raise _error_for_result(key)
        raise _refresh_error()
    list_match = _LIST_URL_RE.search(html)
    raw_list_url = _unescape_js_string(list_match.group(2)).strip() if list_match else ""
    if not raw_list_url:
        raise GachaError(
            "bad_response", "官方记录页的结构发生了变化，暂时无法读取记录。",
            "工具没有写入任何数据，请反馈此问题等待适配。",
        )
    origin = f"{scheme}://{host}"
    list_url = urljoin(origin + "/", raw_list_url)
    lp = urlsplit(list_url)
    try:
        port = lp.port
    except ValueError:
        port = -1
    if (
        lp.scheme.lower() != scheme
        or (lp.hostname or "").lower() != host.lower()
        or port is not None
        or lp.username is not None
        or lp.password is not None
        or lp.path != LIST_PATH
        or lp.fragment
    ):
        raise GachaError("bad_response", "官方记录页返回了不受信任的数据接口。")
    return token, f"{origin}{LIST_PATH}"


def _normalise_row(item: Any) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise GachaError("bad_response", "官方记录格式发生变化，已停止导入且未写入数据。")
    fields: dict[str, str] = {}
    for source, target, limit in (
        ("item_name", "item_name", 120),
        ("item_type_name", "item_type", 40),
        ("pool_type_name", "pool_type", 60),
        ("date", "occurred_at", 40),
    ):
        value = item.get(source)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise GachaError("bad_response", "官方记录中出现了无法识别的字段，已停止导入且未写入数据。")
        fields[target] = value.strip()
    try:
        level = int(item.get("level"))
    except (TypeError, ValueError):
        raise GachaError("bad_response", "官方记录中的品质字段无法识别，已停止导入且未写入数据。") from None
    if isinstance(item.get("level"), bool) or level < 0 or level > 4:
        raise GachaError("bad_response", "官方记录中出现了未知的品质等级，已停止导入且未写入数据。")
    fields["level"] = level
    return fields


def validate_list_response(payload: Any) -> dict[str, Any]:
    """校验 get_list 的公共外层结构并返回 data，不解释分页数字。

    官方桌面端接口后续页的 total_page 并不可靠，自动读取只把 next_cursor 作为
    分页依据；这个函数供它复用错误分类和记录列表校验，不负责分页判断。
    """
    if not isinstance(payload, dict):
        raise GachaError("bad_response", "官方记录接口返回了无法识别的内容。")
    try:
        code = int(payload.get("code"))
    except (TypeError, ValueError):
        code = -1
    if code != 0:
        desc = payload.get("desc") or payload.get("message") or ""
        if isinstance(desc, str) and desc:
            if desc in _RESULT_ERRORS:
                raise _error_for_result(desc)
            for key in ("invalid_ticket", "gacha_login_expired", "invalid_sign", "invalid_time"):
                if key in desc:
                    raise _error_for_result(key)
        raise GachaError(
            "official_rejected", "官方记录服务暂时没有返回数据，本次未写入任何内容。",
            "请重新打开「破幕记录」后再试。",
        )
    data = payload.get("data")
    if not isinstance(data, dict):
        raise GachaError("bad_response", "官方记录接口缺少数据内容，本次未写入任何内容。")
    log_data = data.get("log_data")
    if not isinstance(log_data, list) or len(log_data) > 5000:
        raise GachaError("bad_response", "官方记录接口的分页内容无法识别，本次未写入任何内容。")
    return data


def parse_list_payload(payload: Any, page: int, max_pages: int = MAX_PAGES) -> tuple[list[dict[str, Any]], int, str | None]:
    """校验 get_list 的 JSON。返回 (规范化记录, 总页数, 下一页 cursor 或 None)。"""
    data = validate_list_response(payload)
    log_data = data["log_data"]
    try:
        total_pages = int(data.get("total_page", 1))
    except (TypeError, ValueError):
        raise GachaError("bad_response", "官方记录接口返回了无效的页数。") from None
    if total_pages < 1 or total_pages > max_pages:
        raise GachaError("bad_response", "官方记录的页数超出预期范围，已停止导入。")
    rows = [_normalise_row(item) for item in log_data]
    next_cursor: str | None = None
    if page < total_pages:
        value = data.get("next_cursor")
        if value is None or value == "":
            raise GachaError(
                "bad_response", "官方记录的分页游标缺失，为避免只导入一部分数据已停止。",
                "本次未写入任何内容，请稍后重试。",
            )
        next_cursor = str(value)
    return rows, total_pages, next_cursor


class _SafeRedirect(HTTPRedirectHandler):
    """只跟随到同一个官方主机的重定向，防止链接被利用为任意抓取。"""

    def __init__(self, host: str, scheme: str):
        super().__init__()
        self.host = host.lower()
        self.scheme = scheme.lower()

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        target = urljoin(req.full_url, newurl)
        try:
            parsed = urlsplit(target)
            port = parsed.port
        except ValueError:
            raise GachaError("unexpected_redirect", "官方链接跳转到了无法识别的地址，已停止。") from None
        if (
            parsed.scheme.lower() != self.scheme
            or (parsed.hostname or "").lower() != self.host
            or port is not None
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise GachaError("unexpected_redirect", "记录链接试图跳转到非官方网站，已拒绝访问。")
        return super().redirect_request(req, fp, code, msg, headers, target)


class GachaClient:
    """一次导入使用一个客户端实例；CookieJar、令牌均只存在于实例内存。"""

    def __init__(
        self,
        *,
        host: str = OFFICIAL_HOST,
        scheme: str = OFFICIAL_SCHEME,
        timeout: float = 15.0,
        max_pages: int = MAX_PAGES,
        clock_ms: Callable[[], int] | None = None,
        ua: str = DEFAULT_UA,
    ):
        self.host = host.lower()
        self.scheme = scheme.lower()
        self.timeout = timeout
        self.max_pages = max_pages
        self.clock_ms = clock_ms or (lambda: int(time.time() * 1000))
        self.ua = ua
        self.cookies = CookieJar()
        self.opener = build_opener(
            HTTPCookieProcessor(self.cookies), _SafeRedirect(self.host, self.scheme)
        )

    def _request(self, url: str, headers: dict[str, str] | None = None) -> tuple[bytes, str]:
        request_headers = {
            "User-Agent": self.ua,
            "Accept": "*/*",
            "Accept-Encoding": "identity",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        if headers:
            request_headers.update(headers)
        request = Request(url, headers=request_headers, method="GET")
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise GachaError("bad_response", "官方页面返回的内容过大，已停止读取。")
                return body, response.geturl()
        except GachaError:
            raise
        except HTTPError as error:
            code = error.code
            try:
                error.close()
            except Exception:
                pass
            if code in (401, 403):
                raise _refresh_error("官方记录服务拒绝了这次会话。") from None
            if code == 429:
                raise GachaError(
                    "network_busy", "官方记录服务请求较多，请稍等片刻再试。", "本次未写入任何数据。"
                ) from None
            raise GachaError(
                "network_error", "连接官方记录服务时遇到问题，本次未写入任何数据。",
                "请确认网络正常后重试。",
            ) from None
        except (URLError, TimeoutError, OSError):
            raise GachaError(
                "network_error", "没有成功连接到官方记录服务，本次未写入任何数据。",
                "请检查网络或稍后再试；已录入的账簿不受影响。",
            ) from None

    def import_from_link(self, raw_link: str) -> Snapshot:
        link = validate_official_link(raw_link, self.host, self.scheme)
        account_key = account_key_from_link(link, self.host)
        body, final_url = self._request(link)
        html = body.decode("utf-8", "replace")
        token, list_url = parse_record_page(html, final_url, self.host, self.scheme)
        rows, pages = self._fetch_all(token, list_url)
        return Snapshot(rows=rows, pages=pages, total_pages=pages, account_key=account_key)

    def _fetch_all(self, token: str, list_url: str) -> tuple[list[dict[str, Any]], int]:
        page = 1
        cursor = ""
        all_rows: list[dict[str, Any]] = []
        total_pages: int | None = None
        while page <= self.max_pages:
            query = urlencode({"page": str(page), "cursor": cursor, "t": str(self.clock_ms())})
            body, _ = self._request(
                f"{list_url}?{query}",
                {
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json, text/plain, */*",
                    "Referer": f"{self.scheme}://{self.host}{RECORD_PATH_PREFIX}",
                },
            )
            try:
                payload = json.loads(body.decode("utf-8-sig"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise GachaError("bad_response", "官方记录接口返回了非 JSON 内容，本次未写入任何数据。") from None
            rows, reported_pages, next_cursor = parse_list_payload(payload, page, self.max_pages)
            if total_pages is None:
                total_pages = reported_pages
            elif reported_pages != total_pages:
                # 导入期间分页总数发生变化：重试即可获得完整的新快照，不在此处拼接半份数据。
                raise GachaError(
                    "snapshot_changed", "导入期间官方记录发生了更新，本次未写入任何数据。",
                    "请稍后重新导入，获取完整的新快照。",
                )
            all_rows.extend(rows)
            if page >= total_pages:
                break
            if not next_cursor:
                raise GachaError(
                    "bad_response", "官方记录的分页游标缺失，本次未写入任何数据。",
                    "请稍后重试。",
                )
            cursor = next_cursor
            page += 1
        if total_pages is None or page < total_pages:
            raise GachaError("bad_response", "未能读取完整的破幕记录，本次未写入任何数据。")
        # 官方页面第 1 页是最新记录；内部统一为从旧到新的时间顺序。
        if all_rows:
            if all_rows[0]["occurred_at"] >= all_rows[-1]["occurred_at"]:
                all_rows.reverse()
        return all_rows, page


def extract_ticket_failure(html: str, final_url: str) -> GachaError | None:
    """供测试/诊断使用：检查一个已下载的过期记录页，不访问网络、不提取凭证。"""
    result = (parse_qs(urlsplit(final_url).query).get("result") or [""])[0]
    if result and result != "success":
        return _error_for_result(result)
    if "window.GACHA_ACCESS_TOKEN = \"\"" in html:
        return _refresh_error()
    return None
