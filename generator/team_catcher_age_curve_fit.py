"""日本人捕手の守備力・捕球を、実在の年齢の傾き（若手は低く、30代は高い）に近づける（洗い出し結果_2026-12-27_改修指示.md PR 5）。

球団確定後の最終段で呼ぶ。22歳以上の捕手の守備力・捕球だけを変える。
"""
import math
from collections import Counter

MIN_AGE = 22
# (年齢, 足す値)。間は直線
AGE_SHIFTS = {
    "守備力": ((22, 0.0), (23, -2.6), (25, -2.6), (27, 0.0), (29, 0.0), (30, 1.8), (33, 2.4), (34, 2.6)),
    "捕球": ((22, 0.0), (23, -2.8), (25, -2.8), (27, 0.0), (29, 0.6), (30, 2.8), (33, 3.4), (34, 1.2)),
}
# 23〜25歳は、この中心のまわりに幅を縮めてからずらす
YOUNG_AGES, YOUNG_SCALE = range(23, 26), 0.85
YOUNG_CENTERS = {"守備力": 47.5, "捕球": 44.2}


def eligible(p):
    return (p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic" and p.get("nationality") == "日本"
            and p.get("role") == "野手" and p.get("position") == "捕手" and p["age"] >= MIN_AGE)


def age_shift(key, age):
    points = AGE_SHIFTS[key]
    if age <= points[0][0]:
        return points[0][1]
    for (a, b), (c, d) in zip(points, points[1:]):
        if age <= c:
            return b + (d - b) * (age - a) / (c - a)
    return points[-1][1]


def adjusted(key, age, value):
    """ずらしたあとの値（丸める前）。"""
    center = YOUNG_CENTERS[key]
    base = center + (value - center) * YOUNG_SCALE if age in YOUNG_AGES else value
    return base + age_shift(key, age)


def adjust(players, *, make_sub_rng, ability_numeric_value, ability, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    for p in players:
        if not eligible(p):
            continue
        rng = make_sub_rng(p["seed"], "team_catcher_age_curve_v1")
        for key in AGE_SHIFTS:
            value = ability_numeric_value(p["abilities"], key)
            # 小数の分だけ確率で切り上げ、平均がずらす量のとおりになるようにする
            new = min(100, max(1, math.floor(adjusted(key, p["age"], value) + rng.random())))
            if new != value:
                p["abilities"][key] = ability(new)
                counters[key] += 1
