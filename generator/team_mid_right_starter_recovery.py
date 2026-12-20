"""Narrow recovery calibration for Japanese right-handed starters."""
from .tenure_floor import is_counted

NAMESPACE = "team_mid_right_starter_recovery_v1"
PROMOTE_PROBABILITY = 0.55


def adjust(players, *, make_sub_rng, ability_numeric_value, probability=PROMOTE_PROBABILITY):
    """Move only a subset of recovery E cards to D; do not change other attributes."""
    for player in players:
        if (player.get("role") != "投手" or player.get("position") != "先発"
                or player.get("category") != "架空球団用"
                or not (player.get("batting_throwing") or "").startswith("右投")
                or not 8 <= (player.get("npb_years") or 0) <= 10
                or not is_counted(player)):
            continue
        abilities = player.get("abilities", {})
        ranks = abilities.get("ranked_specials", {})
        if ranks.get("回復") != "回復E":
            continue
        stamina = ability_numeric_value(abilities, "スタミナ")
        if stamina is None or not 50 <= stamina <= 64:
            continue
        if make_sub_rng(player["seed"], NAMESPACE).random() < probability:
            player["abilities"] = {
                **abilities, "ranked_specials": {**ranks, "回復": "回復D"},
            }
