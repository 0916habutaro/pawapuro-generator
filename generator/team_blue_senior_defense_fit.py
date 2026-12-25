"""Replace marginal veteran starter traits, without adding blue slots.

The 2024–25 and 2026 final cards suggest more fielding reactions and
pickoffs among 16+ year starters. Real pitcher fielding/catching is absent
from the reference export, so defensive aptitude is a conservative
eligibility check, not an estimated real-world threshold.
"""
SALT = "team_blue_senior_defense_fit_v1"
TARGETS = ("打球反応○", "牽制○")


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special,
           is_special_allowed_for_player, special_rivals, conflicts,
           aptitude_keys, diagnostics=None):
    by_name = {r["name"]: r for r in ability_rows}
    groups = {name: r.get("group") or name for name, r in by_name.items()}

    def blue(name):
        return (name in by_name and by_name[name].get("kind") not in ("red", "green", "gold")
                and is_countable_special(name))

    for p in players:
        years = p.get("npb_years")
        if (p.get("role") != "投手" or p.get("position") != "先発"
                or p.get("roster_origin") != "domestic" or p.get("nationality") != "日本"
                or p.get("category") != "架空球団用" or not isinstance(years, int)
                or years < 16):
            continue
        names = p["special_abilities"]
        if sum(map(blue, names)) < 2:
            continue
        val = lambda k: ability_numeric_value(p["abilities"], k) or 0
        speed, ct, sta, field, catch = (val(k) for k in
            ("球速", "コントロール", "スタミナ", "守備力", "捕球"))
        # Preserve good command specialists and high-end endurance cards.
        donors = [n for n, ok in (
            ("尻上がり", sta <= 60),
            ("回またぎ○", sta <= 60 and p.get("reliever_aptitude") != "◎"),
            ("力配分", sta <= 59),
            ("内角攻め", ct <= 72),
        ) if ok and n in names and blue(n)]
        if not donors:
            continue
        right = str(p.get("batting_throwing", "")).startswith("右")
        opts = []
        if (field >= 45 and catch >= 42 and ct >= 60 and 137 <= speed <= 152
                and p.get("weakness_profile") not in ("低制球", "低守備")):
            opts.append(("打球反応○", .78))
        if ct >= 64 and 133 <= speed <= 152 and sta <= 64:
            opts.append(("牽制○", .85 if right else .35))
        for dest, chance in opts:
            if dest in names or not blue(dest):
                continue
            if not is_special_allowed_for_player(dest, "投手", "先発",
                    p.get("sub_positions"), {k:p.get(k) for k in aptitude_keys}):
                continue
            if make_sub_rng(p["seed"], SALT + ":" + dest).random() >= chance:
                continue
            donor = donors[0]
            rest = [n for n in names if n != donor]
            if special_rivals(rest, dest, groups, conflicts):
                continue
            lo, hi = special_count_bounds(p["category"], p.get("player_class"))
            total = sum(map(is_countable_special, names))
            # A one-for-one countable exchange leaves all count bounds and
            # existing high-blue player concentrations unchanged.
            if sum(map(is_countable_special, rest + [dest])) != total:
                continue
            names[names.index(donor)] = dest
            if diagnostics is not None:
                diagnostics[(donor, dest)] += 1
            break
