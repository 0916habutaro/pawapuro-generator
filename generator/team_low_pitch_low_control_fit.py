"""Reduce atypical Low Pitch grants to low-control team starters."""
from .team_low_pitch_command_fit import LOW_PITCH
from .tenure_floor import is_counted

CONTROL_KEY = "コントロール"
RNG_NAMESPACE = "team_low_pitch_low_control_v1"


def remove_chance(control):
    if control is None or control >= 50:
        return 0.0
    return 0.60 if control < 45 else 0.35


def adjust(players, *, ability_numeric_value, team_pitcher_role, special_count_bounds, is_countable_special, make_sub_rng):
    """Thin only this trait after roster finalization and the existing team swap."""
    for player in players:
        if (player.get("role") != "投手" or player.get("category") != "架空球団用"
                or player.get("position") != "先発" or not is_counted(player) or not player.get("npb_years")
                or team_pitcher_role(player) != "先発"):
            continue
        specials = player.get("special_abilities", ())
        if LOW_PITCH not in specials:
            continue
        chance = remove_chance(ability_numeric_value(player["abilities"], CONTROL_KEY))
        if not chance:
            continue
        floor, _ = special_count_bounds("架空球団用", player.get("player_class"))
        retained = [name for name in specials if name != LOW_PITCH]
        if sum(is_countable_special(name) for name in retained) < floor:
            continue
        if make_sub_rng(player["seed"], RNG_NAMESPACE).random() < chance:
            player["special_abilities"] = retained
