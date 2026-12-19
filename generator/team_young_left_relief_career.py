"""Fill thin 4–7-year left bullpens without rerolling pitch performance."""
from collections import Counter

from .tenure_floor import TEAM_TENURE_MINIMUMS, is_counted, tenure_cap

NAMESPACE = "team_young_left_relief_career_v1"
MAIN_ROUTES = frozenset(("高卒", "大卒", "社会人"))
# The receiving group already has too many high-school entrants.
RECEIVING_ROUTES = frozenset(("大卒", "社会人"))


def options(players, routes_for):
    """Find legal same-age debut paths without crossing the existing tenure limits."""
    domestic = [p for p in players if is_counted(p)]
    left = [p for p in domestic if p["role"] == "投手" and p["batting_throwing"].startswith("左投")
            and p["position"] in ("中継ぎ", "抑え")]
    young = [p for p in left if 1 <= p["npb_years"] <= 3]
    if len(young) < 2 or sum(4 <= p["npb_years"] <= 7 for p in left) > 1:
        return [], len(young)
    counts = Counter(p["npb_years"] for p in domestic)
    plans = []
    for p in young:
        old = p["npb_years"]
        route = p["entry_route"]
        if (p["position"] != "中継ぎ" or old > 2 or route not in MAIN_ROUTES
                or counts[old] <= TEAM_TENURE_MINIMUMS[old - 1]):
            continue
        for year in range(4, 8):
            if counts[year] >= tenure_cap(year):
                continue
            for new_route, w in routes_for(p["age"], year, p["player_class"]):
                if w > 0 and new_route in RECEIVING_ROUTES:
                    weight = w * (1.4 if new_route == "大卒" else 1.0) * (2.5 if new_route == route else 1.0) / (year - old)
                    plans.append(((p, year, new_route), weight))
    return plans, len(young)


def adjust(players, team_seed, *, make_sub_rng, routes_for, roster_context, link_birthday):
    """Reassign at most one left middle reliever's career, not his role or abilities."""
    plans, young = options(players, routes_for)
    if not plans:
        return False
    rng = make_sub_rng(team_seed, NAMESPACE)
    if rng.random() >= (0.88 if young == 2 else 0.70):
        return False
    idx = rng.choices(range(len(plans)), weights=[w for _, w in plans])[0]
    (p, year, route), _ = plans[idx]
    career = {"entry_route": route, "pro_entry_age": p["age"] - year + 1, "pro_years": year}
    p.update(career, **roster_context(career))
    link_birthday(p)
    return True
