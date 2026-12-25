"""Blue-trait fit for domestic college-entry second basemen in years 4–6.

The pooled reference contains only ten cards, three of one power hitter.
Do not teach all college players that hitter's profile or increase the
already adequate high-school and seventh-year distributions.
"""
from collections import Counter

SALT = "team_blue_college_second_base_fit_v1"
TARGETS = {"かく乱", "守備職人", "ヘッドスライディング", "カット打ち", "バント○"}
PRESENCE = {"存在感", "投手存在感", "野手存在感"}


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, diagnostics=None):
    counts = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}

    def blue(name):
        return name in PRESENCE or (
            name in by_name and by_name[name].get("kind") not in ("red", "green", "gold")
            and is_countable_special(name))

    for p in players:
        years = p.get("npb_years")
        if (p.get("role") != "野手" or p.get("position") != "二塁手"
                or p.get("category") != "架空球団用" or p.get("roster_origin") != "domestic"
                or p.get("nationality") != "日本" or p.get("entry_route") != "大卒"
                or not isinstance(years, int) or not 4 <= years <= 6):
            continue
        counts["cards"] += 1
        traits = p["special_abilities"]
        n = sum(map(blue, traits))
        _, hi = special_count_bounds(p["category"], p.get("player_class"))
        # Preserve sparse players and the rare upper tail; this is not a cap.
        if n >= 6 or sum(map(is_countable_special, traits)) >= hi:
            continue
        def val(key):
            return ability_numeric_value(p["abilities"], key) or 0

        c, pw, run, fld, catch = (val(k) for k in ("ミート", "パワー", "走力", "守備力", "捕球"))
        weak = p.get("weakness_profile")
        options = [
            ("かく乱", 3.0 if run >= 80 and c >= 35 and weak != "低走力" else 0, .70),
            ("守備職人", 3.0 if fld >= 74 and catch >= 60 and weak not in ("低守備", "低捕球") else 0, .75),
            ("ヘッドスライディング", 2.0 if (run >= 73 or (run >= 65 and c >= 45 and pw <= 55)) and pw <= 63 and weak != "低走力" else 0, .55),
            ("カット打ち", 2.0 if c >= 49 and pw <= 63 and weak != "低ミート" else 0, .42),
            ("バント○", 2.0 if 40 <= c <= 59 and 65 <= run < 80 and pw <= 55 and "バント職人" not in traits else 0, .12),
        ]
        available = [(name, w) for name, w, chance in options
                     if w and name not in traits and blue(name)
                     and by_name[name].get("target_role") in ("野手", "共通")
                     and is_special_allowed_for_player(name, "野手", "二塁手", p.get("sub_positions"), None)
                     and not special_rivals(traits, name, groups, conflicts)
                     and make_sub_rng(p["seed"], SALT + ":" + name).random()
                     < chance * (1 if years == 4 else .75) * (1 if n <= 3 else .65)]
        if not available:
            continue
        # Avoid creating an additional dominant card when one second baseman
        # already has five or more blue traits.
        if n == 4 and any(q is not p and q.get("position") == "二塁手"
                          and sum(map(blue, q["special_abilities"])) >= 5 for q in players):
            continue
        rng = make_sub_rng(p["seed"], SALT)
        name = rng.choices([x[0] for x in available], weights=[x[1] for x in available])[0]
        traits.append(name)
        counts["+" + name] += 1
