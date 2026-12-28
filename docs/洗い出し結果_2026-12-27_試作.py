"""洗い出し結果_2026-12-27_改修指示.md の試作コード（クラウド、main 263084a で600球団を流して確認したもの）。

generate_team の `return result` の直前（team_prime_catcher_fielding_restore.finalize のあと、roster_version == "v1" のときだけ）に
    foreign_multi_role → rookies → catcher_age → pitcher_age_role → starter_shape → specials_finish → route → ability_range
の順で呼ぶ。A は app モジュール（本番では、これまでの team_*_fit.py と同じように必要な関数を引数で渡す）。
乱数は選手ごとの副乱数 A.make_sub_rng(p["seed"], 名前) だけを使い、共通の乱数は進めない。
"""
import math


def is_domestic(p):
    return p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"


def is_japanese(p):
    return is_domestic(p) and p.get("nationality") == "日本"


def lerp(x, points):
    if x <= points[0][0]:
        return points[0][1]
    for (a, b), (c, d) in zip(points, points[1:]):
        if x <= c:
            return b + (d - b) * (x - a) / (c - a)
    return points[-1][1]


def countable(A, p):
    return sum(map(A.is_countable_special, p["special_abilities"]))


# ---------------------------------------------------------------- PR 1 上限・下限
# 能力: (下側の入力の端, 下側の出力の端, 下側の折れ点, 上側の折れ点, 入力100のときの出力)
ABILITY_RANGE = {
    "ミート": (4, 12, 22, None, None),
    "走力": (10, 23, 28, 94, 97),
    "肩力": (20, 36, 40, 87, 96),
    "守備力": (11, 24, 32, 82, 90),
    "捕球": (1, 17, 30, 82, 92),
}


def ability_range(players, A):
    for p in players:
        if not is_domestic(p):
            continue
        ab = p["abilities"]
        if p["role"] == "投手":
            stamina = A.ability_numeric_value(ab, "スタミナ")
            if stamina > 84:
                ab["スタミナ"] = A.ability(round(84 + (stamina - 84) * 6 / 16))
            speed = A.pitcher_speed_value(ab)
            if speed is not None and speed < 136:
                A.set_pitcher_speed(ab, round(136 - (136 - speed) * 0.3))
            continue
        for key, (low_in, low_out, low_knee, high_knee, high_out) in ABILITY_RANGE.items():
            before = v = x = A.ability_numeric_value(ab, key)
            if v < low_knee:
                x = low_knee - (low_knee - v) * (low_knee - low_out) / (low_knee - low_in)
            elif high_knee is not None and v > high_knee:
                if v >= 100:  # 100で切られて固まった値をならす
                    v = 100 - A.make_sub_rng(p["seed"], "team_ability_range_v1:" + key).randint(0, 5)
                x = high_knee + (v - high_knee) * (high_out - high_knee) / (100 - high_knee)
            if round(x) != before:
                ab[key] = A.ability(round(x))


# ---------------------------------------------------------------- PR 2 外国人投手の適性
def foreign_multi_role(players, A):
    for p in players:
        if p.get("role") != "投手" or p.get("roster_origin") != "foreign_import":
            continue
        u = A.make_sub_rng(p["seed"], "team_foreign_multi_role_v1").random()
        new = {}
        if p["position"] == "先発":
            if u < 0.69:
                new = {"reliever_aptitude": "◎"}
            elif u < 0.80:
                new = {"reliever_aptitude": "◎", "closer_aptitude": "◎"}
        elif p.get("closer_aptitude") != "◎" and u < 0.30:
            new = {"closer_aptitude": "◎"}
        for key, mark in new.items():
            p[key] = mark
            if key in p["abilities"]:
                p["abilities"][key] = mark


# ---------------------------------------------------------------- PR 5 1年目・若手
def rookies(players, A, kind):  # kind: 特能の名前 → 種別（data/special_abilities.csv の kind）
    for p in players:
        if not is_japanese(p):
            continue
        years, role = p.get("npb_years"), p["role"]
        rng = A.make_sub_rng(p["seed"], "team_rookie_spread_v1")
        u = [rng.random() for _ in range(3)]
        if role == "投手" and years == 1 and p.get("entry_route") in ("大卒", "社会人", "独立・クラブ"):
            total = A.primary_total_movement(p["breaking_balls"])
            cut = {
                6: int(u[0] < 0.35),
                7: 1 + int(u[0] < 0.15) if u[1] < 0.65 else 0,
                8: 1 + int(u[0] < 0.6), 9: 2 + int(u[0] < 0.4), 10: 3, 11: 3, 12: 4,
            }.get(min(total, 12), 0)
            if cut:
                A.reduce_primary_total_movement(rng, p["breaking_balls"], total - cut)
        if role == "投手" and p.get("entry_route") == "独立・クラブ":
            balls = A.primary_breaking_balls(p["breaking_balls"])
            if len(balls) >= 3 and u[2] < 0.65:
                p["breaking_balls"].remove(min(balls, key=lambda b: (A.pitch_movement(b), b["name"])))
        if role == "野手" and years == 1:
            ab = p["abilities"]
            if p["age"] <= 19:  # 高卒1年目は幅が合っているので、縮めずに下げるだけ
                table = (("捕球", 42.4, 40.6, 1.0), ("守備力", 45.4, 44.8, 1.0), ("ミート", 36.0, 36.0, 0.9))
            else:
                table = (("捕球", 42.4, 39.8, 0.85), ("守備力", 45.4, 43.9, 0.9), ("ミート", 36.0, 36.0, 0.9))
            for key, before, after, scale in table:
                ab[key] = A.ability(max(1, round(after + (A.ability_numeric_value(ab, key) - before) * scale)))

        low, _high = A.special_count_bounds(p["category"], p["player_class"])

        def drop(colour, rate):
            for name in list(p["special_abilities"]):
                if kind.get(name) == colour and rng.random() < rate:
                    if A.is_countable_special(name) and countable(A, p) <= low:
                        continue
                    p["special_abilities"].remove(name)

        if role == "野手" and p["age"] <= 19:
            drop("red", 0.60)
        elif role == "野手" and years in (2, 3):
            drop("red", 0.22)
        if role == "投手" and years == 1:
            drop("green", 0.45)


# ---------------------------------------------------------------- PR 5 捕手の年齢
CATCHER_FIELDING = ((22, 0), (23, -2.6), (25, -2.6), (27, 0), (29, 0), (30, 1.8), (33, 2.4), (34, 2.6), (45, 2.6))
CATCHER_CATCHING = ((22, 0), (23, -2.8), (25, -2.8), (27, 0), (29, 0.6), (30, 2.8), (33, 3.4), (34, 1.2), (45, 1.2))


def catcher_age(players, A):
    for p in players:
        if not is_japanese(p) or p.get("position") != "捕手" or p["age"] < 22:
            continue
        rng = A.make_sub_rng(p["seed"], "team_catcher_age_curve_v1")
        for key, points, middle in (("守備力", CATCHER_FIELDING, 47.5), ("捕球", CATCHER_CATCHING, 44.2)):
            v = A.ability_numeric_value(p["abilities"], key)
            shift = lerp(p["age"], points)
            x = middle + shift + (v - middle) * 0.85 if 23 <= p["age"] <= 25 else v + shift
            p["abilities"][key] = A.ability(max(1, min(100, math.floor(x + rng.random()))))


# ---------------------------------------------------------------- PR 5 社会人・独立
ROUTE_DROP = {("投手", "逃げ球"): 0.40, ("投手", "奪三振"): 0.25, ("投手", "負け運"): 0.60, ("野手", "強振多用"): 0.70}  # 奪三振は救援だけ


def route(players, A):
    for p in players:
        if not is_japanese(p):
            continue
        rng = A.make_sub_rng(p["seed"], "team_route_profile_v1")
        u = [rng.random() for _ in range(5)]
        if p.get("entry_route") == "社会人":
            low, _high = A.special_count_bounds(p["category"], p["player_class"])
            for roll, ((role, name), rate) in zip(u, ROUTE_DROP.items()):
                if role != p["role"] or name not in p["special_abilities"] or roll >= rate:
                    continue
                if name == "奪三振" and p["position"] == "先発":
                    continue
                if A.is_countable_special(name) and countable(A, p) <= low:
                    continue
                p["special_abilities"].remove(name)
            if p["role"] == "投手" and (p.get("npb_years") or 0) >= 2 and u[4] < 0.25:
                total = A.primary_total_movement(p["breaking_balls"])
                if total >= 5:
                    A.reduce_primary_total_movement(rng, p["breaking_balls"], total - 1)
        elif p.get("entry_route") == "独立・クラブ" and p["role"] == "野手":
            ab = p["abilities"]
            speed, power = (A.ability_numeric_value(ab, key) for key in ("走力", "パワー"))
            ab["走力"] = A.ability(max(speed, min(93, speed + 3 + int(u[0] * 4))))
            ab["パワー"] = A.ability(max(20, power - 2 - int(u[1] * 3)))


# ---------------------------------------------------------------- PR 6 投手の年齢×役割
STARTER_CONTROL = ((27, 0), (28, 1), (30, 4), (33, 4), (35, 2), (45, 1.5))
RANKS = "ABCDEFG"


def move_rank(p, group, step):  # step > 0 で1段下げる
    ranks = p["abilities"]["ranked_specials"]
    now = ranks.get(group)
    if now:
        ranks[group] = group + RANKS[max(1, min(5, RANKS.index(now[-1]) + step))]  # A・G には動かさない


def pitcher_age_role(players, A):
    for p in players:
        if not is_japanese(p) or p["role"] != "投手":
            continue
        rng = A.make_sub_rng(p["seed"], "team_pitcher_age_role_v1")
        u = [rng.random() for _ in range(5)]
        ab, age = p["abilities"], p["age"]
        control, speed = A.ability_numeric_value(ab, "コントロール"), A.pitcher_speed_value(ab)
        nobi = str(ab["ranked_specials"].get("ノビ") or "")[-1:]
        if p["position"] == "先発":
            shift = lerp(age, STARTER_CONTROL)
            if shift:
                ab["コントロール"] = A.ability(min(92, math.floor(control + shift + u[0])))
            if 30 <= age <= 33 and speed >= 150:
                A.set_pitcher_speed(ab, speed - 1 - int(u[1] < 0.7))
            if 25 <= age <= 29 and u[2] < 0.35:
                balls = [b for b in A.primary_breaking_balls(p["breaking_balls"])
                         if A.pitch_movement(b) < min(5, A.BREAKING_BY_NAME[b["name"]]["max_movement"])]
                if balls and 4 <= A.primary_total_movement(p["breaking_balls"]) <= 7:
                    ball = max(balls, key=lambda b: (A.pitch_movement(b), b["name"]))
                    ball["movement"] += 1
                    if "level" in ball:
                        ball["level"] = ball["movement"]
            if age <= 22 and u[3] < 0.28 and nobi in "CDEF":
                move_rank(p, "ノビ", -1)
            elif age >= 30 and u[3] < 0.45 and nobi in "BCDE":
                move_rank(p, "ノビ", 1)
            if 26 <= age <= 29 and u[4] < 0.30 and str(ab["ranked_specials"].get("回復") or "")[-1:] in ("D", "E", "F"):
                move_rank(p, "回復", -1)
        else:
            if 26 <= age <= 29:
                ab["コントロール"] = A.ability(max(20, control - 1 - int(u[0] < 0.4)))
            if age >= 34 and u[3] < 0.60 and nobi in "BCDE":
                move_rank(p, "ノビ", 1)


# ---------------------------------------------------------------- PR 6 先発の上位
# 今の査定 → 査定を動かす量
STARTER_SHAPE = ((285, 0), (300, -3), (340, -3), (350, 0), (364, 7), (379, 17), (401, 29), (425, 29), (460, 20), (500, 8))
STARTER_UP = ("コントロール", "スタミナ", "球速", "スタミナ", "変化", "コントロール", "スタミナ", "コントロール")
STARTER_DOWN = ("コントロール", "スタミナ")


def starter_shape(players, A, pitcher_rating):  # pitcher_rating: generator.rating.pitcher_rating
    for p in players:
        if not is_japanese(p) or p.get("position") != "先発" or p["age"] < 22:
            continue
        start = pitcher_rating(p)
        goal = lerp(start, STARTER_SHAPE)
        if goal > 0 and p["age"] >= 32:
            goal *= 0.5
        if abs(goal) < 2:
            continue
        ab = p["abilities"]
        steps = STARTER_UP if goal > 0 else STARTER_DOWN
        index = A.make_sub_rng(p["seed"], "team_starter_rating_shape_v1").randrange(2)
        for _ in range(60):
            left = goal - (pitcher_rating(p) - start)
            if (goal > 0 and left < 2) or (goal < 0 and left > -2):
                break
            key = steps[index % len(steps)]
            index += 1
            if goal > 0 and key == "変化":
                balls = [b for b in A.primary_breaking_balls(p["breaking_balls"])
                         if A.pitch_movement(b) < min(6, A.BREAKING_BY_NAME[b["name"]]["max_movement"])]
                if left >= 8 and balls and A.primary_total_movement(p["breaking_balls"]) < 12:
                    ball = max(balls, key=lambda b: (A.pitch_movement(b), b["name"]))
                    ball["movement"] += 1
                    if "level" in ball:
                        ball["level"] = ball["movement"]
            elif goal > 0 and key == "球速":
                speed = A.pitcher_speed_value(ab)
                if left >= 6 and start >= 385 and 150 <= speed < 158:
                    A.set_pitcher_speed(ab, speed + 1)
            elif goal > 0:
                value = A.ability_numeric_value(ab, key)
                if value < (90 if key == "コントロール" else 86):
                    ab[key] = A.ability(value + 1)
            else:
                value = A.ability_numeric_value(ab, key)
                if value > 40:
                    ab[key] = A.ability(value - 1)


# ---------------------------------------------------------------- PR 7 特能
RANK_SOFTEN = (("投手", "ケガしにくさ", "C", "D", 0.35), ("投手", "クイック", "F", "E", 0.45))
NEVER_TOGETHER = (("プルヒッター", "流し打ち"), ("インコースヒッター", "ミート多用"))


def specials_finish(players, A, master):
    """付け替えは今ある fictional_ability_special_link をそのまま使う（表の区分「架空球団用_日本人_仕上げ」）。"""
    for p in players:
        if not is_japanese(p):
            continue
        role = p["role"]
        aptitudes = {key: p.get(key) for key in A.PITCHER_APTITUDE_KEYS} if role == "投手" else None
        before = list(p["special_abilities"])
        after = A.fictional_ability_special_link(
            p["seed"], master, p, list(before),
            lambda name: A.is_special_allowed_for_player(name, role, p["position"], p.get("sub_positions"), aptitudes),
            p["abilities"], part="架空球団用_日本人_仕上げ", namespace="team_special_finish_v1",
        )
        # 1年目には足さない（外すだけ）。実在の1年目は特能が少ない
        p["special_abilities"] = [name for name in after if name in before] if p.get("npb_years") == 1 else after
        rng = A.make_sub_rng(p["seed"], "team_special_finish_rank_v1")
        ranks = p["abilities"]["ranked_specials"]
        for target, group, before, after, rate in RANK_SOFTEN:
            roll = rng.random()
            if target == role and ranks.get(group) == group + before and roll < rate:
                ranks[group] = group + after
        for a, b in NEVER_TOGETHER:
            roll = rng.random()
            if a in p["special_abilities"] and b in p["special_abilities"]:
                p["special_abilities"].remove(a if roll < 0.5 else b)
        # 若手で外した赤特の分を、実在で多い7〜12年目の三振で補う
        roll = rng.random()
        if (role == "野手" and 7 <= int(p.get("npb_years") or 0) <= 12 and roll < 0.25
                and A.ability_numeric_value(p["abilities"], "ミート") <= 40 and "三振" not in p["special_abilities"]
                and countable(A, p) < A.special_count_bounds(p["category"], p["player_class"])[1]
                and A.is_special_allowed_for_player("三振", role, p["position"], p.get("sub_positions"), aptitudes)):
            p["special_abilities"].append("三振")
            if A.special_constraint_violations(p):
                p["special_abilities"].remove("三振")
