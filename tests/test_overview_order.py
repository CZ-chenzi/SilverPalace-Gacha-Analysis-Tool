import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WEB_ROOTS = (
    ROOT / "silverledger" / "web",
    ROOT / "android" / "app" / "src" / "main" / "python" / "silverledger" / "web",
)


class OverviewFiveStarOrderTests(unittest.TestCase):
    def test_pool_history_is_rendered_bottom_to_top_in_chronological_order(self):
        for web_root in WEB_ROOTS:
            with self.subTest(web_root=web_root):
                script = (web_root / "app.js").read_text(encoding="utf-8")
                start = script.index("function poolPanel(")
                panel = script[start : script.index("\nfunction ", start + 1)]
                self.assertIn(
                    "a.gold_history.filter((g) => g.pool_type === active).slice().reverse().map((g) => {",
                    panel,
                )
                # The current progress stays above the history; the newest record comes first in DOM order.
                self.assertLess(panel.index("current-row"), panel.index("${goldRows}"))
                # The detailed history page keeps its ascending ordinal order.
                history = script[script.index("function historyView(") : script.index("function qualityPill(")]
                self.assertIn("按出金先后查看，序号从早到晚排列。", history)
                self.assertIn("body = goldTable(h.items);", history)

    def test_limited_pool_keeps_compact_progress_copy(self):
        removed_copy = (
            "仅限定五星清零",
            "常驻五星不重置",
            "限定周期平均",
            "当前垫抽不计入",
            "已累计",
            "限定累计",
            "距上次任意五星已垫",
        )
        for web_root in WEB_ROOTS:
            with self.subTest(web_root=web_root):
                script = (web_root / "app.js").read_text(encoding="utf-8")
                start = script.index("function poolPanel(")
                panel = script[start : script.index("\nfunction ", start + 1)]
                for copy in removed_copy:
                    self.assertNotIn(copy, panel)
                # 限定池仍沿用原来的简洁进度文案与普通记录标签。
                self.assertIn('const currentText = `已垫 ${int(b.current_pity)} 抽`;', panel)
                self.assertIn('<span class="pull-quality">${esc(g.level_label)}</span>', panel)


if __name__ == "__main__":
    unittest.main()
