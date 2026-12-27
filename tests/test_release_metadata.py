import unittest
from datetime import datetime
from pathlib import Path

from silverledger import __version__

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


if __name__ == "__main__":
    unittest.main()
