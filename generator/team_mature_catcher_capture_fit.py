"""Fit catching of experienced domestic catchers without changing fielding."""
from collections import Counter
from generator.team_middle_catcher_blue_fit import eligible as domestic_catcher


def adjust(players, *, make_sub_rng, ability_numeric_value, ability, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    keys = ("ミート", "パワー", "肩力", "守備力", "捕球")
    def values(p):
        return tuple(ability_numeric_value(p["abilities"], k) for k in keys)
    pool = [p for p in players if domestic_catcher(p) and None not in values(p)]
    def score(p):
        return sum(values(p)[:4])
    scores = [score(p) for p in pool]
    for p in pool:
        if not (31 <= p["age"] <= 34 and (p.get("npb_years") or 0) >= 13
                and p.get("entry_route") == "高卒" and p.get("player_class") != "二軍級"):
            continue
        _, _, arm, field, catch = values(p)
        if not (field >= 50 and 40 <= catch <= 59 and arm >= 60):
            continue
        rank = 1 + sum(s > score(p) for s in scores)
        top2 = rank <= 2
        style = p.get("position_style")
        defensive = (field >= 60 and arm >= 63
                     and (style != "打撃型捕手" or top2))
        if not (top2 or defensive):
            continue
        if catch < 45 and not (top2 and field >= 60 and arm >= 65):
            continue
        if catch >= 50 and not (top2 or field >= 65):
            continue
        rng = make_sub_rng(p["seed"], "team_mature_catcher_capture_v1")
        if rng.random() >= (.9 if top2 else .75):
            continue
        # No target threshold: use a small variable increase and preserve the weak
        # and high tails, as well as every other ability and ranked special.
        increase = rng.randint(4, 7) if field >= 55 else rng.randint(3, 5)
        p["abilities"]["捕球"] = ability(catch + increase)
        counters["catching", increase] += 1
