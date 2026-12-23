"""本地抽卡立绘：按物品名称找到随工具附带的图片，并安全映射为站内地址。"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote, unquote


ART_DIR = Path(__file__).resolve().parent / "web" / "assets" / "art"
ART_PREFIX = "/assets/art/"
ART_TYPES = {
    ".webp": "image/webp",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def art_manifest(directory: Path | None = None) -> dict[str, str]:
    """返回 {游戏内物品原名: 站内图片地址}；没有图片的物品由前端继续显示首字。"""
    root = (ART_DIR if directory is None else directory).resolve()
    if not root.is_dir():
        return {}
    result: dict[str, str] = {}
    for path in sorted(root.iterdir(), key=lambda item: item.name):
        if path.is_file() and path.suffix.lower() in ART_TYPES and path.stem not in result:
            result[path.stem] = ART_PREFIX + quote(path.name)
    return result


def resolve_art_request(request_path: str, web_dir: Path) -> tuple[Path | None, str]:
    """解析 /assets/art/<文件名>。只接受 art 目录下的单层图片，不越界。"""
    if not request_path.startswith(ART_PREFIX):
        return None, ""
    relative = unquote(request_path[len(ART_PREFIX):])
    if not relative or "/" in relative or "\\" in relative or "\x00" in relative or relative in {".", ".."}:
        return None, ""
    root = (web_dir / "assets" / "art").resolve()
    candidate = (root / relative).resolve()
    content_type = ART_TYPES.get(candidate.suffix.lower())
    if candidate.parent != root or not content_type or not candidate.is_file():
        return None, ""
    return candidate, content_type
