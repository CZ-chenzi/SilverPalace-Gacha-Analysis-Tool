"""把官方破幕记录整理成可核对、可解释的统计指标。

这里不访问网络、不读写数据库，只接收已经规范化的记录，方便单元测试。
官方前端的 level 0 为三星，1/2 均为四星；3 为常驻五星，4 为限定五星。

限时剧目与限时独白各自维护两套进度：
- 任意五星间隔：每个五星都会清零，用于“平均出金”等五星统计；
- 限定保底：只有当期限定五星会清零，常驻五星既不清零，还要让进度 +1。
  限时剧目硬保底 100 抽，限时独白硬保底 80 抽。
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Iterable


GOLD_LEVEL = 3
LIMITED_LEVEL = 4
LIMITED_UP_POOL_TYPES = frozenset({"限时剧目", "限时独白"})

DEFAULT_RULES: list[dict[str, Any]] = [
    {
        "pool_type": "限时剧目",
        "hard_pity": 100,
        "group": "角色",
        "tone": "gold",
        "limited_up_pity": True,
        "note": "限定角色剧目 · 100 抽保底 · 常驻五星不重置",
    },
    {
        "pool_type": "限时独白",
        "hard_pity": 80,
        "group": "动机",
        "tone": "violet",
        "limited_up_pity": True,
        "note": "限定动机独白 · 80 抽保底 · 常驻五星不重置",
    },
    {
        "pool_type": "固定剧目",
        "hard_pity": 80,
        "group": "角色",
        "tone": "silver",
        "limited_up_pity": False,
        "note": "固定角色剧目 · 80 抽上限",
    },
    {
        "pool_type": "固定独白",
        "hard_pity": 80,
        "group": "动机",
        "tone": "blue",
        "limited_up_pity": False,
        "note": "固定动机独白 · 80 抽上限",
    },
]

LUCK_TIERS: list[dict[str, Any]] = [
    {"min": 1, "max": 20, "label": "天选之人 / 万中无一"},
    {"min": 21, "max": 45, "label": "千里挑一"},
    {"min": 46, "max": 65, "label": "尊贵欧皇"},
    {"min": 66, "max": 69, "label": "小欧皇"},
    {"min": 70, "max": 87, "label": "亚洲人 / 正常水平"},
    {"min": 88, "max": 95, "label": "非酋"},
    {"min": 96, "max": 99, "label": "终极非酋"},
    {"min": 100, "max": None, "label": "保底酋长"},
]

QUALITY_GROUPS: list[dict[str, Any]] = [
    {"key": "three_star", "label": "三星", "levels": [0]},
    {"key": "four_star", "label": "四星", "levels": [1, 2]},
    {"key": "standard_five_star", "label": "常驻五星", "levels": [3]},
    {"key": "limited_five_star", "label": "限定五星", "levels": [4]},
]
LEVEL_LABEL = {
    level: group["label"]
    for group in QUALITY_GROUPS
    for level in group["levels"]
}


def build_rules(observed_pool_types: Iterable[str] = ()) -> list[dict[str, Any]]:
    """返回内置保底折算上限，以及数据中新出现并需要展示的破幕类型。"""
    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for base in DEFAULT_RULES:
        merged.append(dict(base))
        seen.add(base["pool_type"])
    for pool_type in sorted(set(observed_pool_types)):
        if pool_type in seen or not isinstance(pool_type, str) or not pool_type:
            continue
        merged.append(
            {
                "pool_type": pool_type,
                "hard_pity": 80,
                "group": "其他",
                "tone": "silver",
                "limited_up_pity": False,
                "note": "新出现的破幕类型 · 默认 80 抽",
            }
        )
        seen.add(pool_type)
    return merged


def _round(value: float | None, digits: int = 1) -> float | None:
    return None if value is None else round(value, digits)


def luck_rating(avg_gold_pulls: float | None) -> dict[str, Any] | None:
    """按平均出金抽数返回欧皇等级；区间以各档上限为界，比较显示的一位小数。"""
    if avg_gold_pulls is None:
        return None
    value = round(float(avg_gold_pulls), 1)
    if value < LUCK_TIERS[0]["min"]:
        return None
    for tier in LUCK_TIERS:
        if tier["max"] is None or value <= tier["max"]:
            return dict(tier)
    return None


def _gold_entry(row: dict[str, Any], pulls_used: int) -> dict[str, Any]:
    return {
        "seq": row["seq"],
        "item_name": row["item_name"],
        "item_type": row["item_type"],
        "pool_type": row["pool_type"],
        "occurred_at": row["occurred_at"],
        "level": row["level"],
        "level_label": LEVEL_LABEL.get(int(row["level"]), "未知"),
        "pulls_used": pulls_used,
    }


def _uses_limited_up_pity(pool_type: str, rule: dict[str, Any]) -> bool:
    """兼容缺少新标志的旧规则；内置两类限时池默认启用限定保底。"""
    return bool(rule.get("limited_up_pity", pool_type in LIMITED_UP_POOL_TYPES))


def build_analysis(rows: list[dict[str, Any]], rules: list[dict[str, Any]]) -> dict[str, Any]:
    """计算总览、分池进度与图鉴。

    rows 必须按实际抽取顺序从旧到新排列，且同一破幕类型互不穿插（官方分页
    的倒序快照会把整页逆转，因此该前提成立）。每条五星的 pulls_used 是该
    类型自上次五星以来消耗的抽数（包含抽出五星的这一抽）；pity_used 则是
    该次五星对应的保底累计：限时池为自上次限定五星起的抽数，其他池为自
    上次任意五星起的抽数。

    平均出金与固定池评级只统计已抽出五星的 pulls_used，不把当前尚未出
    五星的垫抽计入分子。限时池不拿任何五星的间隔做欧非评级。
    “每限定角色/动机需”只累计从上次限定五星到这次限定五星的完整周期，
    再除以已抽到的限定五星数；当前未完成周期不计入。常驻五星所在周期
    也会被完整计入，因此这个均值包含了为当期限定五星付出的常驻出金。
    """
    ordered: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["level"] = int(item.get("level", 0))
        item["seq"] = int(item["seq"])
        ordered.append(item)
    ordered.sort(key=lambda r: r["seq"])

    rule_by_type = {rule["pool_type"]: rule for rule in rules}
    rule_order = {rule["pool_type"]: index for index, rule in enumerate(rules)}
    counts = Counter(row["pool_type"] for row in ordered)
    tier_counts = Counter(row["level"] for row in ordered)
    gold_history: list[dict[str, Any]] = []

    banners: list[dict[str, Any]] = []
    for pool_type in sorted(counts, key=lambda name: (rule_order.get(name, 999), name)):
        pool_rows = [row for row in ordered if row["pool_type"] == pool_type]
        rule = rule_by_type.get(pool_type, {})
        hard_pity = int(rule.get("hard_pity", 80))
        limited_up_pity = _uses_limited_up_pity(pool_type, rule)
        gold_gap = 0
        pity = 0
        gold_count = 0
        limited_count = 0
        standard_count = 0
        settled_pulls = 0
        completed_limited_pulls = 0
        latest_gold: dict[str, Any] | None = None
        for row in pool_rows:
            gold_gap += 1
            pity += 1
            if row["level"] >= GOLD_LEVEL:
                gold_count += 1
                entry = _gold_entry(row, gold_gap)
                entry["pity_used"] = pity
                if row["level"] == LIMITED_LEVEL:
                    limited_count += 1
                    if limited_up_pity:
                        completed_limited_pulls += pity
                elif row["level"] == GOLD_LEVEL:
                    standard_count += 1
                settled_pulls += gold_gap
                gold_history.append(entry)
                latest_gold = entry
                gold_gap = 0
                # 两类限时池只有限定五星清零保底；其他池仍由任意五星清零。
                if not limited_up_pity or row["level"] == LIMITED_LEVEL:
                    pity = 0
        pulls = len(pool_rows)
        # 平均每个五星实际花了多少抽；当前进度里的垫抽不算进分子。
        average_gold_pulls = _round(settled_pulls / gold_count if gold_count else None)
        average_limited_pulls = _round(
            completed_limited_pulls / limited_count
            if limited_up_pity and limited_count
            else None
        )
        banners.append(
            {
                "pool_type": pool_type,
                "group": rule.get("group", "其他"),
                "tone": rule.get("tone", "silver"),
                "note": rule.get("note", "自定义破幕类型"),
                "pulls": pulls,
                "share": _round(pulls / len(ordered) * 100 if ordered else 0) or 0.0,
                "gold_count": gold_count,
                "gold_rate": _round(gold_count / pulls * 100 if pulls else None) or 0.0,
                "avg_gold_pulls": average_gold_pulls,
                "luck": None if limited_up_pity else luck_rating(average_gold_pulls),
                "limited_up_pity": limited_up_pity,
                "limited_count": limited_count,
                "standard_five_star_count": standard_count,
                "limited_rate": _round(limited_count / pulls * 100 if pulls else None) or 0.0,
                "standard_five_star_rate": _round(
                    standard_count / pulls * 100 if pulls else None
                ) or 0.0,
                "completed_limited_pulls": completed_limited_pulls,
                "avg_limited_pulls": average_limited_pulls,
                "current_pity": pity,
                "current_gold_gap": gold_gap,
                "hard_pity": hard_pity,
                "remaining": max(0, hard_pity - pity),
                "latest_gold": latest_gold,
            }
        )

    # 记录页默认按实际出金顺序从早到晚编号（1、2、3…），筛选后仍保留全集序号。
    gold_history.sort(key=lambda item: item["seq"])
    for ordinal, entry in enumerate(gold_history, 1):
        entry["ordinal"] = ordinal

    total = len(ordered)
    gold_count = sum(1 for row in ordered if row["level"] >= GOLD_LEVEL)
    qualities: list[dict[str, Any]] = []
    for group in QUALITY_GROUPS:
        amount = sum(tier_counts.get(level, 0) for level in group["levels"])
        qualities.append(
            {
                **group,
                "count": amount,
                "percent": _round(amount / total * 100 if total else 0) or 0.0,
            }
        )

    item_counter: Counter[tuple[str, str, int]] = Counter()
    item_pools: dict[tuple[str, str, int], set[str]] = defaultdict(set)
    for row in ordered:
        if row["level"] >= GOLD_LEVEL:
            key = (row["item_name"], row["item_type"], row["level"])
            item_counter[key] += 1
            item_pools[key].add(row["pool_type"])
    gold_items = [
        {
            "item_name": name,
            "item_type": item_type,
            "level": level,
            "level_label": LEVEL_LABEL.get(level, "未知"),
            "count": count,
            "pool_types": sorted(item_pools[(name, item_type, level)]),
        }
        for (name, item_type, level), count in sorted(
            item_counter.items(), key=lambda pair: (-pair[1], pair[0][0])
        )
    ]

    # 只累计抽出五星所花的抽数；尚未出五星的垫抽不计入。
    settled_gold_pulls = sum(entry["pulls_used"] for entry in gold_history)
    average_gold = _round(settled_gold_pulls / gold_count if gold_count else None)
    banner_by_type = {banner["pool_type"]: banner for banner in banners}

    def limited_cost(pool_type: str) -> dict[str, Any]:
        banner = banner_by_type.get(pool_type)
        if banner is None:
            return {
                "pulls": 0,
                "count": 0,
                "avg_pulls": None,
                "total_pulls": 0,
                "gold_count": 0,
                "standard_five_star_count": 0,
            }
        return {
            # pulls 是已结算限定周期的总抽数，也是 avg_pulls 的分子；
            # total_pulls 才是这个池子的全部抽数（包含当前未完成周期）。
            "pulls": banner["completed_limited_pulls"],
            "count": banner["limited_count"],
            "avg_pulls": banner["avg_limited_pulls"],
            "total_pulls": banner["pulls"],
            "gold_count": banner["gold_count"],
            "standard_five_star_count": banner["standard_five_star_count"],
        }

    limited_count = tier_counts.get(LIMITED_LEVEL, 0)
    standard_count = tier_counts.get(GOLD_LEVEL, 0)
    summary = {
        "total_pulls": total,
        "gold_count": gold_count,
        "gold_rate": _round(gold_count / total * 100 if total else 0) or 0.0,
        "limited_count": limited_count,
        "standard_five_star_count": standard_count,
        "limited_rate": _round(limited_count / total * 100 if total else 0) or 0.0,
        "standard_five_star_rate": _round(standard_count / total * 100 if total else 0) or 0.0,
        "avg_gold_pulls": average_gold,
        "luck": luck_rating(average_gold),
        "limited_character": limited_cost("限时剧目"),
        "limited_weapon": limited_cost("限时独白"),
        "gold_items": len(gold_items),
        "first_pull_at": ordered[0]["occurred_at"] if ordered else None,
        "last_pull_at": ordered[-1]["occurred_at"] if ordered else None,
    }

    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "rules": rules,
        "summary": summary,
        "qualities": qualities,
        "banners": banners,
        "gold_history": gold_history,
        "gold_items": gold_items,
    }


def filtered_gold_history(
    analysis: dict[str, Any],
    *,
    pool_type: str = "",
    query: str = "",
) -> list[dict[str, Any]]:
    needle = query.strip().lower()
    result: list[dict[str, Any]] = []
    for item in analysis.get("gold_history", []):
        if pool_type and item["pool_type"] != pool_type:
            continue
        if needle and needle not in item["item_name"].lower() and needle not in item["item_type"].lower():
            continue
        result.append(item)
    return result


def to_csv(rows: list[dict[str, Any]]) -> str:
    """生成带 BOM、可直接用 Excel 打开的中文 CSV。"""
    import csv
    import io

    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["序号", "物品类型", "名称", "破幕类型", "品质", "破幕时间"])
    for index, row in enumerate(rows, 1):
        writer.writerow(
            [
                index,
                row["item_type"],
                row["item_name"],
                row["pool_type"],
                LEVEL_LABEL.get(int(row["level"]), "未知"),
                row["occurred_at"],
            ]
        )
    return "\ufeff" + stream.getvalue()
