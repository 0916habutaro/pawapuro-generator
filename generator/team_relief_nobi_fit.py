"""球団内の救援投手で、ノビのC/B不足と過多を抑える。

2024〜2026年末の実在で18〜22歳救援はノビC/Bが少なめに生成され、
31〜34歳救援は同程度の球速でもC/Bが多い。年代の差信号に限って、
近い球速・同じ投げ手の2人の隣接ランクを交換する。
各球団の救援のノビの全ランク個数は厳密に不変。
"""
from collections import Counter


def domestic_relief(p):
    return (p.get("role") == "投手" and p.get("position") in ("中継ぎ", "抑え")
            and p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"
            and p.get("nationality") == "日本" and isinstance(p.get("age"), int))


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    allowed = {row["name"] for row in ability_rows if row.get("target_role") in ("投手", "共通")}
    if not {"ノビB", "ノビC", "ノビD"} <= allowed:
        return

    def rank(p):
        return p.get("abilities", {}).get("ranked_specials", {}).get("ノビ")

    def speed(p):
        return ability_numeric_value(p.get("abilities", {}), "球速")

    def hand(p):
        return (p.get("batting_throwing") or "")[:2]

    # Protect existing high-velocity/fastball-type veterans, and those whose
    # strikeout and speed-stability profile jointly supports the rank.
    donors = [
        p for p in players if domestic_relief(p) and 31 <= p["age"] <= 34
        and rank(p) in ("ノビB", "ノビC") and speed(p) is not None and speed(p) <= 153
        and p.get("archetype") != "速球"
        and not {"奪三振", "球速安定"}.issubset(p.get("special_abilities") or [])
    ]
    # In the actual young-card sample the shortfall was concentrated at
    # 150–153 km/h; do not assume that every very fast pitcher has good life.
    recipients = [
        p for p in players if domestic_relief(p) and 18 <= p["age"] <= 22
        and rank(p) in ("ノビC", "ノビD") and speed(p) is not None and 150 <= speed(p) <= 157
        and "軽い球" not in (p.get("special_abilities") or [])
        and hand(p) in ("右投", "左投")
    ]
    recipients.sort(key=lambda p: (rank(p) != "ノビC", speed(p) > 153, -speed(p), p["seed"]))
    used = set()
    for q in recipients:
        target = "ノビB" if rank(q) == "ノビC" else "ノビC"
        if make_sub_rng(q["seed"], "team_relief_nobi_swap_v1").random() >= (.90 if speed(q) <= 153 else .58):
            continue
        eligible = [p for p in donors if rank(p) == target and p["seed"] not in used
                    and hand(p) == hand(q) and 0 <= speed(q) - speed(p) <= 4]
        if not eligible:
            continue
        p = min(eligible, key=lambda p: (speed(q) - speed(p), p.get("player_class") in ("スター級", "一軍主力級"),
                                         -(p.get("age") or 0), p["seed"]))
        old = rank(q)
        p["abilities"]["ranked_specials"]["ノビ"] = old
        q["abilities"]["ranked_specials"]["ノビ"] = target
        used.add(p["seed"])
        counters[old + "→" + target] += 1
