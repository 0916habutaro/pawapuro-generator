"""国内先発の回またぎ○を、救援適性とスタミナの実在選手像へ寄せる。"""
from collections import Counter


TRAIT = "回またぎ○"


def eligible(p):
    return (p.get("role") == "投手" and p.get("position") == "先発"
            and p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"
            and p.get("nationality") == "日本" and isinstance(p.get("age"), int))


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, primary_total_movement, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}
    presence = {"存在感", "投手存在感", "野手存在感"}

    def blue(p):
        return sum(n in presence or (n in by_name and by_name[n].get("kind") == "blue"
                   and is_countable_special(n)) for n in p["special_abilities"])

    def val(p, k):
        return ability_numeric_value(p.get("abilities", {}), k)

    def values(p):
        return val(p, "球速"), val(p, "コントロール"), val(p, "スタミナ")

    def quality(p):
        speed, ct, sta = values(p)
        return ((speed-150.4)/4.27 + (ct-55.27)/13.27 + (sta-56.56)/11.04
                + (primary_total_movement(p.get("breaking_balls") or [])-6.50)/1.63)/4

    def count(p):
        return sum(map(is_countable_special, p["special_abilities"]))

    def allowed(p):
        return is_special_allowed_for_player(TRAIT, p["role"], p["position"],
                    p.get("sub_positions"), {k:p.get(k) for k in aptitude_keys})

    if TRAIT not in by_name or by_name[TRAIT].get("kind") != "blue":
        return
    used = set()
    for p in players:
        if not eligible(p) or not 27 <= p["age"] <= 30 or not allowed(p):
            continue
        traits = p["special_abilities"]
        speed, ct, sta = values(p)
        if None in (speed, ct, sta) or not (140 <= speed <= 155 and 43 <= ct <= 77 and 50 <= sta <= 61):
            continue
        if primary_total_movement(p.get("breaking_balls") or []) < 5:
            continue
        n = blue(p)
        _, high = special_count_bounds(p["category"], p.get("player_class"))
        if (TRAIT in traits or n >= 5 or count(p) >= high
                or special_rivals(traits, TRAIT, groups, conflicts)):
            continue
        # Preserve the same total where possible. Older starters and high-
        # stamina holders are overrepresented; keep low-stamina younger holders.
        donors = []
        for q in players:
            if not eligible(q) or q["seed"] in used or TRAIT not in q["special_abilities"]:
                continue
            qs, qc, qt = values(q)
            if None in (qs, qc, qt):
                continue
            if not (q["age"] >= 35 or (31 <= q["age"] <= 34 and (qt >= 70 or qt <= 61))
                    or (27 <= q["age"] <= 30 and qt >= 70)):
                continue
            qn = blue(q)
            low, _ = special_count_bounds(q["category"], q.get("player_class"))
            if qn < 3 or count(q) <= low:
                continue
            if quality(q)-quality(p) >= .16*(qn-n-1)-.08:
                donors.append(q)
        rng = make_sub_rng(p["seed"], "team_starter_multi_v1")
        if donors:
            if rng.random() >= .92:
                continue
            q = max(donors, key=lambda q:(q["age"]>=35, val(q,"スタミナ")>=70,
                                          quality(q), blue(q), -q["seed"]))
            q["special_abilities"].remove(TRAIT)
            used.add(q["seed"])
            counters["transfer", str(q["age"])] += 1
        elif quality(p) <= .16*(n-2.4)+.075 and rng.random() < .36:
            counters["add", str(p["age"])] += 1
        else:
            continue
        traits.append(TRAIT)
