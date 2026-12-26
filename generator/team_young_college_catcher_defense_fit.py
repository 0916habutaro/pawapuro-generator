"""Moderate extreme fielding values of early-career college catchers."""
from collections import Counter
from .team_middle_catcher_blue_fit import eligible as domestic_catcher


def adjust(players, *, make_sub_rng, ability_numeric_value, ability, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    for p in players:
        if not (domestic_catcher(p) and 1 <= (p.get("npb_years") or 0) <= 3
                and p.get("entry_route") == "大卒"
                and p.get("player_class") != "スター級"):
            continue
        field = ability_numeric_value(p["abilities"], "守備力")
        if field is None or field < 60:
            continue
        traits = p.get("special_abilities", [])
        defensive = p.get("archetype") == "守備" or p.get("position_style") == "守備型捕手"
        specialist = "守備職人" in traits
        rng = make_sub_rng(p["seed"], "team_young_college_catcher_defense_v1")
        if rng.random() >= (.95 if field >= 70 else .85):
            continue
        # In the small real sample there are no values above 53. Do not
        # impose this as a cap; keep defensive prospects and the middle
        # distribution, and attenuate only the exceptional upper tail.
        if field >= 75:
            lo, hi = (7, 10) if defensive or specialist else (9, 12)
        elif field >= 70:
            lo, hi = (5, 8) if defensive or specialist else (7, 10)
        elif field >= 65:
            lo, hi = (4, 6) if defensive or specialist else (5, 8)
        else:
            lo, hi = (3, 5) if defensive or specialist else (4, 6)
        # Retain the association of the fielding specialist with strong
        # fielding and leave catcher/throwing grades and catcher ability intact.
        new = max(60 if specialist else 54, field - rng.randint(lo, hi))
        if new >= field:
            continue
        p["abilities"]["守備力"] = ability(new)
        counters["fielding", field - new] += 1
