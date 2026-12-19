"""Restrained double-play correction for long-tenure domestic right-handed hitters."""
from .tenure_floor import is_counted

NAME = "併殺"
CONFLICTS = frozenset({"積極走塁", "積極盗塁", "走塁○", "走塁〇", "盗塁○", "盗塁〇"})
NAMESPACE = "team_veteran_double_play_v1"


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special):
    """Supplement only slow-to-average right bats; do not replace existing traits."""
    reds = {r["name"] for r in ability_rows if r.get("kind") == "red"}
    if NAME not in reds:
        return
    for p in players:
        if (p.get("role") != "野手" or p.get("category") != "架空球団用"
                or not is_counted(p) or (p.get("npb_years") or 0) < 16
                or not str(p.get("batting_throwing", "")).endswith("右打")):
            continue
        speed = ability_numeric_value(p["abilities"], "走力")
        if speed is None or not 1 <= speed < 70:
            continue
        specials = p["special_abilities"]
        if NAME in specials or CONFLICTS.intersection(specials) or len(reds.intersection(specials)) >= 2:
            continue
        _, high = special_count_bounds(p["category"], p.get("player_class"))
        if sum(is_countable_special(name) for name in specials) >= high:
            continue
        chance = 0.78 if speed < 50 else 0.48 if speed < 60 else 0.28
        if make_sub_rng(p["seed"], NAMESPACE).random() < chance:
            p["special_abilities"] = [*specials, NAME]
