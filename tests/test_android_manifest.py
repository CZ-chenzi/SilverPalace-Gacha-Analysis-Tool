import re
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANDROID = "{http://schemas.android.com/apk/res/android}"
MANIFEST = ROOT / "android" / "app" / "src" / "main" / "AndroidManifest.xml"


class AndroidVpnManifestTests(unittest.TestCase):
    def setUp(self):
        self.root = ET.parse(MANIFEST).getroot()
        services = self.root.findall("./application/service")
        self.vpn_service = next(
            service
            for service in services
            if service.attrib.get(ANDROID + "name") == ".CaptureVpnService"
        )

    def test_vpn_service_is_protected_for_the_system_to_bind(self):
        # VpnService.Builder.establish() rejects a service without this
        # signature-level permission, even after VpnService.prepare() succeeds.
        self.assertEqual(
            self.vpn_service.attrib.get(ANDROID + "permission"),
            "android.permission.BIND_VPN_SERVICE",
        )
        self.assertEqual(self.vpn_service.attrib.get(ANDROID + "exported"), "false")

    def test_vpn_service_advertises_the_vpn_service_interface(self):
        actions = [
            action.attrib.get(ANDROID + "name")
            for action in self.vpn_service.findall("./intent-filter/action")
        ]
        self.assertIn("android.net.VpnService", actions)

    def test_android_version_matches_gradle_and_both_python_copies(self):
        gradle = (ROOT / "android" / "app" / "build.gradle").read_text(encoding="utf-8")
        name = re.search(r'versionName\s*=\s*"([^"]+)"', gradle).group(1)
        code = int(re.search(r"versionCode\s*=\s*(\d+)", gradle).group(1))
        self.assertRegex(name, r"^\d{2}-\d{4}$")
        datetime.strptime(name, "%y-%m%d")  # 日期号必须是真实日期（YY-MMDD）。
        self.assertGreaterEqual(code, 20)
        for relative in (
            Path("silverledger") / "__init__.py",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "__init__.py",
        ):
            source = (ROOT / relative).read_text(encoding="utf-8")
            version = re.search(r'__version__\s*=\s*"([^"]+)"', source).group(1)
            self.assertEqual(version, name)


class AndroidCaptureNoticeTests(unittest.TestCase):
    def test_android_webs_include_manual_paste_urgency_notice(self):
        for relative in (
            Path("silverledger") / "web" / "app.js",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "web" / "app.js",
        ):
            script = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("没有自动捕获，就立刻手动粘贴", script)
            self.assertIn("将文字粘贴到下方「手动粘贴官方记录」并导入", script)
            self.assertIn("链接有效期很短，拖久了 URL 会失效", script)

    def test_android_and_desktop_web_assets_are_in_sync(self):
        for name in ("app.js", "app.css", "index.html", "thanks-avatar.webp"):
            desktop = (ROOT / "silverledger" / "web" / name).read_bytes()
            android_copy = (
                ROOT / "android" / "app" / "src" / "main" / "python" / "silverledger" / "web" / name
            ).read_bytes()
            self.assertEqual(android_copy, desktop, name)


class AndroidCaptureContinuityTests(unittest.TestCase):
    SCRIPT_PATHS = (
        Path("silverledger") / "web" / "app.js",
        Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "web" / "app.js",
    )

    def setUp(self):
        self.activity = (
            ROOT
            / "android"
            / "app"
            / "src"
            / "main"
            / "java"
            / "cn"
            / "pomu"
            / "observer"
            / "MainActivity.java"
        ).read_text(encoding="utf-8")
        self.vpn_service = (
            ROOT
            / "android"
            / "app"
            / "src"
            / "main"
            / "java"
            / "cn"
            / "pomu"
            / "observer"
            / "CaptureVpnService.java"
        ).read_text(encoding="utf-8")

    def test_successful_import_keeps_capture_running_until_the_user_stops_it(self):
        for relative in self.SCRIPT_PATHS:
            script = (ROOT / relative).read_text(encoding="utf-8")
            start = script.index("async function finishImport(result) {")
            body = script[start : script.index("\nasync function submitLink()", start)]
            with self.subTest(relative=relative, assertion="finishImport keeps the VPN"):
                self.assertNotIn("stopCapture", body)
                self.assertNotIn("state.capture = { active: false", body)
                self.assertIn(
                    "const captureNote = state.captureAvailable && state.capture?.active",
                    body,
                )
                self.assertIn(
                    "自动捕获仍在运行，无需重新开启 VPN；不需要时可在通知栏或「导入数据」里停止。",
                    body,
                )
                self.assertIn("${captureNote}", body)
            with self.subTest(relative=relative, assertion="explicit stop is retained"):
                stop_at = script.index('if (action === "capture-stop")')
                stop_block = script[stop_at : script.index("return;", stop_at)]
                self.assertIn("window.PomuNative.stopCapture()", stop_block)

    def test_capture_ui_and_readme_describe_auto_selection_and_continuity(self):
        for relative in self.SCRIPT_PATHS:
            script = (ROOT / relative).read_text(encoding="utf-8")
            with self.subTest(relative=relative):
                self.assertIn("自动选择《白银之城》", script)
                self.assertIn(
                    "一次导入完成后自动捕获仍会继续，无需重新开启 VPN，可连续导入",
                    script,
                )
                self.assertIn(
                    "离开本应用或完成导入后捕获仍会继续，不需要重新开启 VPN，可连续导入",
                    script,
                )
                self.assertIn(
                    "导入完成后自动捕获仍会继续，可重复获取下一条记录，无需重新开启 VPN。",
                    script,
                )
                self.assertIn('"开启自动捕获"', script)
                self.assertNotIn("选择游戏并开启自动捕获", script)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("自动选择《白银之城》", readme)
        self.assertIn("无需重新开启 VPN", readme)
        self.assertNotIn("选择游戏并开启自动捕获", readme)

    def test_start_button_auto_selects_silver_palace_before_falling_back_to_chooser(self):
        self.assertIn('"com.happyelements.silverpalace"', self.activity)
        self.assertIn('"com.elementagames.silverpalace.google"', self.activity)
        self.assertIn('id.replace("_", "").replace("-", "").contains("silverpalace")', self.activity)
        self.assertIn('compactLabel.contains("白银之城")', self.activity)
        self.assertIn('compactLabel.contains("白銀之城")', self.activity)
        self.assertIn('compactLabel.contains("silverpalace")', self.activity)
        chooser = self.activity[
            self.activity.index("private void showCaptureAppChooser()") : self.activity.index(
                "private void beginCapture("
            )
        ]
        matched = chooser.index("String preferred = findSilverPalacePackage(apps);")
        automatic = chooser.index("beginCapture(preferred, apps.get(preferred));")
        fallback = chooser.index("new AlertDialog.Builder(this)")
        self.assertLess(matched, automatic)
        self.assertLess(automatic, fallback)
        self.assertIn("未找到《白银之城》，请选择要捕获的游戏", chooser)
        self.assertIn("queryIntentActivities", chooser)

    def test_capture_survives_activity_destroy_and_recent_task_removal(self):
        destroy_at = self.activity.index(
            "protected void onDestroy()", self.activity.index("public void onBackPressed()")
        )
        activity_destroy = self.activity[destroy_at:]
        self.assertNotIn("stopCaptureService", activity_destroy)
        self.assertIn("clipboardHandler.removeCallbacksAndMessages(null);", activity_destroy)
        self.assertIn("runOnUiThread(() -> stopCaptureService());", self.activity)
        stop_method = self.activity[
            self.activity.index("private void stopCaptureService()") : self.activity.index(
                "public void onRequestPermissionsResult("
            )
        ]
        self.assertIn("setAction(CaptureVpnService.ACTION_STOP)", stop_method)
        self.assertIn("startService(stopIntent)", stop_method)

        task_at = self.vpn_service.index("public void onTaskRemoved(Intent rootIntent)")
        service_destroy_at = self.vpn_service.index("public void onDestroy()", task_at)
        task_removed = self.vpn_service[task_at:service_destroy_at]
        self.assertNotIn("shutdownTunnel", task_removed)
        self.assertNotIn("markStopped", task_removed)
        self.assertNotIn("stopSelf", task_removed)
        self.assertIn("super.onTaskRemoved(rootIntent);", task_removed)
        self.assertIn("shutdownTunnel();", self.vpn_service[service_destroy_at:])
        self.assertIn("CaptureState.markStopped();", self.vpn_service[service_destroy_at:])

    def test_notification_says_capture_continues_after_import(self):
        self.assertIn("导入完成后仍会继续捕获", self.vpn_service)


class AboutThanksSectionTests(unittest.TestCase):
    def test_about_page_links_to_github_repository_in_both_builds(self):
        github_url = "https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool"
        for relative in (
            Path("silverledger") / "web" / "app.js",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "web" / "app.js",
        ):
            script = (ROOT / relative).read_text(encoding="utf-8")
            start = script.index('<section class="card about-panel about-star"')
            panel = script[start : script.index("</section>", start)]
            self.assertIn(f'<a class="about-star-link" href="{github_url}"', panel)
            self.assertIn('target="_blank" rel="noopener noreferrer"', panel)
            self.assertIn("访问 GitHub 仓库", panel)
        for relative in (
            Path("silverledger") / "web" / "app.css",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "web" / "app.css",
        ):
            stylesheet = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn(".about-star-copy { min-width: 0; }", stylesheet)
            self.assertIn(".about-star-link { display: inline-flex; align-items: center;", stylesheet)
            self.assertIn(".about-star-link:hover { color: #ffe39a;", stylesheet)

    def test_about_page_credits_supporter_with_avatar_after_production_credits(self):
        for relative in (
            Path("silverledger") / "web" / "app.js",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "web" / "app.js",
        ):
            script = (ROOT / relative).read_text(encoding="utf-8")
            author = script.index('<section class="card about-panel about-author"')
            thanks = script.index('<section class="card about-panel about-thanks"')
            star = script.index('<section class="card about-panel about-star"')
            self.assertLess(author, thanks)
            self.assertLess(thanks, star)
            panel = script[thanks:star]
            self.assertIn('id="about-thanks-title"', panel)
            self.assertIn("${icon(\"heart\")}<span>感谢</span>", panel)
            self.assertIn('<div class="about-thanks-body">', panel)
            self.assertIn('class="about-avatar about-thanks-avatar"', panel)
            self.assertIn('src="/thanks-avatar.webp"', panel)
            self.assertIn('alt="感谢 狩妊 的头像"', panel)
            self.assertIn('width="44" height="43"', panel)
            self.assertIn('<span>感谢:</span><strong>狩妊</strong>', panel)
            self.assertNotIn('<div class="about-thanks-body"></div>', panel)

    def test_thanks_panel_has_supporter_styling_and_tablet_layout(self):
        for relative in (
            Path("silverledger") / "web" / "app.css",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "web" / "app.css",
        ):
            stylesheet = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn(".about-thanks .about-panel-title { margin-bottom: 16px; }", stylesheet)
            self.assertIn(".about-thanks-body { flex: 1; display: flex; align-items: center; min-height: 46px; }", stylesheet)
            self.assertIn(".about-author-row, .about-thanks-person { display: flex; align-items: center; gap: 13px; }", stylesheet)
            self.assertIn(".about-thanks-person { gap: 12px; }", stylesheet)
            self.assertIn(".about-thanks-avatar { width: 44px; height: 43px; border-radius: 8px; background: #1a1310; }", stylesheet)
            self.assertIn('grid-template-areas: "author star" "thanks star";', stylesheet)
            self.assertIn('grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); grid-template-rows: auto auto;', stylesheet)
            self.assertIn('@media (max-width: 680px)', stylesheet)

    def test_thanks_credit_is_smaller_than_production_credit(self):
        script = (ROOT / "silverledger" / "web" / "app.js").read_text(encoding="utf-8")
        stylesheet = (ROOT / "silverledger" / "web" / "app.css").read_text(encoding="utf-8")
        author_row = script[script.index('class="about-author-row"') : script.index('class="about-thanks-body"')]
        thanks_row = script[script.index('class="about-thanks-person"') : script.index('<section class="card about-panel about-star"')]
        author_avatar = tuple(int(v) for v in re.search(r'width="(\d+)" height="(\d+)"', author_row).groups())
        thanks_avatar = tuple(int(v) for v in re.search(r'width="(\d+)" height="(\d+)"', thanks_row).groups())
        self.assertTrue(all(t < a for t, a in zip(thanks_avatar, author_avatar)))
        author_name = int(re.search(r"\.about-author-line strong \{[^}]*font-size: (\d+)px", stylesheet).group(1))
        thanks_name = int(re.search(r"\.about-thanks \.about-author-line strong \{ font-size: (\d+)px; \}", stylesheet).group(1))
        self.assertLess(thanks_name, author_name)

    def test_thanks_avatar_is_registered_for_desktop_and_mobile_routes(self):
        for relative in (
            Path("silverledger") / "server.py",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "server.py",
        ):
            source = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn('"/thanks-avatar.webp": ("thanks-avatar.webp", "image/webp")', source)
            static_block = source.split("mobile_static = {", 1)[1].split("}", 1)[0]
            self.assertIn('"/thanks-avatar.webp"', static_block)


class ThanksAvatarAssetTests(unittest.TestCase):
    def test_avatar_keeps_the_full_supporter_frame_in_both_builds(self):
        for relative in (
            Path("silverledger") / "web" / "thanks-avatar.webp",
            Path("android") / "app" / "src" / "main" / "python" / "silverledger" / "web" / "thanks-avatar.webp",
        ):
            data = (ROOT / relative).read_bytes()
            with self.subTest(relative=relative):
                self.assertEqual(data[:4], b"RIFF")
                self.assertEqual(data[8:16], b"WEBPVP8 ")
                self.assertEqual(data[23:26], b"\x9d\x01\x2a")
                width = int.from_bytes(data[26:28], "little") & 0x3FFF
                height = int.from_bytes(data[28:30], "little") & 0x3FFF
                self.assertEqual((width, height), (384, 372))
                self.assertGreaterEqual(width, 320)


if __name__ == "__main__":
    unittest.main()
