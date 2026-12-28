"""从已经构建好的发布附件生成客户端读取的 release/update.json。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from silverledger import __version__  # noqa: E402
from silverledger.update import (  # noqa: E402
    PLATFORM_ASSETS,
    RELEASES_URL,
    REPOSITORY,
    UPDATE_SCHEMA,
    notes_from_markdown,
    parse_manifest,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def android_version_code(gradle: Path) -> int:
    text = gradle.read_text(encoding="utf-8")
    matched = re.search(r"(?m)^\s*versionCode\s*=\s*(\d+)\s*$", text)
    if not matched:
        raise ValueError(f"没有在 {gradle} 中找到 versionCode。")
    return int(matched.group(1))


def build_manifest(
    *,
    version: str,
    version_code: int,
    release_dir: Path,
    notes_file: Path,
    published_at: str = "",
) -> dict:
    notes = notes_from_markdown(notes_file.read_text(encoding="utf-8"))
    downloads = {}
    for platform, template in PLATFORM_ASSETS.items():
        filename = template.format(version=version)
        asset = release_dir / filename
        if not asset.is_file():
            raise FileNotFoundError(f"缺少发布附件：{asset}")
        downloads[platform] = {
            "filename": filename,
            "url": f"https://github.com/{REPOSITORY}/releases/download/{version}/{filename}",
            "size": asset.stat().st_size,
            "sha256": sha256_file(asset),
        }
    downloads["android"]["version_code"] = version_code
    payload = {
        "schema": UPDATE_SCHEMA,
        "version": version,
        "published_at": published_at,
        "release_url": f"{RELEASES_URL}/tag/{version}",
        "notes": notes,
        "downloads": downloads,
    }
    # 写盘前用客户端实际使用的严格校验器检查，避免发布损坏的清单。
    return parse_manifest(payload)


def main() -> None:
    parser = argparse.ArgumentParser(description="从 release 中已构建的附件生成更新清单。")
    parser.add_argument("--version", default=__version__, help="版本号 YY-MMDD；默认使用当前代码版本")
    parser.add_argument("--android-version-code", type=int, help="Android versionCode；默认读取 build.gradle")
    parser.add_argument("--published-at", default="", help="可选的 ISO 8601 发布时间")
    parser.add_argument("--release-dir", type=Path, default=ROOT / "release")
    parser.add_argument("--notes-file", type=Path, help="发布说明 Markdown；默认 docs/releases/<版本>.md")
    parser.add_argument("--output", type=Path, help="清单输出路径；默认 release/update.json")
    args = parser.parse_args()
    release_dir = args.release_dir.resolve()
    output = (args.output or (release_dir / "update.json")).resolve()
    notes_file = (args.notes_file or (ROOT / "docs" / "releases" / f"{args.version}.md")).resolve()
    code = args.android_version_code
    if code is None:
        code = android_version_code(ROOT / "android" / "app" / "build.gradle")
    payload = build_manifest(
        version=args.version,
        version_code=code,
        release_dir=release_dir,
        notes_file=notes_file,
        published_at=args.published_at,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"已生成更新清单：{output}（版本 {payload['version']}，Android 构建号 {code}）")


if __name__ == "__main__":
    main()
