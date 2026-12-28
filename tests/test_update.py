import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

from silverledger import __version__
from silverledger.db import Database
from silverledger.server import MOBILE_COOKIE, make_server
from silverledger.service import LedgerService
from silverledger.update import (
    AUTO_CHECK_SETTING,
    CACHE_SETTING,
    CHECK_INTERVAL_SECONDS,
    RELEASES_URL,
    REPOSITORY,
    RETRY_INTERVAL_SECONDS,
    UPDATE_SCHEMA,
    UpdateChecker,
    UpdateError,
    is_newer_version,
    manifest_from_github_release,
    notes_from_markdown,
    normalize_manifest,
    parse_manifest,
    release_date,
)


ROOT = Path(__file__).resolve().parents[1]
# Keep the sample release newer than the real app version, even after a version bump.
NEXT_VERSION = "99-1231"


def sample_manifest(version=NEXT_VERSION):
    windows = f"PomuObserver-{version}-windows-x64.exe"
    android = f"PomuObserver-{version}-android.apk"
    prefix = f"https://github.com/{REPOSITORY}/releases/download/{version}"
    return {
        "schema": UPDATE_SCHEMA,
        "version": version,
        "published_at": "2026-12-28T12:00:00Z",
        "release_url": f"{RELEASES_URL}/tag/{version}",
        "notes": ["自动检查新版本", "常驻五星不重置限定保底"],
        "downloads": {
            "windows-x64": {
                "filename": windows,
                "url": f"{prefix}/{windows}",
                "size": 12345678,
                "sha256": "a" * 64,
            },
            "android": {
                "filename": android,
                "url": f"{prefix}/{android}",
                "size": 23456789,
                "sha256": "b" * 64,
                "version_code": 23,
            },
        },
    }


def github_release():
    version = NEXT_VERSION
    windows = f"PomuObserver-{version}-windows-x64.exe"
    android = f"PomuObserver-{version}-android.apk"
    prefix = f"https://github.com/{REPOSITORY}/releases/download/{version}"
    return {
        "tag_name": "v" + version,
        "html_url": f"{RELEASES_URL}/tag/{version}",
        "published_at": "2026-12-28T12:00:00Z",
        "draft": False,
        "prerelease": False,
        "body": "# 更新\n\n- **自动检查更新**\n- 修复 `兼容问题`\n\n![预览](https://example.invalid/a.png)\n\n---\n\n[下载](https://example.invalid)",
        "assets": [
            {
                "name": windows,
                "browser_download_url": f"{prefix}/{windows}",
                "size": 12345678,
                "digest": "sha256:" + "a" * 64,
            },
            {
                "name": android,
                "browser_download_url": f"{prefix}/{android}",
                "size": 23456789,
                "digest": "sha256:" + "b" * 64,
            },
        ],
    }


class ManifestTests(unittest.TestCase):
    def test_release_date_and_version_order(self):
        self.assertEqual(release_date("26-1227").isoformat(), "2026-12-27")
        self.assertTrue(is_newer_version("26-1228", "26-1227"))
        self.assertTrue(is_newer_version("27-0101", "26-1231"))
        self.assertFalse(is_newer_version("26-1227", "26-1227"))
        self.assertFalse(is_newer_version("26-1226", "26-1227"))
        for invalid in ("v26-1227", "26-0229", "26-123", "", None, 26):
            self.assertFalse(is_newer_version(invalid, "26-1227"), invalid)
            with self.assertRaises(ValueError):
                release_date(invalid)

    def test_release_manifest_is_strict_and_normalized(self):
        parsed = parse_manifest(sample_manifest())
        self.assertEqual(parsed["version"], NEXT_VERSION)
        self.assertEqual(parsed["downloads"]["android"]["version_code"], 23)
        self.assertEqual(parsed["downloads"]["windows-x64"]["sha256"], "a" * 64)
        self.assertEqual(parsed["notes"], ["自动检查新版本", "常驻五星不重置限定保底"])
        # 不把远程提供的未知字段带入界面状态。
        payload = sample_manifest()
        payload["unexpected"] = "<script>ignored</script>"
        self.assertNotIn("unexpected", parse_manifest(payload))

    def test_release_manifest_rejects_missing_integrity(self):
        payload = sample_manifest()
        del payload["downloads"]["android"]["sha256"]
        with self.assertRaises(UpdateError):
            parse_manifest(payload)
        payload = sample_manifest()
        del payload["downloads"]["android"]["version_code"]
        with self.assertRaises(UpdateError):
            parse_manifest(payload)
        # 可选校验值可以省略，但若出现就必须格式正确。
        payload = sample_manifest()
        del payload["downloads"]["windows-x64"]["sha256"]
        self.assertNotIn("sha256", normalize_manifest(payload)["downloads"]["windows-x64"])
        payload["downloads"]["windows-x64"]["sha256"] = "zz"
        with self.assertRaises(UpdateError):
            normalize_manifest(payload)

    def test_release_manifest_rejects_untrusted_urls_and_bad_shapes(self):
        cases = []

        def changed(mutator):
            payload = sample_manifest()
            mutator(payload)
            cases.append(payload)

        changed(lambda p: p.update(version="v26-1228"))
        changed(lambda p: p.update(schema="unknown"))
        changed(lambda p: p.update(notes=[]))
        changed(lambda p: p.update(notes=[" "]))
        changed(lambda p: p.update(notes=["x"] * 9))
        changed(lambda p: p.update(notes="一行"))
        changed(lambda p: p.update(release_url="http://github.com/x/y/releases/tag/26-1228"))
        changed(lambda p: p.update(release_url="https://github.com.evil.example/x/y/releases/tag/26-1228"))
        changed(lambda p: p["downloads"]["windows-x64"].update(url="https://github.com/x/y/releases/download/26-1228/PomuObserver-26-1227-windows-x64.exe"))
        changed(lambda p: p["downloads"]["windows-x64"].update(url=p["downloads"]["windows-x64"]["url"] + "?download=1"))
        changed(lambda p: p["downloads"]["windows-x64"].update(filename="PomuObserver-26-1227-windows-x64.exe"))
        changed(lambda p: p["downloads"]["windows-x64"].update(size=True))
        changed(lambda p: p["downloads"]["windows-x64"].update(size=0))
        changed(lambda p: p["downloads"]["android"].update(version_code=True))
        changed(lambda p: p["downloads"]["windows-x64"].update(version_code=23))
        changed(lambda p: p["downloads"]["android"].pop("version_code"))
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(UpdateError):
                    parse_manifest(payload)

    def test_plain_notes_from_release_body(self):
        notes = notes_from_markdown(github_release()["body"])
        self.assertEqual(
            notes,
            ["自动检查更新", "修复 兼容问题", "预览", "下载"],
        )
        self.assertEqual(len(notes_from_markdown("a\nb\nc\nd\ne\nf", limit=3)), 3)
        self.assertNotIn("<", "".join(notes_from_markdown("<b>html</b>\n<script>x</script>\n正常说明")))
        with self.assertRaises(UpdateError):
            notes_from_markdown("# 只有标题\n\n---")

    def test_github_release_fallback_shape(self):
        manifest = manifest_from_github_release(github_release())
        self.assertEqual(manifest["version"], NEXT_VERSION)
        self.assertNotIn("version_code", manifest["downloads"]["android"])
        self.assertEqual(manifest["downloads"]["windows-x64"]["sha256"], "a" * 64)
        self.assertEqual(manifest["notes"][0], "自动检查更新")
        fallback = github_release()
        del fallback["body"]
        self.assertEqual(
            manifest_from_github_release(fallback)["notes"],
            [f"发现新版本 {NEXT_VERSION}，欢迎查看更新说明。"],
        )
        for mutate in (
            lambda p: p.update(draft=True),
            lambda p: p.update(prerelease=True),
            lambda p: p.update(tag_name="latest"),
            lambda p: p.update(assets=p["assets"][:1]),
            lambda p: p["assets"][0].update(browser_download_url="https://evil.example/x.exe"),
        ):
            payload = github_release()
            mutate(payload)
            with self.assertRaises(UpdateError):
                manifest_from_github_release(payload)


class UpdateCheckerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Database(self.temp.name + "/ledger.sqlite3")
        self.clock = [1_800_000_000.0]
        self.calls = []
        self.answer = [sample_manifest()]

        def fetch():
            self.calls.append(1)
            answer = self.answer[0]
            if isinstance(answer, Exception):
                raise answer
            return answer

        self.fetch = fetch
        self.checker = UpdateChecker(self.db, fetcher=fetch, now=lambda: self.clock[0])

    def test_defaults_are_cached_and_auto_check_is_due_immediately(self):
        status = self.checker.status()
        self.assertEqual(status["current_version"], __version__)
        self.assertEqual(status["latest_version"], "")
        self.assertFalse(status["available"])
        self.assertIsNone(status["manifest"])
        self.assertTrue(status["auto_check"])
        self.assertTrue(status["due"])
        self.assertEqual(status["last_result"], "")
        self.assertFalse(self.calls)

        found = self.checker.check(manual=False)
        self.assertEqual(found["outcome"], "available")
        self.assertTrue(found["available"])
        self.assertEqual(found["latest_version"], NEXT_VERSION)
        self.assertEqual(found["manifest"]["version"], NEXT_VERSION)
        self.assertEqual(len(self.calls), 1)
        self.assertTrue(found["checked_at"])
        self.assertTrue(found["last_attempt_at"])
        self.assertFalse(found["due"])
        self.assertFalse(found["error"])

    def test_automatic_check_interval_and_manual_override(self):
        self.checker.check()
        self.clock[0] += CHECK_INTERVAL_SECONDS - 1
        skipped = self.checker.check()
        self.assertEqual(skipped["outcome"], "skipped")
        self.assertEqual(len(self.calls), 1)
        self.clock[0] += 2
        self.assertTrue(self.checker.status()["due"])
        again = self.checker.check()
        self.assertEqual(again["outcome"], "available")
        self.assertEqual(len(self.calls), 2)

        self.checker.set_auto_check(False)
        self.clock[0] += CHECK_INTERVAL_SECONDS * 2
        skipped = self.checker.check()
        self.assertEqual(skipped["outcome"], "skipped")
        self.assertFalse(skipped["auto_check"])
        self.assertEqual(len(self.calls), 2)
        manual = self.checker.check(manual=True)
        self.assertTrue(manual["available"])
        self.assertEqual(len(self.calls), 3)
        self.checker.set_auto_check(True)
        self.assertTrue(self.checker.status()["auto_check"])
        with self.assertRaises(ValueError):
            self.checker.set_auto_check(1)
        with self.assertRaises(ValueError):
            self.checker.check(manual=1)

    def test_failed_check_backs_off_and_then_clears_error(self):
        self.answer[0] = UpdateError("暂时无法连接更新服务。")
        failed = self.checker.check()
        self.assertEqual(failed["outcome"], "error")
        self.assertEqual(failed["error"], "暂时无法连接更新服务。")
        self.assertEqual(failed["last_result"], "error")
        self.assertEqual(failed["checked_at"], "")
        self.assertFalse(failed["available"])
        self.assertFalse(failed["due"])
        self.clock[0] += RETRY_INTERVAL_SECONDS - 1
        self.assertEqual(self.checker.check()["outcome"], "skipped")
        self.assertEqual(len(self.calls), 1)
        self.clock[0] += 2
        self.answer[0] = sample_manifest()
        recovered = self.checker.check()
        self.assertEqual(recovered["outcome"], "available")
        self.assertEqual(recovered["error"], "")
        self.assertEqual(len(self.calls), 2)

    def test_failure_after_success_keeps_last_known_manifest(self):
        self.checker.check()
        self.clock[0] += 30
        self.answer[0] = UpdateError("服务暂时不可用。")
        failed = self.checker.check(manual=True)
        self.assertEqual(failed["outcome"], "error")
        self.assertTrue(failed["available"])
        self.assertEqual(failed["manifest"]["version"], NEXT_VERSION)
        self.assertTrue(failed["checked_at"])
        self.assertEqual(failed["error"], "服务暂时不可用。")
        self.assertFalse(failed["due"])

    def test_current_or_older_version_is_not_offered_and_bad_cache_is_ignored(self):
        self.answer[0] = sample_manifest(__version__)
        current = self.checker.check()
        self.assertEqual(current["outcome"], "up_to_date")
        self.assertFalse(current["available"])
        self.assertIsNone(current["manifest"])
        self.answer[0] = sample_manifest("26-1226")
        older = self.checker.check(manual=True)
        self.assertEqual(older["outcome"], "up_to_date")
        self.assertFalse(older["available"])
        self.db.set_setting(CACHE_SETTING, "{not json")
        status = self.checker.status()
        self.assertTrue(status["due"])
        self.assertEqual(status["latest_version"], "")
        self.db.set_setting(CACHE_SETTING, json.dumps({"manifest": {"bad": True}, "last_attempt_at": "nope"}))
        status = self.checker.status()
        self.assertTrue(status["due"])
        self.assertEqual(status["latest_version"], "")

    def test_invalid_fetched_manifest_is_an_error_not_a_crash(self):
        self.answer[0] = {"version": NEXT_VERSION}
        result = self.checker.check()
        self.assertEqual(result["outcome"], "error")
        self.assertTrue(result["error"])
        self.assertFalse(result["available"])
        self.assertEqual(self.db.get_setting(AUTO_CHECK_SETTING, "1"), "1")


class ReleaseManifestTests(unittest.TestCase):
    def test_generator_hashes_assets_and_reads_release_notes(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            windows = f"PomuObserver-{NEXT_VERSION}-windows-x64.exe"
            android = f"PomuObserver-{NEXT_VERSION}-android.apk"
            (folder / windows).write_bytes(b"windows-binary")
            (folder / android).write_bytes(b"android-binary")
            notes = folder / "notes.md"
            notes.write_text("# 版本说明\n\n- 第一项\n- 第二项\n", encoding="utf-8")
            output = folder / "update.json"
            env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "build_update_manifest.py"),
                    "--version", NEXT_VERSION,
                    "--android-version-code", "23",
                    "--release-dir", str(folder),
                    "--notes-file", str(notes),
                    "--output", str(output),
                ],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
            )
            self.assertIn(NEXT_VERSION, result.stdout)
            manifest = parse_manifest(json.loads(output.read_text(encoding="utf-8")))
            self.assertEqual(manifest["notes"], ["第一项", "第二项"])
            self.assertEqual(
                manifest["downloads"]["windows-x64"]["sha256"],
                hashlib.sha256(b"windows-binary").hexdigest(),
            )
            self.assertEqual(
                manifest["downloads"]["android"]["sha256"],
                hashlib.sha256(b"android-binary").hexdigest(),
            )
            self.assertEqual(manifest["downloads"]["windows-x64"]["size"], len(b"windows-binary"))
            self.assertEqual(manifest["downloads"]["android"]["version_code"], 23)

    def test_checked_in_manifest_matches_current_release_assets(self):
        manifest = parse_manifest(json.loads((ROOT / "release" / "update.json").read_text(encoding="utf-8")))
        self.assertEqual(manifest["version"], __version__)
        for platform, download in manifest["downloads"].items():
            asset = ROOT / "release" / download["filename"]
            # Installers are GitHub Release assets, not versioned source files.
            # Check their hashes in the build workspace when they are available;
            # a clean CI checkout still validates the manifest itself.
            if not asset.is_file():
                continue
            self.assertEqual(asset.stat().st_size, download["size"])
            digest = hashlib.sha256()
            with asset.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            self.assertEqual(digest.hexdigest(), download["sha256"], platform)


class UpdateApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Database(self.temp.name + "/ledger.sqlite3")
        self.calls = []
        self.checker = UpdateChecker(
            self.db,
            fetcher=lambda: self.calls.append(1) or sample_manifest(),
            now=lambda: 1_800_000_000.0,
        )
        self.service = LedgerService(self.db, update_checker=self.checker)
        self.server = make_server(self.service, host="127.0.0.1", port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self._stop)
        self.port = self.server.server_address[1]
        self.origin = f"http://127.0.0.1:{self.port}"

    def _stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def request(self, method, path, *, body=None, headers=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=4)
        options = dict(headers or {})
        if body is not None:
            body = json.dumps(body)
            options.setdefault("Content-Type", "application/json")
        connection.request(method, path, body=body, headers=options)
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response.status, json.loads(data)

    def test_bootstrap_has_update_status_without_network_access(self):
        status, payload = self.request("GET", "/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertTrue(payload["update"]["due"])
        self.assertTrue(payload["update"]["auto_check"])
        self.assertFalse(payload["update"]["available"])
        self.assertFalse(self.calls)

    def test_check_save_and_invalid_settings(self):
        status, payload = self.request(
            "POST", "/api/update/check", body={"manual": False}, headers={"Origin": self.origin}
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["update"]["outcome"], "available")
        self.assertEqual(len(self.calls), 1)

        # 自动检查冷却期内由服务端兜底，不发起第二次网络请求。
        status, payload = self.request(
            "POST", "/api/update/check", body={"manual": False}, headers={"Origin": self.origin}
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["update"]["outcome"], "skipped")
        self.assertEqual(len(self.calls), 1)

        status, payload = self.request(
            "POST", "/api/update/settings", body={"auto_check": False}, headers={"Origin": self.origin}
        )
        self.assertEqual(status, 200)
        self.assertFalse(payload["update"]["auto_check"])
        status, payload = self.request("GET", "/api/bootstrap")
        self.assertFalse(payload["update"]["auto_check"])

        status, payload = self.request(
            "POST", "/api/update/settings", body={"auto_check": "no"}, headers={"Origin": self.origin}
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["code"], "invalid_request")
        status, payload = self.request(
            "POST", "/api/update/check", body={"manual": "yes"}, headers={"Origin": self.origin}
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["code"], "invalid_request")
        self.assertEqual(len(self.calls), 1)

    def test_updates_reject_cross_origin_posts(self):
        for origin in ("https://evil.example", f"http://127.0.0.1:{self.port}.evil.example", "null"):
            headers = {"Origin": origin}
            status, payload = self.request(
                "POST", "/api/update/check", body={"manual": True}, headers=headers
            )
            self.assertEqual(status, 403, origin)
            self.assertEqual(payload["error"]["code"], "forbidden_origin")
        self.assertFalse(self.calls)

    def test_embedded_android_can_check_after_session_auth_but_requires_origin(self):
        embedded = make_server(self.service, host="127.0.0.1", port=0, embedded_mobile=True)
        thread = threading.Thread(target=embedded.serve_forever, daemon=True)
        thread.start()

        def stop():
            embedded.shutdown()
            embedded.server_close()
            thread.join(timeout=3)

        self.addCleanup(stop)
        port = embedded.server_address[1]
        origin = f"http://127.0.0.1:{port}"
        cookie = f"{MOBILE_COOKIE}={embedded.mobile_session()}"

        def call(method, path, body=None, **headers):
            values = {"Cookie": cookie, **headers}
            if body is not None:
                values.setdefault("Content-Type", "application/json")
            connection = HTTPConnection("127.0.0.1", port, timeout=4)
            connection.request(method, path, body=json.dumps(body) if body is not None else None, headers=values)
            response = connection.getresponse()
            data = response.read()
            connection.close()
            return response.status, json.loads(data)

        status, payload = call("GET", "/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertIn("update", payload)
        self.assertIsNone(payload["cache"])
        status, payload = call("POST", "/api/update/check", {"manual": True})
        self.assertEqual(status, 403)
        self.assertEqual(payload["error"]["code"], "forbidden_origin")
        self.assertFalse(self.calls)
        status, payload = call("POST", "/api/update/check", {"manual": True}, Origin=origin)
        self.assertEqual(status, 200)
        self.assertEqual(payload["update"]["outcome"], "available")
        self.assertEqual(len(self.calls), 1)


if __name__ == "__main__":
    unittest.main()
