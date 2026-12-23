#!/usr/bin/env python3
"""破幕观测站启动入口。

默认打开电脑本地的 http://127.0.0.1:8765/，同时提供凭随机链接进入的局域网手机导入页。
桌面版在「导入数据」中以一键读取为主入口，并保留手机扫码、剪贴板、官方临时链接与 CSV / JSON 备份等导入方式。
若只需本机使用，可加 --local-only 关闭局域网监听与手机端入口。
"""

from __future__ import annotations

import argparse
import errno
import os
import sys
import threading
import webbrowser
from pathlib import Path

from silverledger import __version_label__
from silverledger.clipboard import ClipboardWatcher
from silverledger.db import Database, default_data_dir
from silverledger.server import make_server
from silverledger.service import LedgerService


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def _banner(url: str, data_dir: Path, mobile_access: dict | None = None) -> str:
    lines = [
        "",
        "  ┌────────────────────────────────────────────────────┐",
        "  │  破幕观测站 · POMU OBSERVATORY                     │",
        "  │  《白银之城》破幕记录 · 本地分析工具               │",
        "  └────────────────────────────────────────────────────┘",
        "",
        f"  电脑访问：{url}",
        f"  账簿位置：{data_dir}",
        "",
    ]
    access = mobile_access or {}
    if not access.get("enabled"):
        lines.append("  手机端导入：已关闭（仅本机模式）。")
    else:
        urls = access.get("urls") or []
        if urls:
            lines.extend(
                [
                    "  手机端导入（手机与电脑需连接同一 Wi-Fi / 局域网）：",
                    f"    {urls[0]}",
                    "    也可以扫描电脑「导入数据」页显示的二维码。",
                ]
            )
            if len(urls) > 1:
                lines.append("    若手机打不开，可在「导入数据」页切换其他地址。")
        else:
            lines.append("  手机端导入：未检测到局域网地址，请先连接 Wi-Fi 或以太网。")
        lines.append("  首次启动若 Windows 防火墙询问，请允许在专用网络中访问。")
    lines.extend(
        [
            "",
            "  浏览器通常会自动打开电脑页面。若没有，请手动复制上面的网址。",
            "  关闭此窗口，或按 Ctrl+C，即可退出工具。",
            "",
            "  电脑端主入口：在「导入数据」页点击「一键读取全部卡池」。",
            "  其他导入方式：手机扫码、剪贴板逐页收集，或导入官方临时链接 / CSV·JSON 备份文件。",
            "",
        ]
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="破幕观测站",
        description="破幕观测站：《白银之城》破幕抽卡记录的本地统计与分析工具。",
    )
    parser.add_argument("--port", type=int, default=8765, help="本机服务端口（默认 8765；被占用时自动换下一个）")
    parser.add_argument("--no-browser", action="store_true", help="启动时不自动打开默认浏览器")
    parser.add_argument("--data-dir", type=Path, default=None, help="自定义本地账簿目录（默认使用项目的 data 目录）")
    parser.add_argument("--local-only", action="store_true", help="关闭手机端导入，只监听本机回环地址")
    parser.add_argument("--version", action="version", version=f"破幕观测站 {__version_label__}")
    return parser


def _open_browser(url: str) -> None:
    try:
        webbrowser.open(url, new=2)
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    args = build_parser().parse_args(argv)
    if not 1 <= args.port <= 65535:
        print("端口应在 1–65535 之间。", file=sys.stderr)
        return 2
    data_dir = (args.data_dir or default_data_dir()).expanduser().resolve()
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        db = Database(data_dir / "silver-ledger.db")
    except OSError as error:
        print(f"无法创建本地账簿目录或文件：{error}", file=sys.stderr)
        return 1
    service = LedgerService(db)
    server = None
    # 默认监听局域网接口供手机扫码导入；--local-only 时只绑定回环地址。
    # 首选端口被占用时顺延。
    host = "127.0.0.1" if args.local_only else "0.0.0.0"
    for port in range(args.port, min(args.port + 20, 65536)):
        try:
            server = make_server(service, host, port, mobile_enabled=not args.local_only)
            break
        except OSError as error:
            if error.errno not in {errno.EADDRINUSE, errno.EACCES}:
                print(f"无法启动本地服务：{error}", file=sys.stderr)
                return 1
    if server is None:
        print("附近没有可用端口。请关闭占用端口的程序，或用 --port 指定另一个端口。", file=sys.stderr)
        return 1
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/"
    watcher = ClipboardWatcher(service.clipboard)
    try:
        watcher.start()
        server.clipboard_watcher = watcher
    except Exception:
        # 监听失败不影响网页；仍可通过导出数据或手动读取当前页使用。
        watcher = None
    print(_banner(url, data_dir, server.mobile_access()), flush=True)
    if not args.no_browser and not os.environ.get("SILVER_LEDGER_NO_BROWSER"):
        timer = threading.Timer(0.5, lambda: _open_browser(url))
        timer.daemon = True
        timer.start()
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print("\n正在关闭破幕观测站…", flush=True)
    finally:
        if watcher is not None:
            watcher.stop()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
