import hashlib
import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WEB_ROOTS = (
    ROOT / "silverledger" / "web",
    ROOT / "android" / "app" / "src" / "main" / "python" / "silverledger" / "web",
)

# 2026-12-27 取自 https://www.graynote.cn/motives/ 的五星动机数据（按图鉴顺序）。
DETAILS_DIGEST = "50dc49cd672ee8c249bd84370e37d8234aa2ab631d49b3b891bea4b208657971"
EXPECTED_META = {
    "午间梦之谜": ("证人", "提升绝技准备效率"),
    "小红帽之谜": ("凶手", "攻击力"),
    "小美人鱼之谜": ("亡者", "提升绝技准备效率"),
    "小飞侠之谜": ("英雄", "攻击力"),
    "灰姑娘之谜": ("护卫", "攻击力"),
    "爱与死之谜": ("亡者", "提升绝技准备效率"),
    "白雪公主之谜": ("救星", "提升绝技准备效率"),
    "睡美人之谜": ("证人", "提升绝技准备效率"),
    "石中流火之谜": ("凶手", "暴击率"),
    "秩序与罚之谜": ("英雄", "谐振暴击"),
    "血洗礼之谜": ("救星", "攻击力"),
    "镜中你我之谜": ("英雄", "攻击力"),
    "隐密齿轮之谜": ("护卫", "破势伤害"),
    "骑士精神之谜": ("护卫", "生命值"),
}


def motive_details(script):
    match = re.search(r"const FIVE_STAR_MOTIVE_DETAILS = (\{.*?\n\});", script, re.S)
    return json.loads(match.group(1))


def collection_names(script, key):
    block = re.search(r"const FIVE_STAR_COLLECTION = \{(.*?)\n\};", script, re.S).group(1)
    return re.findall(r'"([^"]+)"', re.search(key + r":\s*\[(.*?)\]", block, re.S).group(1))


class FiveStarMotiveDetailTests(unittest.TestCase):
    def test_every_catalog_motive_has_its_graynote_identity_stats_and_description(self):
        for web_root in WEB_ROOTS:
            with self.subTest(web_root=web_root):
                script = (web_root / "app.js").read_text(encoding="utf-8")
                weapons = collection_names(script, "weapons")
                details = motive_details(script)
                self.assertEqual(list(details), weapons)
                self.assertEqual(len(details), 14)
                for name, detail in details.items():
                    self.assertEqual(set(detail), {"identity", "mainStat", "description"})
                    self.assertEqual((detail["identity"], detail["mainStat"]), EXPECTED_META[name])
                    description = detail["description"]
                    self.assertGreaterEqual(len(description), 180)
                    self.assertGreaterEqual(description.count("\n\n升格后\n"), 1)
                    self.assertEqual(description, description.strip())
                canonical = "\n".join(
                    f"{name}\t{details[name]['identity']}\t{details[name]['mainStat']}\t{details[name]['description']}"
                    for name in weapons
                )
                self.assertEqual(hashlib.sha256(canonical.encode("utf-8")).hexdigest(), DETAILS_DIGEST)

    def test_motive_cards_open_an_accessible_image_and_description_dialog(self):
        for web_root in WEB_ROOTS:
            with self.subTest(web_root=web_root):
                script = (web_root / "app.js").read_text(encoding="utf-8")
                view = script[script.index("function fiveStarView()") : script.index("function openNewsImage(")]
                self.assertIn('const detail = catalog === "weapons" && FIVE_STAR_MOTIVE_DETAILS[name];', view)
                self.assertIn('class="catalog-card-hit" data-action="open-motive" data-motive="${esc(name)}"', view)
                self.assertIn('aria-label="查看${esc(name)}的图片和简介" aria-haspopup="dialog"', view)
                self.assertIn('class="catalog-card-hint" aria-hidden="true"', view)
                self.assertIn("motivePreview: null,", script)
                self.assertIn("let motiveLightboxReturnFocus = null;", script)

                story = script[script.index("function motiveStoryHtml(description)") : script.index("function openMotiveDetail(name)")]
                opener = script[script.index("function openMotiveDetail(name)") : script.index("function openNewsImage(")]
                self.assertIn('role="dialog" aria-modal="true" aria-labelledby="motive-detail-title"', opener)
                self.assertIn('<h2 id="motive-detail-title">${esc(name)}</h2>', opener)
                self.assertIn("<figure class=\"motive-detail-art\">${media}</figure>", opener)
                self.assertIn("${motiveStoryHtml(detail.description)}", opener)
                self.assertIn('href="https://www.graynote.cn/motives/" target="_blank" rel="noopener noreferrer"', opener)
                self.assertIn('document.body.classList.add("motive-lightbox-open");', opener)
                self.assertIn("if (app) app.inert = true;", opener)
                self.assertIn("motiveLightboxReturnFocus = document.activeElement", opener)
                self.assertIn('document.body.classList.remove("motive-lightbox-open");', opener)
                self.assertIn("if (restoreFocus && previous && document.contains(previous)) previous.focus({ preventScroll: true });", opener)
                self.assertIn('lines[0] === "升格后"', story)
                self.assertIn('<h4 class="motive-detail-awakened">升格后</h4>', story)
                self.assertIn('${lines.map(esc).join("<br>")}', story)

                handler = script[script.index('if (action === "open-motive") {') : script.index('if (action === "generate-analysis")')]
                self.assertIn('if (state.view !== "catalog" || state.catalogTab !== "weapons") return;', handler)
                self.assertIn("openMotiveDetail(target.dataset.motive || \"\");", handler)
                self.assertIn('if (action === "close-motive-detail") { closeMotiveDetail(); return; }', script)
                self.assertIn("if (state.motivePreview !== null) closeMotiveDetail(false);", script)
                self.assertIn("if (state.newsPreview === null && state.motivePreview === null && !state.analysisOpen) return;", script)
                self.assertIn("else if (state.motivePreview !== null) closeMotiveDetail();", script)

    def test_motive_dialog_styles_are_responsive_and_scroll_within_the_view(self):
        for web_root in WEB_ROOTS:
            with self.subTest(web_root=web_root):
                stylesheet = (web_root / "app.css").read_text(encoding="utf-8")
                for selector in (
                    ".catalog-card-hit {",
                    ".catalog-card-hint {",
                    "body.motive-lightbox-open { overflow: hidden; }",
                    ".motive-lightbox {",
                    ".motive-detail-scroll { display: grid;",
                    ".motive-detail-art img { display: block; width: 100%; height: auto; }",
                    ".motive-detail-text {",
                    ".motive-detail-source a {",
                ):
                    self.assertIn(selector, stylesheet)
                self.assertIn("max-height: calc(100vh - 48px);", stylesheet)
                self.assertIn("overflow: auto; overscroll-behavior: contain;", stylesheet)
                self.assertRegex(stylesheet, r"@media \(max-width: 760px\) \{\s*\.motive-lightbox \{ padding: 12px; \}")
                self.assertIn(".motive-detail-scroll { grid-template-columns: minmax(0, 1fr);", stylesheet)


if __name__ == "__main__":
    unittest.main()
