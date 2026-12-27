import unittest
from datetime import datetime
from pathlib import Path

from silverledger import __edition__, __game_version__, __version__

ROOT = Path(__file__).resolve().parents[1]


class ReleaseMetadataTests(unittest.TestCase):
    def test_windows_resource_uses_the_date_version(self):
        date = datetime.strptime(__version__, "%y-%m%d")
        numeric_version = f"{date.year % 100}.{date.month}.{date.day}.0"
        numbers = f"({date.year % 100}, {date.month}, {date.day}, 0)"
        resource = (
            ROOT / "packaging" / "windows" / "version_info.txt"
        ).read_text(encoding="utf-8")
        for marker in (
            f"filevers={numbers}",
            f"prodvers={numbers}",
            f"StringStruct('FileVersion', '{numeric_version}')",
            f"StringStruct('ProductVersion', '{__version__}')",
        ):
            self.assertIn(marker, resource)

    def test_current_release_notes_and_readme_downloads_exist(self):
        notes = (ROOT / "docs" / "releases" / f"{__version__}.md").read_text(encoding="utf-8")
        self.assertIn(f"# 破幕观测站 {__version__}", notes)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"当前版本：**{__version__}**", readme)
        for platform in ("windows-x64.exe", "android.apk"):
            asset = f"PomuObserver-{__version__}-{platform}"
            self.assertIn(asset, readme)
            self.assertIn(f"releases/latest/download/{asset}", readme)


class GameVersionTests(unittest.TestCase):
    def test_game_version_is_independent_from_the_dated_software_release(self):
        self.assertEqual(__game_version__, "1.0")
        self.assertRegex(__version__, r"^\d{2}-\d{4}$")
        self.assertNotEqual(__game_version__, __version__)
        for relative in (
            Path("silverledger") / "__init__.py",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "__init__.py",
        ):
            source = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn(f'__version__ = "{__version__}"', source)
            self.assertIn(f'__game_version__ = "{__game_version__}"', source)
            self.assertIn(f'__edition__ = "{__edition__}"', source)

    def test_bootstrap_and_health_expose_the_game_version(self):
        for relative in (
            Path("silverledger") / "service.py",
            Path("silverledger") / "server.py",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "service.py",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "server.py",
        ):
            source = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("__game_version__", source)
            self.assertIn('"game_version": __game_version__', source)

    def test_user_facing_version_labels_use_the_game_version(self):
        for relative in (
            Path("silverledger") / "web" / "app.js",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "web" / "app.js",
        ):
            script = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn('return [boot.game_version || "", boot.edition || ""].filter(Boolean).join(" ");', script)
            self.assertIn("const version = gameVersionLabel();", script)
            self.assertIn('const version = state.boot?.game_version || "";', script)
            self.assertIn('<span class="about-version-label">版本号:</span>', script)
            # 软件日期版本只保留在导出图的角落页脚，不占界面版本号位置。
            self.assertIn("ctx.fillText(`破幕观测站 ${versionLabel()} · 本机生成，数据未上传`, M, footerY);", script)


if __name__ == "__main__":
    unittest.main()
