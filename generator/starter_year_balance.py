"""Rebalance established team pitching slots, keeping relief headcounts guarded."""
from collections import Counter

from .highschool_shortstop import same_low_number_band
from .tenure_floor import TEAM_TENURE_MINIMUMS, is_counted


def options(players, valid_routes):
    """Candidate plans with slot, assigned age, NPB years and entry route."""
    domestic = [p for p in players if is_counted(p)]
    ps = [p for p in domestic if p["role"] == "投手"]
    counts = Counter(p["npb_years"] for p in domestic)
    right = [p for p in ps if p["batting_throwing"].startswith("右投")]
    left = [p for p in ps if p["batting_throwing"].startswith("左投")]

    def years(p, lo, hi):
        return lo <= p["npb_years"] <= hi

    mid = [p for p in right if p["position"] == "先発" and years(p, 4, 7)]
    if len(mid) < 4 or sum(p["position"] == "先発" and years(p, 1, 3) for p in right) >= 4:
        return [], []
    starters = [p for p in mid if p["entry_route"] == "大卒" and p["age"] <= 29]

    def initial(p):
        return p["age"], p["npb_years"], p["entry_route"]

    def legal(slot, career):
        age, year, route = career
        return route in dict(valid_routes(age, year, slot["player_class"]))

    def pairs(younger):
        for starter in starters:
            old = initial(starter)
            for reliever in younger:
                young = initial(reliever)
                if (starter["player_class"] == reliever["player_class"]
                        and same_low_number_band(starter, reliever)
                        and legal(starter, young) and legal(reliever, old)):
                    yield [(starter, *young), (reliever, *old)]

    left_young = [p for p in left if p["position"] != "先発" and years(p, 1, 3)]
    left_middle = sum(p["position"] != "先発" and years(p, 4, 7) for p in left)
    # Use only surplus young left relief, leaving at least one on the club.
    left_plans = list(pairs([p for p in left_young if p["position"] == "中継ぎ" and p["age"] <= 29])
                      ) if len(left_young) >= 2 and left_middle < 2 else []

    young_hs = [p for p in right if p["position"] == "中継ぎ" and years(p, 1, 3) and p["entry_route"] == "高卒"]
    if sum(p["position"] != "先発" and years(p, 1, 3) and p["entry_route"] == "社会人" for p in right) >= 2:
        return left_plans, []
    # A righty pair is only allowed with a same-age replacement. That keeps
    # righty relief counts in both 1–3 and 4–7 unchanged.
    replacements = [
        ((p, p["age"], year, "社会人"), weight)
        for p in right
        if (p["position"] == "中継ぎ" and p["entry_route"] == "高卒"
            and years(p, 6, 7) and p["age"] in (24, 25)
            and counts[p["npb_years"]] > TEAM_TENURE_MINIMUMS[p["npb_years"] - 1])
        for year in (1, 2)
        if counts[year] < 8
        for route, weight in valid_routes(p["age"], year, p["player_class"])
        if route == "社会人" and weight > 0
    ]
    if not replacements:
        return left_plans, []
    return left_plans, [(pair + [extra], weight) for pair in pairs(young_hs) for extra, weight in replacements]
