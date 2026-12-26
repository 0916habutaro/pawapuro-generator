"""国内31〜34歳捕手のバント○を守備型の選手像へ寄せる。"""
from collections import Counter
from generator.team_middle_catcher_blue_fit import eligible


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}
    name = "バント○"
    for p in players:
        if not eligible(p) or not 31 <= p["age"] <= 34 or (p.get("npb_years") or 0) < 7:
            continue
        traits = p["special_abilities"]
        if name in traits or "バント職人" in traits:
            continue
        c, pw, arm, fld, catch = (ability_numeric_value(p["abilities"], k) for k in
                                  ("ミート", "パワー", "肩力", "守備力", "捕球"))
        if None in (c, pw, arm, fld, catch):
            continue
        if not (18 <= c <= 52 and 35 <= pw <= 65 and arm >= 55 and fld >= 49 and catch >= 42):
            continue
        if p.get("player_class") == "スター級" or any(n in traits for n in
                    ("アベレージヒッター", "パワーヒッター", "広角打法", "存在感", "野手存在感")):
            continue
        nblue = sum(n in by_name and by_name[n].get("kind") == "blue"
                    and is_countable_special(n) for n in traits)
        if nblue == 0:
            continue
        if not is_special_allowed_for_player(name, p["role"], p["position"], p.get("sub_positions"), None):
            continue
        rng = make_sub_rng(p["seed"], "team_mature_catcher_bunt_v1")
        # Preserve specialty hitters: only exchange a weakly supported pull or
        # multi-HR trait, never remove a defensive trait or an adequate hitter's skill.
        removable = [n for n, limit in (("プルヒッター", 57), ("マルチ弾", 49))
                     if n in traits and pw <= limit and c <= 43]
        if removable and nblue >= 2 and rng.random() < .85:
            old = removable[0]
            remaining = [n for n in traits if n != old]
            if not special_rivals(remaining, name, groups, conflicts):
                traits[traits.index(old)] = name
                counters["replace", old] += 1
                continue
        # Low-count receivers only; do not inflate the high-blue tail.
        _, high = special_count_bounds(p["category"], p.get("player_class"))
        if nblue > 2 or sum(map(is_countable_special, traits)) >= high:
            continue
        if special_rivals(traits, name, groups, conflicts):
            continue
        if rng.random() < (.78 if c <= 43 and (fld >= 55 or arm >= 72) else .42):
            traits.append(name)
            counters["add", name] += 1
