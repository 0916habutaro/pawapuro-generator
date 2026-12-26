"""Reduce only the unusually high catching tail of young college catchers."""
from collections import Counter
from .team_middle_catcher_blue_fit import eligible as domestic_catcher


def adjust(players, *, make_sub_rng, ability_numeric_value, ability, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    for p in players:
        if not (domestic_catcher(p) and 1 <= (p.get("npb_years") or 0) <= 3
                and p.get("entry_route") == "大卒"
                and p.get("player_class") != "スター級"):
            continue
        c, power, arm, field, catch = (
            ability_numeric_value(p["abilities"], k) for k in
            ("ミート", "パワー", "肩力", "守備力", "捕球"))
        if None in (c, power, arm, field, catch):
            continue
        score = c + power + arm + field + catch
        # Keep ordinary/low skills and stronger-than-average prospects. Only
        # the outlying upper tail is under investigation, not the whole class.
        if not (field >= 45 and catch >= 55
                and ((catch >= 65 and score >= 250) or
                     (catch >= 60 and score >= 265) or
                     (score >= 280 and catch >= field - 3))):
            continue
        rng = make_sub_rng(p["seed"], "team_young_college_catcher_capture_v1")
        if rng.random() >= (.9 if catch >= 65 else .70):
            continue
        defensive = (p.get("position_style") == "守備型捕手"
                     or "守備職人" in p.get("special_abilities", []))
        if catch >= 75:
            lo, hi = (7, 10) if defensive else (9, 12)
        elif catch >= 65:
            lo, hi = (5, 7) if defensive else (6, 9)
        elif catch >= 60:
            lo, hi = (3, 5) if defensive else (4, 7)
        else:
            lo, hi = (2, 4) if defensive else (3, 5)
        decrease = rng.randint(lo, hi)
        p["abilities"]["捕球"] = ability(catch - decrease)
        counters["catching", decrease] += 1
