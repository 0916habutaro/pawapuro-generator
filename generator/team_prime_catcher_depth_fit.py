"""Support plausible second defensive options among domestic prime-age catchers."""
from collections import Counter
from .team_middle_catcher_blue_fit import eligible as domestic_catcher


def adjust(players, *, make_sub_rng, ability_numeric_value, ability, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    keys = ("肩力", "守備力", "捕球")
    candidates = []
    for p in players:
        if not (domestic_catcher(p) and 27 <= p["age"] <= 34):
            continue
        values = tuple(ability_numeric_value(p["abilities"], k) for k in keys)
        if None not in values:
            candidates.append((p, values))
    if len(candidates) < 2:
        return
    # Select one depth option by the two unaffected defensive abilities.
    # Do not pick by target catching value or force a roster ranking.
    candidates.sort(key=lambda pair: (-sum(pair[1][:2]), pair[0]["seed"]))
    p, (arm, field, catch) = candidates[1]
    if not ((p.get("npb_years") or 0) >= 4
            and p.get("player_class") in ("一軍主力級", "一軍控え級", "ベテラン型")
            and p.get("position_style") != "打撃型捕手"
            and arm >= 65 and field >= 48 and 36 <= catch <= 49):
        return
    if p.get("weakness_profile") in ("捕球", "捕球難", "守備難"):
        return
    rng = make_sub_rng(p["seed"], "team_prime_catcher_depth_v1")
    if rng.random() >= .85:
        return
    delta = rng.randint(4, 6) if field >= 55 else rng.randint(3, 5)
    p["abilities"]["捕球"] = ability(catch + delta)
    counters["catching", delta] += 1
