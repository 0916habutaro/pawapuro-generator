"""Team-v1 domestic starter stamina refinement by entry route and NPB tenure.

Only stamina changes; entry route, age, tenure, pitcher role and roster stay fixed.
The three recent editions are guide distributions, not headcount quotas.
"""

NAMESPACE = "team_starter_route_stamina_fit_v1"
ROUTES = ("高卒", "大卒", "社会人")


def young_value(value, route, weak, rng, hand="右"):
    if route not in ("大卒", "社会人"):
        return value
    # No 39-or-lower cards in the audited college/social rookie cohorts.
    # A low-stamina weakness stays near the floor, rather than being erased.
    if value < 41:
        return rng.randint(41, 44) if weak or (route == "社会人" and hand == "左") else rng.randint(44, 48)
    if route == "社会人" and hand == "左":
        # Left-handed social-industry rookies already have too many 60s.
        # Lift only the floor and gently move the high side toward the 50s.
        if 60 <= value <= 69 and rng.random() < 0.68:
            return rng.randint(54, 59)
        if not weak and 45 <= value <= 49 and rng.random() < 0.36:
            return min(54, value + rng.randint(3, 5))
        return value
    if weak:
        return value
    if 41 <= value <= 49 and rng.random() < (0.82 if route == "大卒" else 0.74):
        return min(55, value + rng.randint(5, 8))
    if 50 <= value <= 52 and rng.random() < (0.38 if route == "大卒" else 0.25):
        return value + rng.randint(1, 3)
    return value


def middle_value(value, route, weak, stamina_type, rng, hand="右"):
    if route == "大卒":
        if weak:
            return value
        if value < 45 and rng.random() < 0.90:
            return rng.randint(46, 50)
        if 45 <= value <= 49 and rng.random() < 0.80:
            return value + rng.randint(5, 8)
        if 50 <= value <= 54 and rng.random() < 0.62:
            return value + rng.randint(3, 5)
        if 55 <= value <= 59 and rng.random() < 0.55:
            return value + rng.randint(3, 5)
        if 60 <= value <= 63 and rng.random() < 0.55:
            return value + rng.randint(2, 4)
        if 64 <= value <= 69 and rng.random() < 0.80:
            return value + rng.randint(5, 7)
    elif route == "社会人":
        # The card cohort here is small: contract the high tail without making
        # a universal cap or eliminating naturally strong stamina specialists.
        if value >= 80 and rng.random() < (0.60 if stamina_type else 0.88):
            return rng.randint(68, 74)
        if 70 <= value < 80 and rng.random() < (0.42 if stamina_type else 0.78):
            return rng.randint(63, 68)
        if 65 <= value < 70 and rng.random() < (0.25 if stamina_type else 0.62):
            return rng.randint(58, 62)
        if 60 <= value < 65 and rng.random() < 0.68:
            return rng.randint(55, 59)
    elif route == "高卒":
        # The excess at ages corresponding to HS years 4–7 is concentrated
        # on left starters; don't broadly lower the already close right mean.
        if hand == "左":
            if 50 <= value <= 53 and rng.random() < 0.68:
                return rng.randint(46, 49)
            if 54 <= value <= 59 and rng.random() < 0.45:
                return value - rng.randint(2, 4)
            if 60 <= value <= 69 and rng.random() < 0.88:
                return rng.randint(53, 58)
        else:
            if 50 <= value <= 53 and rng.random() < 0.20:
                return rng.randint(48, 49)
            if 60 <= value <= 64 and rng.random() < 0.40:
                return rng.randint(55, 59)
            if 65 <= value <= 69 and not stamina_type and rng.random() < 0.15:
                return rng.randint(58, 62)
    return value


def adjust(players, *, make_sub_rng, ability, ability_numeric_value):
    for p in players:
        if (p.get("role") != "投手" or p.get("position") != "先発"
                or p.get("roster_origin") != "domestic" or p.get("category") != "架空球団用"
                or p.get("sub_positions") or p.get("entry_route") not in ROUTES):
            continue
        years = p.get("npb_years") or 0
        if not 1 <= years <= 7:
            continue
        route = p["entry_route"]
        old = ability_numeric_value(p["abilities"], "スタミナ")
        if old is None:
            continue
        old = int(old)
        weak = p.get("weakness_profile") == "スタミナ不足"
        stamina_type = p.get("archetype") == "スタミナ"
        rng = make_sub_rng(p["seed"], NAMESPACE)
        hand = "左" if str(p.get("batting_throwing", "")).startswith("左") else "右"
        new = (young_value(old, route, weak, rng, hand) if years <= 3
               else middle_value(old, route, weak, stamina_type, rng, hand))
        if new != old:
            p["abilities"] = {**p["abilities"], "スタミナ": ability(new)}
