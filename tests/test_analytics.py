import csv
import io
import unittest

from silverledger.analytics import (
    DEFAULT_RULES,
    build_analysis,
    build_rules,
    filtered_gold_history,
    luck_rating,
    to_csv,
)


def pull(seq, level, pool="限时剧目", name=None, item_type="角色"):
    return {
        "seq": seq,
        "item_name": name or f"物品{seq}",
        "item_type": item_type,
        "pool_type": pool,
        "occurred_at": f"2026-06-{seq:02d} 12:00:00",
        "level": level,
    }


def sample_rows():
    return [
        pull(1, 3, name="A"),
        pull(2, 1, name="B"),
        pull(3, 4, name="C"),
        pull(4, 0, "限时独白", "D", "动机"),
        pull(5, 3, "限时独白", "E", "动机"),
        pull(6, 4, "限时独白", "F", "动机"),
        pull(7, 2, "限时独白", "G", "动机"),
        pull(8, 4, "固定剧目", "H"),
        pull(9, 1, "固定剧目", "I"),
        pull(10, 3, "固定剧目", "J"),
    ]


class AnalysisTests(unittest.TestCase):
    def test_pity_is_counted_separately_per_pool(self):
        analysis = build_analysis(sample_rows(), DEFAULT_RULES)
        banners = {banner["pool_type"]: banner for banner in analysis["banners"]}

        self.assertEqual([b["pool_type"] for b in analysis["banners"]], ["限时剧目", "限时独白", "固定剧目"])
        self.assertEqual(banners["限时剧目"]["current_pity"], 0)
        self.assertEqual(banners["限时剧目"]["remaining"], 100)
        self.assertEqual(banners["限时独白"]["current_pity"], 1)
        self.assertEqual(banners["限时独白"]["remaining"], 79)
        self.assertEqual(banners["固定剧目"]["current_pity"], 0)
        self.assertEqual(banners["固定剧目"]["remaining"], 80)

    def test_unsettled_pulls_stay_out_of_averages(self):
        analysis = build_analysis(sample_rows(), DEFAULT_RULES)
        banners = {banner["pool_type"]: banner for banner in analysis["banners"]}
        summary = analysis["summary"]

        self.assertEqual(summary["total_pulls"], 10)
        self.assertEqual(summary["gold_count"], 6)
        self.assertEqual(summary["gold_rate"], 60.0)
        self.assertEqual(summary["avg_gold_pulls"], 1.5)
        self.assertEqual(banners["限时剧目"]["avg_gold_pulls"], 1.5)
        self.assertEqual(banners["限时独白"]["avg_gold_pulls"], 1.5)
        self.assertEqual(banners["固定剧目"]["avg_gold_pulls"], 1.5)
        self.assertEqual([entry["pulls_used"] for entry in analysis["gold_history"]], [1, 2, 2, 1, 1, 2])
        self.assertEqual([entry["ordinal"] for entry in analysis["gold_history"]], [1, 2, 3, 4, 5, 6])

    def test_limited_cost_uses_settled_five_stars(self):
        summary = build_analysis(sample_rows(), DEFAULT_RULES)["summary"]
        self.assertEqual(summary["limited_character"], {"pulls": 3, "count": 1, "avg_pulls": 3.0})
        self.assertEqual(summary["limited_weapon"], {"pulls": 3, "count": 1, "avg_pulls": 3.0})

    def test_qualities_and_gold_items(self):
        analysis = build_analysis(sample_rows(), DEFAULT_RULES)
        counts = {item["key"]: item["count"] for item in analysis["qualities"]}
        self.assertEqual(counts, {
            "three_star": 1,
            "four_star": 3,
            "standard_five_star": 3,
            "limited_five_star": 3,
        })
        self.assertEqual([item["item_name"] for item in analysis["gold_items"]], ["A", "C", "E", "F", "H", "J"])
        self.assertEqual(analysis["summary"]["gold_items"], 6)

    def test_gold_items_group_same_name_and_level(self):
        rows = [pull(1, 4, name="同名"), pull(2, 4, "限时独白", "同名", "角色"), pull(3, 4, name="同名")]
        analysis = build_analysis(rows, DEFAULT_RULES)
        self.assertEqual(len(analysis["gold_items"]), 1)
        item = analysis["gold_items"][0]
        self.assertEqual(item["count"], 3)
        self.assertEqual(item["pool_types"], ["限时剧目", "限时独白"])

    def test_empty_ledger_and_pool_without_a_five_star(self):
        empty = build_analysis([], DEFAULT_RULES)["summary"]
        self.assertEqual(empty["total_pulls"], 0)
        self.assertIsNone(empty["avg_gold_pulls"])
        self.assertIsNone(empty["luck"])
        self.assertEqual(empty["limited_character"], {"pulls": 0, "count": 0, "avg_pulls": 0.0})

        pending = build_analysis([pull(1, 0), pull(2, 1)], DEFAULT_RULES)
        self.assertEqual(pending["summary"]["gold_count"], 0)
        self.assertIsNone(pending["summary"]["avg_gold_pulls"])
        self.assertIsNone(pending["summary"]["limited_character"]["avg_pulls"])
        self.assertEqual(pending["banners"][0]["current_pity"], 2)

    def test_luck_rating_uses_the_rounded_average(self):
        self.assertEqual(luck_rating(20.0)["label"], "天选之人 / 万中无一")
        self.assertEqual(luck_rating(20.1)["label"], "千里挑一")
        self.assertEqual(luck_rating(45.0)["label"], "千里挑一")
        self.assertEqual(luck_rating(45.1)["label"], "尊贵欧皇")
        self.assertEqual(luck_rating(100.0)["label"], "保底酋长")
        self.assertIsNone(luck_rating(None))
        self.assertIsNone(luck_rating(0.9))

    def test_unknown_pools_are_appended_to_default_rules(self):
        rules = build_rules(["新类型", "新类型", "限时剧目", ""])
        self.assertEqual(rules[:4], DEFAULT_RULES)
        self.assertEqual(len(rules), 5)
        self.assertEqual(rules[-1]["pool_type"], "新类型")
        self.assertEqual(rules[-1]["hard_pity"], 80)
        analysis = build_analysis([pull(1, 0, "新类型")], rules)
        self.assertEqual(analysis["banners"][0]["hard_pity"], 80)
        self.assertEqual(analysis["banners"][0]["remaining"], 79)

    def test_history_filter_and_csv_export(self):
        analysis = build_analysis(sample_rows(), DEFAULT_RULES)
        self.assertEqual(len(filtered_gold_history(analysis, pool_type="限时独白")), 2)
        self.assertEqual([entry["item_name"] for entry in filtered_gold_history(analysis, query="j")], ["J"])
        self.assertEqual([entry["item_name"] for entry in filtered_gold_history(analysis, query="动机")], ["E", "F"])
        self.assertEqual([entry["item_name"] for entry in filtered_gold_history(analysis, query="角色", pool_type="限时剧目")],
                         ["A", "C"])

        rows = sample_rows()
        exported = to_csv(rows)
        self.assertTrue(exported.startswith("\ufeff"))
        table = list(csv.reader(io.StringIO(exported.lstrip("\ufeff"))))
        self.assertEqual(table[0], ["序号", "物品类型", "名称", "破幕类型", "品质", "破幕时间"])
        self.assertEqual([row[0] for row in table[1:]], [str(i) for i in range(1, 11)])
        self.assertEqual([row[4] for row in table[1:]], ["常驻五星", "四星", "限定五星", "三星", "常驻五星",
                                                          "限定五星", "四星", "限定五星", "四星", "常驻五星"])

    def test_export_normalizes_unordered_input_and_escapes_csv(self):
        rows = [pull(9, 4, name='引号"和,逗号'), pull(2, 1, name="先")]
        exported = to_csv(list(reversed(rows)))
        table = list(csv.reader(io.StringIO(exported.lstrip("\ufeff"))))
        self.assertEqual(table[1][:3], ["1", "角色", "先"])
        self.assertEqual(table[2][:3], ["2", "角色", '引号"和,逗号'])


if __name__ == "__main__":
    unittest.main()
