"""日本人選手の能力の両端を、実在の最小・最大に収まるようになだらかに縮める（洗い出し結果_2026-12-27_改修指示.md PR 1）。

球団確定後の最終段の、いちばん最後に呼ぶ。折れ点より内側の値は動かさない。
能力の値とそのランク文字（A〜G）だけを変え、特能・ランク特能・背番号・編成は変えない。
"""
import math
from collections import Counter

# 能力 → (折れ点, 端, 端を移す先)。折れ点から端までは直線で縮め、端より外は端と同じ値にする
LOW_ENDS = {
    "野手": {"ミート": (22, 4, 12), "走力": (28, 10, 23), "肩力": (40, 20, 36), "守備力": (32, 11, 24), "捕球": (30, 1, 17)},
    "投手": {},
}
HIGH_ENDS = {
    "野手": {"走力": (94, 100, 97), "肩力": (87, 100, 96), "守備力": (82, 100, 90), "捕球": (82, 100, 92)},
    "投手": {"スタミナ": (84, 100, 90)},
}
# 球速（投手）は下側だけ。136km/h 未満の、136 との差を 0.3 倍にする
SPEED_LOW_KNEE, SPEED_LOW_RATE = 136, 0.3
# 上限で切られて同じ値に固まっている選手は、先にこの幅で下げてから縮める（縮めた先に山を作らないため）
ABILITY_MAX, MAX_SPREAD = 100, 5


def eligible(p):
    return p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"


def round_half_up(value):
    return math.floor(value + 0.5)


def shrink(value, end):
    """折れ点より外の値を、端が移す先に来るように直線で縮める（端が折れ点より下なら下側、上なら上側）。"""
    knee, edge, target = end
    outside = min(1.0, max(0.0, (value - knee) / (edge - knee)))
    return value if outside == 0 else round_half_up(knee + (target - knee) * outside)


def adjust(players, *, make_sub_rng, ability_numeric_value, ability, set_pitcher_speed, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    for p in players:
        role = p.get("role")
        if not eligible(p) or role not in LOW_ENDS:
            continue
        abilities = p["abilities"]
        for side, ends in (("low", LOW_ENDS[role]), ("high", HIGH_ENDS[role])):
            for key, end in ends.items():
                value = ability_numeric_value(abilities, key)
                if value is None:
                    continue
                start = value
                if side == "high" and value >= ABILITY_MAX:
                    # 能力ごとに別の副乱数にして、ほかの能力が上限かどうかで結果が変わらないようにする
                    start -= make_sub_rng(p["seed"], f"team_ability_range_v1:{key}").randint(0, MAX_SPREAD)
                new = shrink(start, end)
                if new != value:
                    abilities[key] = ability(new)
                    counters[key, side] += 1
        if role == "投手":
            speed = ability_numeric_value(abilities, "球速")
            if speed is not None and speed < SPEED_LOW_KNEE:
                new = round_half_up(SPEED_LOW_KNEE - (SPEED_LOW_KNEE - speed) * SPEED_LOW_RATE)
                if new != speed:
                    set_pitcher_speed(abilities, new)
                    counters["球速", "low"] += 1
