"""Fit team-v1 stamina tails by registered role, domestic tenure and age.

Use an independent player RNG; do not change role, other abilities, specials,
repertoire, selection or jersey assignment. Real observed extremes are guides,
not universal per-age bounds.
"""

NAMESPACE = "team_role_stamina_fit_v1"


def starter_value(value, age, years, weak, rng):
    """Narrow young/old tails and the middle-tenure shortfall."""
    if 1 <= years <= 3:
        # In recent cards no first-to-third-year starter has stamina >=70.
        # Keep rare exceptions, without broadly lowering older college rookies.
        if value >= 70 and (rng.random() < 0.88 or value >= 80):
            value = rng.randint(65, 69)
        if 19 <= age <= 21 and value >= 40:
            # Compress the high side more than the low side.
            amount = ({19:7, 20:6, 21:5} if value >= 50 else {19:4, 20:3, 21:1})[age]
            if rng.random() < 0.88:
                value = max(36, value - amount)
        return value

    if years >= 16 or age >= 36:
        # Decline the extreme upper tail rather than imposing a blanket cap.
        if value >= 70 and (rng.random() < (0.85 if years >= 16 else 0.66) or value >= 80):
            return rng.randint(63, 69)
        if 62 <= value < 70 and rng.random() < (0.40 if years >= 16 else 0.62):
            return value - rng.randint(2, 4)
        if years < 16 and age >= 36 and 55 <= value < 62 and rng.random() < 0.48:
            return value - rng.randint(1, 3)
        return value

    if weak:
        return value
    if years in (6, 9, 10):
        if value <= 62:
            return min(69, value + rng.randint(3, 6)) if rng.random() < 0.82 else value
        if 63 <= value <= 69 and rng.random() < (0.73 if years == 6 else 0.60):
            return min(75, value + rng.randint(4, 6))
        return value
    if years in (4, 5):
        if value <= 63 and rng.random() < (0.60 if years == 5 else 0.38):
            return value + rng.randint(2, 4)
        if 64 <= value <= 69 and rng.random() < (0.50 if years == 5 else 0.25):
            return value + rng.randint(3, 5)
        return value
    if 11 <= years <= 15 and value < 60 and rng.random() < 0.74:
        return min(62, value + rng.randint(3, 5))
    if 11 <= years <= 15 and 32 <= age <= 34 and 60 <= value <= 64 and rng.random() < 0.56:
        return value + rng.randint(2, 3)
    return value


def middle_value(value, age, foreign, weak, long_relief, rng):
    if foreign:
        if 30 <= age <= 32 and not long_relief:
            if value >= 49 and rng.random() < 0.85:
                return max(44, value - rng.randint(3, 5))
            if 46 <= value <= 48 and rng.random() < 0.40:
                return value - rng.randint(1, 2)
        return value
    if 23 <= age <= 24 and value >= 40 and rng.random() < 0.82:
        return max(36, value - rng.randint(2, 4))
    if 32 <= age <= 34 and not weak and value <= 53 and rng.random() < 0.82:
        return min(56, value + rng.randint(2, 4))
    return value


def closer_value(value, foreign, weak, long_relief, rng):
    if foreign:
        # Only nine actual closer cards. A soft 40s-centred fit, not a cap at 47.
        if value >= 50 and not long_relief and rng.random() < 0.82:
            return max(44, value - rng.randint(4, 7))
        if 47 <= value <= 49 and rng.random() < 0.60:
            return value - rng.randint(1, 3)
        if value < 41 and not weak and rng.random() < 0.55:
            return rng.randint(41, 43)
        return value
    if value < 35:
        # Below the recent observed floor; preserve a low-stamina archetype.
        return rng.randint(35, 38) if weak else rng.randint(39, 42)
    if 35 <= value <= 39 and not weak and rng.random() < 0.88:
        return rng.randint(40, 44)
    if 40 <= value <= 44 and not weak and rng.random() < 0.52:
        return value + rng.randint(2, 4)
    if 50 <= value <= 56 and not long_relief and rng.random() < 0.48:
        return max(47, value - rng.randint(2, 4))
    return value


def adjust(players, *, make_sub_rng, ability, ability_numeric_value):
    for p in players:
        if p.get("role") != "投手" or p.get("sub_positions"):
            continue
        foreign = p.get("roster_origin") == "foreign_import"
        domestic = p.get("roster_origin") == "domestic" and p.get("category") == "架空球団用"
        if not (foreign or domestic):
            continue
        if not p.get("age") or p.get("position") not in ("先発", "中継ぎ", "抑え"):
            continue
        ab = p["abilities"]
        value = ability_numeric_value(ab, "スタミナ")
        if value is None:
            continue
        value = int(value)
        age = int(p["age"])
        years = int(p.get("npb_years") or 0)
        weak = p.get("weakness_profile") == "スタミナ不足"
        long_relief = p.get("archetype") == "スタミナ" or p.get("position_style") == "ロングリリーフ型"
        rng = make_sub_rng(p["seed"], NAMESPACE)
        position = p["position"]
        if position == "先発" and domestic and years:
            new = starter_value(value, age, years, weak, rng)
        elif position == "中継ぎ":
            new = middle_value(value, age, foreign, weak, long_relief, rng)
        elif position == "抑え":
            new = closer_value(value, foreign, weak, long_relief, rng)
        else:
            continue
        if new != value:
            p["abilities"] = {**ab, "スタミナ": ability(new)}
