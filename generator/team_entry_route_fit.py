"""社会人・独立の日本人選手の特能・変化量・能力を実在に近づける（洗い出し結果_2026-12-27_改修指示.md PR 5）。

球団確定後の最終段で、特能の仕上げのあと・能力の上限と下限の前に呼ぶ。
"""
from collections import Counter

INDUSTRIAL, INDEPENDENT = "社会人", "独立・クラブ"
# 社会人から外す通常特能: (役割, 特能, 外す割合)
INDUSTRIAL_DROPS = (("投手", "逃げ球", 0.40), ("投手", "奪三振", 0.25), ("投手", "負け運", 0.60), ("野手", "強振多用", 0.70))
# 救援だけから外す特能
RELIEF_ONLY = "奪三振"
# 社会人の投手（2年目以降）の総変化量を1減らす割合と、減らす人の総変化量の下限
INDUSTRIAL_MOVEMENT_RATE, INDUSTRIAL_MIN_MOVEMENT = 0.25, 5
# 独立の野手: 走力を +3〜6（上限93）、パワーを −2〜4（下限20）
SPEED_GAIN, SPEED_MAX = (3, 4), 93
POWER_LOSS, POWER_MIN = (2, 3), 20


def eligible(p):
    return p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic" and p.get("nationality") == "日本"


def adjust(players, *, make_sub_rng, ability_numeric_value, ability, primary_total_movement,
           reduce_primary_total_movement, enforce_second_pitch_movement_order, special_count_bounds,
           is_countable_special, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    for p in players:
        if not eligible(p):
            continue
        rng = make_sub_rng(p["seed"], "team_route_profile_v1")
        rolls = [rng.random() for _ in range(len(INDUSTRIAL_DROPS) + 1)]
        if p.get("entry_route") == INDUSTRIAL:
            low, _ = special_count_bounds(p["category"], p.get("player_class"))
            traits = p["special_abilities"]
            for roll, (role, name, rate) in zip(rolls, INDUSTRIAL_DROPS):
                if role != p["role"] or name not in traits or roll >= rate:
                    continue
                if name == RELIEF_ONLY and p["position"] == "先発":
                    continue
                if is_countable_special(name) and sum(map(is_countable_special, traits)) <= low:
                    continue
                traits.remove(name)
                counters["special", name] += 1
            if p["role"] == "投手" and (p.get("npb_years") or 0) >= 2 and rolls[-1] < INDUSTRIAL_MOVEMENT_RATE:
                total = primary_total_movement(p["breaking_balls"])
                if total >= INDUSTRIAL_MIN_MOVEMENT:
                    reduce_primary_total_movement(rng, p["breaking_balls"], total - 1)
                    # 同じ方向の第2球種が第1球種より大きくならないようにそろえる
                    enforce_second_pitch_movement_order(p["breaking_balls"])
                    counters["movement"] += 1
        elif p.get("entry_route") == INDEPENDENT and p["role"] == "野手":
            speed, power = (ability_numeric_value(p["abilities"], key) for key in ("走力", "パワー"))
            gain, loss = (first + int(roll * count) for roll, (first, count) in zip(rolls, (SPEED_GAIN, POWER_LOSS)))
            p["abilities"]["走力"] = ability(max(speed, min(SPEED_MAX, speed + gain)))
            p["abilities"]["パワー"] = ability(min(power, max(POWER_MIN, power - loss)))
            counters["independent_fielder"] += 1
