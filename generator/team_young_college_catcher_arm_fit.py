"""Soften the unusually extreme arm tail of early-career college catchers."""
from collections import Counter
from .team_middle_catcher_blue_fit import eligible as domestic_catcher


def adjust(players, *, make_sub_rng, ability_numeric_value, ability, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    for p in players:
        if not (domestic_catcher(p) and 1 <= (p.get("npb_years") or 0) <= 3
                and p.get("entry_route") == "大卒"):
            continue
        arm = ability_numeric_value(p["abilities"], "肩力")
        if arm is None or arm < 85:
            continue
        strong = p.get("archetype") == "強肩"
        star = p.get("player_class") == "スター級"
        rng = make_sub_rng(p["seed"], "team_young_college_catcher_arm_v1")
        # The exact 100 pileup is an artificial extreme, even for a strong
        # arm type. Retain a clearly strong arm rather than forcing the
        # small real sample's maximum onto every card.
        if arm >= 95:
            lo, hi = (8, 12) if strong or star else (9, 13)
        elif arm >= 90:
            if rng.random() >= (.8 if strong or star else .95):
                continue
            lo, hi = (3, 6) if strong or star else (4, 7)
        else:
            if strong or star or rng.random() >= .75:
                continue
            lo, hi = 2, 4
        new = max(81, arm - rng.randint(lo, hi))
        # Do not cross the existing >=80 throwing-rank bonus boundary.
        # Retain all ranks/specials and the strong-arm archetype.
        p["abilities"]["肩力"] = ability(new)
        counters["arm", arm - new] += 1
