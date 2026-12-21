"""Reduce atypical low-power Line Drive profiles without imposing a hard floor."""
from .tenure_floor import is_counted

NAME = "ラインドライブ"
POWER_THRESHOLD = 50
REMOVE_PROBABILITY = 0.60
RNG_NAMESPACE = "team_line_drive_low_power_v1"


def adjust(players, *, ability_numeric_value, special_count_bounds, is_countable_special, make_sub_rng):
    """Remove the trait only when the final roster card has room above its skill minimum."""
    for p in players:
        if (p.get("role") != "野手" or p.get("category") != "架空球団用"
                or not is_counted(p) or not p.get("npb_years")):
            continue
        specials = p.get("special_abilities", ())
        if NAME not in specials:
            continue
        power = ability_numeric_value(p["abilities"], "パワー")
        if power is None or power >= POWER_THRESHOLD:
            continue
        floor, _ = special_count_bounds("架空球団用", p.get("player_class"))
        retained = [name for name in specials if name != NAME]
        if sum(is_countable_special(name) for name in retained) < floor:
            continue
        if make_sub_rng(p["seed"], RNG_NAMESPACE).random() < REMOVE_PROBABILITY:
            p["special_abilities"] = retained
