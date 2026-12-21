"""Fit かく乱 to final running speed, after the domestic roster is selected."""
from .tenure_floor import is_counted

NAME = "かく乱"
MIN_SPEED = 60
FULL_WEIGHT_SPEED = 70
MID_BAND_REMOVE_SHARE = 0.50
RNG_NAMESPACE = "team_disruption_speed_v1"


def adjust(players, *, ability_numeric_value, special_count_bounds, is_countable_special, make_sub_rng):
    """Adjust only かく乱, without spending the roster's random draws."""
    for player in players:
        if (player.get("role") != "野手" or player.get("category") != "架空球団用"
                or not is_counted(player) or not player.get("npb_years")):
            continue
        specials = player.get("special_abilities", ())
        if NAME not in specials:
            continue
        speed = ability_numeric_value(player["abilities"], "走力")
        if speed is None or speed >= FULL_WEIGHT_SPEED:
            continue
        retained = [name for name in specials if name != NAME]
        if speed < MIN_SPEED:
            # The hard speed floor takes priority, as with Average Hitter.
            player["special_abilities"] = retained
            continue
        minimum, _ = special_count_bounds("架空球団用", player.get("player_class"))
        if sum(is_countable_special(name) for name in retained) < minimum:
            continue
        if make_sub_rng(player["seed"], RNG_NAMESPACE).random() < MID_BAND_REMOVE_SHARE:
            player["special_abilities"] = retained
