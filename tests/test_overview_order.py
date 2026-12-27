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


if __name__ == "__main__":
    unittest.main()
