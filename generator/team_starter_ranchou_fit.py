"""先発の乱調保有枠を選手像に応じて年代間で振り替える。"""
from collections import Counter


def cohort(p):
    if (p.get("role") != "投手" or p.get("position") != "先発"
            or p.get("category") != "架空球団用" or p.get("roster_origin") != "domestic"
            or p.get("nationality") != "日本" or not isinstance(p.get("age"), int)):
        return None
    if 23 <= p["age"] <= 26:
        return "donor"
    if 27 <= p["age"] <= 30:
        return "early"
    if 31 <= p["age"] <= 34:
        return "late"


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    name = "乱調"
    by_name = {r["name"]: r for r in ability_rows}
    if name not in by_name or by_name[name].get("kind") != "red" or by_name[name].get("target_role") not in ("投手", "共通"):
        return
    groups = {n: r.get("group") or n for n, r in by_name.items()}
    reds = {n for n, r in by_name.items() if r.get("kind") == "red"}

    def val(p, k):
        return ability_numeric_value(p.get("abilities", {}), k)

    def ct(p):
        return val(p, "コントロール")

    def sta(p):
        return val(p, "スタミナ")

    def speed(p):
        return val(p, "球速")

    eligible = [p for p in players if cohort(p) and all(val(p, k) is not None for k in ("コントロール", "スタミナ", "球速"))]

    def can_donate(p):
        traits = p["special_abilities"]
        low, _ = special_count_bounds(p["category"], p.get("player_class"))
        # 実在23〜26歳の少数標本が示す先発像（制球45以上・スタミナ56以上）を
        # 一律に消さず、そこから外れる選手に限る。
        return (cohort(p) == "donor" and name in traits
                and (ct(p) < 45 or sta(p) < 56)
                and sum(map(is_countable_special, traits)) > low)

    def can_receive(p):
        traits = p["special_abilities"]
        _, high = special_count_bounds(p["category"], p.get("player_class"))
        if cohort(p) == "early":
            suitable = 46 <= ct(p) <= 70 and 54 <= sta(p) <= 77 and 145 <= speed(p) <= 157
        elif cohort(p) == "late":
            suitable = 38 <= ct(p) <= 72 and 54 <= sta(p) <= 76 and 148 <= speed(p) <= 158
        else:
            return False
        return (suitable and name not in traits and "投手調子安定" not in traits
                and sum(map(is_countable_special, traits)) < high
                and len(reds.intersection(traits)) < 3
                and is_special_allowed_for_player(name, p["role"], p["position"], p.get("sub_positions"),
                                                  {k: p.get(k) for k in aptitude_keys})
                and not special_rivals(traits, name, groups, conflicts))

    def score(p):
        target_ct, target_sta = (48, 65) if cohort(p) == "late" else (57, 62)
        return (abs(ct(p)-target_ct)/12 + abs(sta(p)-target_sta)/12 + abs(speed(p)-152)/6
                - .18 * len({"抜け球", "スロースターター", "四球"}.intersection(p["special_abilities"])))

    donors = sorted([p for p in eligible if can_donate(p)],
                    key=lambda p: (min(ct(p)-45, sta(p)-56), p["seed"]))
    # Older cohorts have very few real unique players: keep the club's
    # number of holders exactly fixed rather than forcing the ratios.
    for q in donors:
        if make_sub_rng(q["seed"], "team_starter_ranchou_swap_v1").random() >= .82:
            continue
        # 乱調と制球の全体的な関連も守る。制球差が大きい組は移さない。
        pool = [p for p in eligible if can_receive(p) and ct(p)-ct(q) <= 20]
        if not pool:
            continue
        p = min(pool, key=lambda p: (cohort(p) != "late", score(p), p["seed"]))
        q["special_abilities"].remove(name)
        p["special_abilities"].append(name)
        counters[cohort(p)] += 1
