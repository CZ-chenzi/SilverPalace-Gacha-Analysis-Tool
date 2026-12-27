import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WEB_ROOTS = (
    ROOT / "silverledger" / "web",
    ROOT / "android" / "app" / "src" / "main" / "python" / "silverledger" / "web",
)

CHARACTERS = ["库拉蒂", "摩戈", "汀思黎", "灰姑娘", "红蔷薇", "雷可司", "馨西亚二世"]
WEAPONS = [
    "午间梦之谜",
    "小红帽之谜",
    "小美人鱼之谜",
    "小飞侠之谜",
    "灰姑娘之谜",
    "爱与死之谜",
    "白雪公主之谜",
    "睡美人之谜",
    "石中流火之谜",
    "秩序与罚之谜",
    "血洗礼之谜",
    "镜中你我之谜",
    "隐密齿轮之谜",
    "骑士精神之谜",
]


def collection(script):
    block = re.search(r"const FIVE_STAR_COLLECTION = \{(.*?)\n\};", script, re.S).group(1)
    return {
        "characters": re.findall(r'"([^"]+)"', re.search(r"characters:\s*\[(.*?)\]", block, re.S).group(1)),
        "weapons": re.findall(r'"([^"]+)"', re.search(r"weapons:\s*\[(.*?)\]", block, re.S).group(1)),
    }


class FiveStarCatalogTests(unittest.TestCase):
    def test_catalog_lists_every_bundled_five_star_illustration_once_in_two_categories(self):
        bundled = {path.stem for path in (ROOT / "silverledger" / "web" / "assets" / "art").glob("*.webp")}
        self.assertEqual(len(bundled), 21)
        for web_root in WEB_ROOTS:
            with self.subTest(web_root=web_root):
                script = (web_root / "app.js").read_text(encoding="utf-8")
                entries = collection(script)
                listed = entries["characters"] + entries["weapons"]
                self.assertEqual(entries["characters"], CHARACTERS)
                self.assertEqual(entries["weapons"], WEAPONS)
                self.assertEqual(len(entries["characters"]), 7)
                self.assertEqual(len(entries["weapons"]), 14)
                self.assertEqual(len(listed), len(set(listed)))
                self.assertEqual(set(listed), bundled)
                self.assertEqual({path.stem for path in (web_root / "assets" / "art").glob("*.webp")}, bundled)

    def test_catalog_is_in_main_nav_between_history_and_import(self):
        for web_root in WEB_ROOTS:
            with self.subTest(web_root=web_root):
                script = (web_root / "app.js").read_text(encoding="utf-8")
                topbar = script[script.index("function topbar(") : script.index("function mainContent(")]
                history_item = '${item("history", "抽卡记录", "history")}'
                catalog_item = '${item("catalog", "五星图鉴", "star")}'
                import_item = '${item("import", "导入数据", "import")}'
                self.assertIn(catalog_item, topbar)
                self.assertLess(topbar.index(history_item), topbar.index(catalog_item))
                self.assertLess(topbar.index(catalog_item), topbar.index(import_item))
                self.assertEqual(topbar.count('${item("catalog"'), 1)

    def test_catalog_does_not_require_a_selected_ledger(self):
        for web_root in WEB_ROOTS:
            with self.subTest(web_root=web_root):
                script = (web_root / "app.js").read_text(encoding="utf-8")
                content_at = script.index("function mainContent(")
                content = script[content_at : script.index("\nfunction ", content_at + 1)]
                catalog_branch = 'if (state.view === "catalog") return fiveStarView();'
                onboarding_guard = "if (!active || !boot.analytics) return onboardingView();"
                self.assertIn(catalog_branch, content)
                self.assertLess(content.index(catalog_branch), content.index(onboarding_guard))
                self.assertIn(
                    'if (!data.selected_account && !["catalog", "import", "news", "about"].includes(state.view)) state.view = "overview";',
                    script,
                )
                self.assertIn(
                    'if (!["overview", "history", "catalog", "import", "news", "about"].includes(view)) return;',
                    script,
                )

    def test_tabs_render_category_cards_and_switch_without_leaving_the_page(self):
        for web_root in WEB_ROOTS:
            with self.subTest(web_root=web_root):
                script = (web_root / "app.js").read_text(encoding="utf-8")
                view_at = script.index("function fiveStarView()")
                view = script[view_at : script.index("function openNewsImage(", view_at)]
                self.assertIn('key: "characters", label: "角色", kind: "角色", iconName: "role"', view)
                self.assertIn('key: "weapons", label: "动机", kind: "动机", iconName: "star"', view)
                self.assertIn('role="tab"', view)
                self.assertIn('role="tablist"', view)
                self.assertIn('role="tabpanel"', view)
                self.assertIn('aria-selected="${selected}"', view)
                self.assertIn('data-action="catalog-tab"', view)
                self.assertIn('data-catalog-tab="${category.key}"', view)
                self.assertIn('class="catalog-card catalog-card--${catalog}"', view)
                self.assertIn('class="catalog-tab-count"', view)
                self.assertIn('alt="${esc(name)} · 五星${activeCategory.kind}"', view)
                self.assertIn('kind: "角色"', view)
                self.assertIn('kind: "动机"', view)
                self.assertNotIn("武器", view)
                self.assertIn("五星图鉴", script)
                action_at = script.index('if (action === "catalog-tab") {')
                action = script[action_at : action_at + 650]
                self.assertIn('if (state.view !== "catalog") return;', action)
                self.assertIn('if (!["characters", "weapons"].includes(category) || category === state.catalogTab) return;', action)
                self.assertIn("state.catalogTab = category;", action)
                self.assertIn("window.scrollTo(0, y);", action)

    def test_catalog_styles_cover_aspect_ratios_columns_and_the_six_item_nav(self):
        for web_root in WEB_ROOTS:
            with self.subTest(web_root=web_root):
                stylesheet = (web_root / "app.css").read_text(encoding="utf-8")
                self.assertIn(".catalog-card--characters .catalog-art { aspect-ratio: 1 / 1; }", stylesheet)
                self.assertIn(".catalog-card--weapons .catalog-art { aspect-ratio: 16 / 9; }", stylesheet)
                self.assertIn(
                    ".catalog-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); align-items: start; gap: 18px; }",
                    stylesheet,
                )
                self.assertRegex(
                    stylesheet,
                    r"@media \(max-width: 900px\) \{\s*\.catalog-grid \{ grid-template-columns: repeat\(3, minmax\(0, 1fr\)\); gap: 15px; \}\s*\}",
                )
                self.assertIn(
                    ".catalog-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 11px; }",
                    stylesheet,
                )
                self.assertIn(".catalog-tab.active {", stylesheet)
                self.assertIn(".catalog-fallback {", stylesheet)
                self.assertEqual(
                    stylesheet.count("grid-template-columns: repeat(6, minmax(0, 1fr)); width: 100%; gap: 4px;"),
                    2,
                )
                self.assertNotIn("grid-template-columns: repeat(5, minmax(0, 1fr)); width: 100%; gap: 4px;", stylesheet)

    def test_catalog_omits_the_removed_intro_and_footer_copy(self):
        removed_copy = (
            "收录全部五星角色与五星武器（游戏内称为「动机」），可随时查看每一幅五星立绘。",
            "本页是全部五星的本地图鉴，不依赖当前账簿；未导入记录也可查看。",
        )
        for web_root in WEB_ROOTS:
            with self.subTest(web_root=web_root):
                script = (web_root / "app.js").read_text(encoding="utf-8")
                view_at = script.index("function fiveStarView()")
                view = script[view_at : script.index("function openNewsImage(", view_at)]
                for phrase in removed_copy:
                    self.assertNotIn(phrase, view)
                self.assertNotIn("catalog-note", view)
                self.assertIn('<span class="section-label">白银之城 · 五星档案</span><h1>五星图鉴</h1></div>', view)
                self.assertNotIn("catalog-total", view)
                self.assertNotIn("幅五星立绘", view)
                stylesheet = (web_root / "app.css").read_text(encoding="utf-8")
                self.assertNotIn("catalog-note", stylesheet)
                self.assertNotIn(".catalog-page-head p", stylesheet)
                self.assertNotIn("catalog-total", stylesheet)


if __name__ == "__main__":
    unittest.main()
