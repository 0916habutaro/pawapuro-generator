"""Fit left-handed team pitcher forms without changing the players or their roles."""

from .team_underhand_form_fit import FORM_FIELDS
from .tenure_floor import is_counted

OVERHAND = "オーバースロー"
THREE_QUARTER = "スリークォーター"
# Recent real cards have about 70% three-quarter in both roles.
# Stay below that target; older releases have about 63%.
SHIFT_RATE = {"先発": 0.20, "中継ぎ": 0.28, "抑え": 0.28}


def adjust(players, *, team_pitcher_role, make_sub_rng, draw_three_quarter):
    for player in players:
        if (player.get("role") != "投手" or player.get("category") != "架空球団用"
                or not player.get("batting_throwing", "").startswith("左")
                or player.get(FORM_FIELDS[0]) != OVERHAND or player.get("sub_positions")
                or not is_counted(player) or not all(key in player for key in FORM_FIELDS)):
            continue
        rate = SHIFT_RATE.get(team_pitcher_role(player))
        if rate is None:
            continue
        rng = make_sub_rng(player["seed"], "team_left_three_quarter_form_v1")
        if rng.random() < rate:
            player.update(zip(FORM_FIELDS, draw_three_quarter(rng), strict=True))
