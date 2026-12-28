"""日本人の1年目・若手の変化量・守備・特能の数を実在に近づける（洗い出し結果_2026-12-27_改修指示.md PR 5）。

球団確定後の最終段で呼ぶ。変化球・守備力・捕球・ミート・通常特能だけを変え、編成・年齢・背番号は変えない。
"""
from collections import Counter

from generator.team_ability_range_fit import round_half_up

ENTRY_ROUTES = ("大卒", "社会人", "独立・クラブ")
INDEPENDENT = "独立・クラブ"
# 1年目の投手の総変化量 → (減らす人の割合, 減らす数, もう1つ減らす人の割合)。表の最大以上は最大と同じ
MOVEMENT_CUTS = {
    6: (0.35, 1, 0.0), 7: (0.65, 1, 0.15), 8: (1.0, 1, 0.60), 9: (1.0, 2, 0.40),
    10: (1.0, 3, 0.0), 11: (1.0, 3, 0.0), 12: (1.0, 4, 0.0),
}
# 独立の投手のうち、3球種以上から1つ外す割合
INDEPENDENT_PITCH_RATE = 0.65
# 1年目の野手: 能力 → (前の中心, 後の中心, 幅の倍率)。19歳以下の捕球・守備力は幅が合っているので下げるだけ（四捨五入で −2・−1 になる）
ROOKIE_FIELDER = {"捕球": (42.4, 39.8, 0.85), "守備力": (45.4, 43.9, 0.90), "ミート": (36.0, 36.0, 0.90)}
ROOKIE_TEEN_FIELDER = {"捕球": (42.4, 40.6, 1.0), "守備力": (45.4, 44.8, 1.0), "ミート": (36.0, 36.0, 0.90)}
TEEN_MAX_AGE = 19
# 通常特能を1つずつ外す割合
TEEN_FIELDER_RED_RATE, YOUNG_FIELDER_RED_RATE, ROOKIE_PITCHER_GREEN_RATE = 0.60, 0.22, 0.45


def eligible(p):
    return p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic" and p.get("nationality") == "日本"


def movement_cut(total, gate, extra):
    """減らす総変化量。gate・extra は選手ごとの副乱数（0以上1未満）。"""
    rate, cut, extra_rate = MOVEMENT_CUTS.get(min(total, max(MOVEMENT_CUTS)), (0.0, 0, 0.0))
    return cut + int(extra < extra_rate) if gate < rate else 0


def special_drop(p):
    """(外す特能の種別, 1つあたりの割合)。対象でなければ None。"""
    years = p.get("npb_years")
    if p["role"] == "野手":
        if p["age"] <= TEEN_MAX_AGE:
            return "red", TEEN_FIELDER_RED_RATE
        return ("red", YOUNG_FIELDER_RED_RATE) if years in (2, 3) else None
    return ("green", ROOKIE_PITCHER_GREEN_RATE) if years == 1 else None


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, ability, primary_breaking_balls,
           primary_total_movement, reduce_primary_total_movement, remove_extra_primary_pitches,
           enforce_second_pitch_movement_order, special_count_bounds, is_countable_special, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    kinds = {row["name"]: row.get("kind") for row in ability_rows}
    for p in players:
        if not eligible(p):
            continue
        rookie = p.get("npb_years") == 1
        rng = make_sub_rng(p["seed"], "team_rookie_spread_v1")
        extra, gate, pitch_gate = rng.random(), rng.random(), rng.random()

        if p["role"] == "投手":
            balls = p["breaking_balls"]
            if rookie and p.get("entry_route") in ENTRY_ROUTES:
                total = primary_total_movement(balls)
                cut = movement_cut(total, gate, extra)
                if cut:
                    reduce_primary_total_movement(rng, balls, total - cut)
                    # 同じ方向の第2球種が第1球種より大きくならないようにそろえる
                    enforce_second_pitch_movement_order(balls)
                    counters["movement"] += 1
            if p.get("entry_route") == INDEPENDENT:
                count = len(primary_breaking_balls(balls))
                if count >= 3 and pitch_gate < INDEPENDENT_PITCH_RATE:
                    remove_extra_primary_pitches(balls, count - 1)
                    counters["pitch"] += 1
        elif rookie:
            table = ROOKIE_TEEN_FIELDER if p["age"] <= TEEN_MAX_AGE else ROOKIE_FIELDER
            for key, (before, after, scale) in table.items():
                value = ability_numeric_value(p["abilities"], key)
                new = max(1, round_half_up(after + (value - before) * scale))
                if new != value:
                    p["abilities"][key] = ability(new)
                    counters[key] += 1

        drop = special_drop(p)
        if drop is None:
            continue
        kind, rate = drop
        low, _ = special_count_bounds(p["category"], p.get("player_class"))
        traits = p["special_abilities"]
        for name in [name for name in traits if kinds.get(name) == kind]:
            if rng.random() >= rate:
                continue
            # 特能数の下限は守る（下限に数えない特能は外してよい）
            if is_countable_special(name) and sum(map(is_countable_special, traits)) <= low:
                continue
            traits.remove(name)
            counters["special", kind] += 1
