"""Android 独立客户端的内嵌本机服务。

只监听 127.0.0.1，并复用手机端的最小权限接口。WebView 仍须先打开带随机
凭证的入口地址换取 HttpOnly 会话，之后才能查看、导入和导出账簿；同一台
手机上的其他应用不能仅凭回环地址读取数据。账簿存放在 App 私有目录。
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from .db import Database
from .server import MOBILE_COOKIE, LedgerServer, make_server
from .service import LedgerService


_lock = threading.Lock()
_server: LedgerServer | None = None
_thread: threading.Thread | None = None


def build_mobile_server(data_dir: str | Path) -> LedgerServer:
    """创建供 Android WebView 使用的本机服务，不对局域网开放。"""
    data_path = Path(data_dir)
    data_path.mkdir(parents=True, exist_ok=True)
    service = LedgerService(Database(data_path / "ledger.sqlite3"))
    return make_server(
        service,
        host="127.0.0.1",
        port=0,
        mobile_enabled=True,
        embedded_mobile=True,
    )


def _server_info(server: LedgerServer) -> dict[str, Any]:
    host, port = server.server_address[:2]
    return {
        "host": host,
        "port": int(port),
        "base": f"http://{host}:{port}/",
        "url": server.mobile_entry_url(host),
        "cookie": f"{MOBILE_COOKIE}={server.mobile_session()}",
    }


def start_mobile_server(data_dir: str | Path) -> dict[str, Any]:
    """在后台线程启动服务；同一进程内重复调用返回同一个实例及本次凭证。"""
    global _server, _thread
    with _lock:
        if _server is None:
            server = build_mobile_server(data_dir)
            thread = threading.Thread(
                target=server.serve_forever,
                name="pomu-mobile-server",
                daemon=True,
            )
            thread.start()
            _server = server
            _thread = thread
        return _server_info(_server)


def stop_mobile_server() -> None:
    """关闭当前进程内的服务（供测试或主动退出时使用）。"""
    global _server, _thread
    with _lock:
        server, thread = _server, _thread
        _server = None
        _thread = None
    if server is not None:
        server.shutdown()
        server.server_close()
    if thread is not None:
        thread.join(timeout=3)
