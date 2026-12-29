"""日本人先発の査定の上位を実在に近づける（洗い出し結果_2026-12-27_改修指示.md PR 6）。

球団確定後の最終段で、投手の年齢×役割の仕上げのすぐあとに呼ぶ。22歳以上の先発の査定を、今の査定に応じて動かす。
コントロール・スタミナ・球速・第一球種の変化量だけを1ずつ変え、特能・ランク特能・編成は変えない。
"""
from collections import Counter

from generator.team_pitcher_age_role_fit import eligible, interpolate, raise_largest_pitch

MIN_AGE = 22
# (今の査定, 査定を動かす量)。間は直線。実在まで届かせず、差の6〜7割を埋める強さ
RATING_SHIFTS = ((285, 0), (300, -3), (340, -3), (350, 0), (364, 7), (379, 17), (401, 29), (425, 29), (460, 20), (500, 8))
# 32歳以上は上げる量を半分にする（実在の上位5%は最高31歳）
VETERAN_AGE, VETERAN_SCALE = 32, 0.5
# 1ずつ動かす順。選手ごとに1つ目か2つ目から始める
UP_ORDER = ("コントロール", "スタミナ", "球速", "スタミナ", "変化量", "コントロール", "スタミナ", "コントロール")
DOWN_ORDER = ("コントロール", "スタミナ")
MAXIMUMS, MINIMUM = {"コントロール": 90, "スタミナ": 86}, 40
PITCH_MAX, TOTAL_MOVEMENT_MAX = 6, 12
SPEED_MIN_RATING, SPEED_MIN, SPEED_MAX = 385, 150, 158
# 目標との差がこれより小さくなったら止める
TOLERANCE = 2
# 1で動く査定が大きいので、残りがこれより小さいときは上げない
SPEED_MIN_LEFT, PITCH_MIN_LEFT = 6, 8
MAX_STEPS = 60


def rating_shift(rating, age):
    """今の査定から動かす量。"""
    shift = interpolate(rating, RATING_SHIFTS)
    return shift * VETERAN_SCALE if shift > 0 and age >= VETERAN_AGE else shift


def adjust(players, *, make_sub_rng, pitcher_rating, ability_numeric_value, ability, pitcher_speed_value, set_pitcher_speed,
           primary_breaking_balls, primary_total_movement, pitch_movement, breaking_by_name, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    for p in players:
        if not eligible(p) or p["position"] != "先発" or p["age"] < MIN_AGE:
            continue
        start = pitcher_rating(p)
        goal = rating_shift(start, p["age"])
        if abs(goal) < TOLERANCE:
            continue
        up, abilities = goal > 0, p["abilities"]
        order = UP_ORDER if up else DOWN_ORDER
        first = make_sub_rng(p["seed"], "team_starter_rating_shape_v1").randrange(2)
        counters["up" if up else "down"] += 1
        for step in range(first, first + MAX_STEPS):
            left = goal - (pitcher_rating(p) - start)
            if (left if up else -left) < TOLERANCE:
                break
            key = order[step % len(order)]
            if key == "変化量":
                if (left >= PITCH_MIN_LEFT and primary_total_movement(p["breaking_balls"]) < TOTAL_MOVEMENT_MAX
                        and raise_largest_pitch(p, PITCH_MAX, primary_breaking_balls=primary_breaking_balls,
                                                pitch_movement=pitch_movement, breaking_by_name=breaking_by_name)):
                    counters[key] += 1
            elif key == "球速":
                speed = pitcher_speed_value(abilities)
                if left >= SPEED_MIN_LEFT and start >= SPEED_MIN_RATING and SPEED_MIN <= speed < SPEED_MAX:
                    set_pitcher_speed(abilities, speed + 1)
                    counters[key] += 1
            else:
                value = ability_numeric_value(abilities, key)
                if up and value < MAXIMUMS[key]:
                    abilities[key] = ability(value + 1)
                    counters[key] += 1
                elif not up and value > MINIMUM:
                    abilities[key] = ability(value - 1)
                    counters[key] -= 1
