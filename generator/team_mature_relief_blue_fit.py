"""31〜34歳救援の通常青特を、球速・制球・変化球に合う選手へ寄せる。"""
from collections import Counter
from generator.team_relief_nobi_fit import domestic_relief

TARGETS = ("球持ち○", "奪三振")


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, primary_total_movement, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}
    blues = {n for n, r in by_name.items() if r.get("kind") == "blue" and is_countable_special(n)}
    blues.update(("存在感", "投手存在感"))

    def values(p):
        return tuple(ability_numeric_value(p["abilities"], k) for k in
                     ("球速", "コントロール", "スタミナ"))

    def move(p):
        return primary_total_movement(p.get("breaking_balls") or [])

    def hand(p):
        return (p.get("batting_throwing") or "")[:2]

    def nblue(p):
        return len(blues.intersection(p["special_abilities"]))

    def count(p):
        return sum(map(is_countable_special, p["special_abilities"]))

    def marginal(p, name):
        s, c, t = values(p)
        sp = set(p["special_abilities"])
        if p["position"] == "抑え" or p.get("player_class") == "スター級":
            return False
        if name == "球持ち○":
            return ((t <= 45 or (s >= 150 and c >= 55)) and nblue(p) >= 4
                    and not {"リリース○", "緩急○"} <= sp
                    and not (p.get("archetype") == "制球" and c >= 70 and t >= 46))
        if name == "奪三振":
            # Protect high velocity, strong breaking-ball and fastball types.
            return (s <= 156 and ((45 <= c <= 54 and 7 <= move(p) <= 8)
                                          or (s <= 149 and move(p) == 4))
                    and p.get("archetype") != "速球"
                    and not {"キレ○", "球速安定"} <= sp
                    and not (s >= 154 and {"キレ○", "球速安定"} & sp)
                    and nblue(p) >= 3)
        return False

    def suitable(p, name):
        s, c, t = values(p)
        a = p["age"]
        if name == "球持ち○":
            return (18 <= a <= 22 and 145 <= s <= 153 and 43 <= c <= 54
                    and 43 <= t <= 60 and move(p) >= 4)
        if name == "奪三振":
            return (18 <= a <= 22 and s >= 153 and move(p) >= 5
                    and (s >= 157 or p.get("archetype") in ("速球", "変化球")
                         or {"キレ○", "球速安定"} & set(p["special_abilities"])))
        return False

    pool = [p for p in players if domestic_relief(p) and None not in values(p)
            and hand(p) in ("右投", "左投")]
    used = set()
    for q in sorted(pool, key=lambda p: (-nblue(p), p["seed"])):
        if not 31 <= q["age"] <= 34 or q["seed"] in used:
            continue
        low, _ = special_count_bounds(q["category"], q.get("player_class"))
        if count(q) <= low:
            continue
        for name in TARGETS:
            if (name not in q["special_abilities"] or name not in blues or name not in by_name
                    or by_name[name].get("target_role") not in ("投手", "共通") or not marginal(q, name)):
                continue
            if make_sub_rng(q["seed"], "team_mature_relief_blue_v1:" + name).random() >= .80:
                continue
            qs, qc, _ = values(q)
            eligible = []
            for p in pool:
                if p["seed"] in used or p is q or hand(p) != hand(q) or not suitable(p, name):
                    continue
                _, high = special_count_bounds(p["category"], p.get("player_class"))
                if (name in p["special_abilities"] or nblue(p) >= 4 or count(p) >= high
                        or not is_special_allowed_for_player(name, p["role"], p["position"], p.get("sub_positions"),
                                                            {k:p.get(k) for k in aptitude_keys})
                        or special_rivals(p["special_abilities"], name, groups, conflicts)):
                    continue
                s, c, _ = values(p)
                if abs(s-qs) > 9 or abs(c-qc) > 20:
                    continue
                eligible.append(p)
            if eligible:
                p = min(eligible, key=lambda p: (abs(values(p)[0]-qs), abs(values(p)[1]-qc), nblue(p), p["seed"]))
                q["special_abilities"].remove(name)
                p["special_abilities"].append(name)
                used.update((q["seed"], p["seed"]))
                counters["transfer", name] += 1
                break
            # If transfer is impossible, limit direct reductions to well-stocked
            # profiles. Do not erase the trait from the age group or force a quota.
            if nblue(q) >= 4 and make_sub_rng(q["seed"], "team_mature_relief_blue_trim_v1:" + name).random() < .68:
                q["special_abilities"].remove(name)
                used.add(q["seed"])
                counters["trim", name] += 1
                break
