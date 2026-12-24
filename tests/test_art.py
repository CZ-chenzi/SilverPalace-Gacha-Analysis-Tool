import tempfile
import unittest
from pathlib import Path

from silverledger.art import art_manifest, resolve_art_request

ROOT = Path(__file__).resolve().parents[1]


class ArtTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.web = Path(self.temp.name) / "web"
        self.art = self.web / "assets" / "art"
        self.art.mkdir(parents=True)
        (self.art / "角色甲.webp").write_bytes(b"RIFF-test")
        (self.art / "角色乙.png").write_bytes(b"PNG-test")
        (self.art / "notes.txt").write_text("not an image", encoding="utf-8")
        (self.web / "app.js").write_text("outside art directory", encoding="utf-8")

    def test_manifest_lists_only_supported_single_level_images(self):
        self.assertEqual(art_manifest(self.art), {
            "角色甲": "/assets/art/%E8%A7%92%E8%89%B2%E7%94%B2.webp",
            "角色乙": "/assets/art/%E8%A7%92%E8%89%B2%E4%B9%99.png",
        })

    def test_resolves_encoded_filename_inside_art_directory(self):
        path, kind = resolve_art_request("/assets/art/%E8%A7%92%E8%89%B2%E7%94%B2.webp", self.web)
        self.assertEqual(path, (self.art / "角色甲.webp").resolve())
        self.assertEqual(kind, "image/webp")

    def test_rejects_traversal_nested_files_and_unknown_types(self):
        for request_path in (
            "/assets/art/../app.js",
            "/assets/art/%2e%2e%2fapp.js",
            "/assets/art/..%5capp.js",
            "/assets/art/角色甲.webp%00",
            "/assets/art/notes.txt",
            "/assets/art/missing.webp",
            "/app.js",
            "/assets/art/",
        ):
            with self.subTest(request_path=request_path):
                self.assertEqual(resolve_art_request(request_path, self.web), (None, ""))

    def test_missing_manifest_directory_is_empty(self):
        self.assertEqual(art_manifest(self.web / "missing"), {})


class BundledFiveStarArtTests(unittest.TestCase):
    FIVE_STAR_NAMES = ("爱与死之谜", "隐密齿轮之谜", "白雪公主之谜", "小红帽之谜", "小飞侠之谜")

    def test_new_five_star_art_is_resolvable_and_identical_in_both_builds(self):
        desktop_art = ROOT / "silverledger" / "web" / "assets" / "art"
        android_art = ROOT / "android" / "app" / "src" / "main" / "python" / "silverledger" / "web" / "assets" / "art"
        desktop_manifest = art_manifest(desktop_art)
        android_manifest = art_manifest(android_art)
        for name in self.FIVE_STAR_NAMES:
            with self.subTest(name=name):
                self.assertIn(name, desktop_manifest)
                self.assertEqual(desktop_manifest[name], android_manifest.get(name))
                path, kind = resolve_art_request(desktop_manifest[name], desktop_art.parents[1])
                self.assertEqual(path, (desktop_art / f"{name}.webp").resolve())
                self.assertEqual(kind, "image/webp")
                self.assertEqual(
                    (desktop_art / f"{name}.webp").read_bytes(),
                    (android_art / f"{name}.webp").read_bytes(),
                )


if __name__ == "__main__":
    unittest.main()
