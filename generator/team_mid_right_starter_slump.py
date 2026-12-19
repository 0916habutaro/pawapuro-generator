"""Restore a narrow share of 乱調 among experienced domestic right starters."""
from .tenure_floor import is_counted

NAME = "乱調"
NAMESPACE = "team_mid_right_starter_slump_v1"
PROTECTED = frozenset({NAME, "投手調子安定", "調子安定", "スロースターター"})


def adjust(players, ability_rows, *, make_sub_rng, special_count_bounds,
           is_countable_special, ability_numeric_value):
    reds = {row["name"] for row in ability_rows if row.get("kind") == "red"}
    if NAME not in reds:
        return
    for p in players:
        if (p.get("role") != "投手" or p.get("position") != "先発"
                or p.get("category") != "架空球団用" or not is_counted(p)
                or not (p.get("batting_throwing") or "").startswith("右投")
                or not 8 <= (p.get("npb_years") or 0) <= 10):
            continue
        control = ability_numeric_value(p["abilities"], "コントロール")
        if control is None or not 1 <= control < 70:
            continue
        specials = p["special_abilities"]
        _, high = special_count_bounds(p["category"], p.get("player_class"))
        if (PROTECTED.intersection(specials) or len(reds.intersection(specials)) >= 2
                or sum(is_countable_special(name) for name in specials) >= high):
            continue
        # 全投手の保有率も急に動かさないよう、対象内で段階的に補う。
        chance = 0.25 if control < 50 else 0.18 if control < 60 else 0.12
        if make_sub_rng(p["seed"], NAMESPACE).random() < chance:
            p["special_abilities"] = [*specials, NAME]
