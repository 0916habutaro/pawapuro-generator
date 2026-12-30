"""日本人投手の年齢×役割ごとの制球・球速・変化量・ランク特能を実在に近づける（洗い出し結果_2026-12-27_改修指示.md PR 6）。

球団確定後の最終段で、先発の上位の仕上げの前に呼ぶ。コントロール・球速・第一球種の変化量・ノビ・回復だけを変える。
"""
import math
from collections import Counter

# 先発のコントロールに足す値: (年齢, 足す値)。間は直線
STARTER_CONTROL = ((27, 0.0), (28, 1.0), (30, 4.0), (33, 4.0), (35, 2.0), (45, 1.5))
STARTER_CONTROL_MAX = 92
# 30〜33歳の先発の、150km以上の球速を2（この割合を外れたら1）下げる
VETERAN_AGES, VETERAN_MIN_SPEED, VETERAN_TWO_RATE = range(30, 34), 150, 0.7
# 25〜29歳の先発の、いちばん大きい変化球を1上げる割合。総変化量がこの幅の投手だけ、1球の上限まで
PRIME_AGES, PRIME_PITCH_RATE, PRIME_TOTALS, PRIME_PITCH_MAX = range(25, 30), 0.35, range(4, 8), 5
# 26〜29歳の救援のコントロールは1（この割合で2）下げる
RELIEF_AGES, RELIEF_TWO_RATE, RELIEF_CONTROL_MIN = range(26, 30), 0.4, 20
# ノビ: 若い先発は1段上げ、ベテランは1段下げる
YOUNG_MAX_AGE, YOUNG_NOBI_RATE = 22, 0.28
OLD_STARTER_AGE, OLD_STARTER_NOBI_RATE = 30, 0.45
OLD_RELIEF_AGE, OLD_RELIEF_NOBI_RATE = 34, 0.60
# 回復: 26〜29歳の先発の D 以下を1段上げる
RECOVERY_AGES, RECOVERY_RATE = range(26, 30), 0.30
RANKS = "ABCDEFG"


def eligible(p):
    return (p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"
            and p.get("nationality") == "日本" and p.get("role") == "投手")


def interpolate(x, points):
    """折れ線の値。両端の外は端と同じ値にする。"""
    if x <= points[0][0]:
        return points[0][1]
    for (a, b), (c, d) in zip(points, points[1:]):
        if x <= c:
            return b + (d - b) * (x - a) / (c - a)
    return points[-1][1]


def rank_letter(p, group):
    return str(p["abilities"]["ranked_specials"].get(group) or "")[-1:]


def move_rank(p, group, step):
    """ランク特能を step 段動かす（正なら下げる）。A・G は動かさず、新しく作りもしない。"""
    letter = rank_letter(p, group)
    if not letter or letter not in RANKS[1:-1]:
        return False
    new = RANKS[max(1, min(len(RANKS) - 2, RANKS.index(letter) + step))]
    p["abilities"]["ranked_specials"][group] = group + new
    return new != letter


def raise_largest_pitch(p, limit, *, primary_breaking_balls, pitch_movement, breaking_by_name):
    """上限に届いていない第一球種のうち、いちばん大きいものを1上げる。上げられなければ False。"""
    balls = [ball for ball in primary_breaking_balls(p["breaking_balls"])
             if pitch_movement(ball) < min(limit, breaking_by_name[ball["name"]]["max_movement"])]
    if not balls:
        return False
    ball = max(balls, key=lambda ball: (pitch_movement(ball), ball["name"]))
    ball["movement"] = pitch_movement(ball) + 1
    if "level" in ball:
        ball["level"] = ball["movement"]
    return True


def adjust(players, *, make_sub_rng, ability_numeric_value, ability, pitcher_speed_value, set_pitcher_speed,
           primary_breaking_balls, primary_total_movement, pitch_movement, breaking_by_name, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    for p in players:
        if not eligible(p):
            continue
        rng = make_sub_rng(p["seed"], "team_pitcher_age_role_v1")
        # 選手の年齢・役割によらず同じ数だけ引く
        control_roll, speed_roll, pitch_roll, nobi_roll, recovery_roll = (rng.random() for _ in range(5))
        abilities, age = p["abilities"], p["age"]
        control = ability_numeric_value(abilities, "コントロール")
        if p["position"] == "先発":
            shift = interpolate(age, STARTER_CONTROL)
            # 小数の分だけ確率で切り上げる。もとから上限より高い投手は下げない
            new = max(control, min(STARTER_CONTROL_MAX, math.floor(control + shift + control_roll)))
            if shift and new != control:
                abilities["コントロール"] = ability(new)
                counters["starter_control"] += 1
            speed = pitcher_speed_value(abilities)
            if age in VETERAN_AGES and speed >= VETERAN_MIN_SPEED:
                set_pitcher_speed(abilities, speed - 1 - int(speed_roll < VETERAN_TWO_RATE))
                counters["speed"] += 1
            if (age in PRIME_AGES and pitch_roll < PRIME_PITCH_RATE
                    and primary_total_movement(p["breaking_balls"]) in PRIME_TOTALS
                    and raise_largest_pitch(p, PRIME_PITCH_MAX, primary_breaking_balls=primary_breaking_balls,
                                            pitch_movement=pitch_movement, breaking_by_name=breaking_by_name)):
                counters["movement"] += 1
            if age <= YOUNG_MAX_AGE:
                if nobi_roll < YOUNG_NOBI_RATE and move_rank(p, "ノビ", -1):
                    counters["nobi_up"] += 1
            elif age >= OLD_STARTER_AGE and nobi_roll < OLD_STARTER_NOBI_RATE and move_rank(p, "ノビ", 1):
                counters["nobi_down"] += 1
            if (age in RECOVERY_AGES and recovery_roll < RECOVERY_RATE and rank_letter(p, "回復") in ("D", "E", "F")
                    and move_rank(p, "回復", -1)):
                counters["recovery"] += 1
        else:
            if age in RELIEF_AGES:
                new = min(control, max(RELIEF_CONTROL_MIN, control - 1 - int(control_roll < RELIEF_TWO_RATE)))
                if new != control:
                    abilities["コントロール"] = ability(new)
                    counters["relief_control"] += 1
            if age >= OLD_RELIEF_AGE and nobi_roll < OLD_RELIEF_NOBI_RATE and move_rank(p, "ノビ", 1):
                counters["nobi_down"] += 1
