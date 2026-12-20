"""Keep Power Hitter on final long-ball profiles without changing the roster."""
from .tenure_floor import is_counted

NAME = "パワーヒッター"
MIN_POWER = 70
MIN_TRAJECTORY = 3
ADD_SALT = "team_power_hitter_power_add_v1"
ADD_EXCLUSIONS = frozenset({"アベレージヒッター", "ラインドライブ"})


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, special_count_bounds,
           is_countable_special, is_special_allowed_for_player, special_rivals, conflicts, include_additions=True):
    """Remove incompatible holders and selectively favor high-power trajectory 4."""
    group_of = {row["name"]: row.get("group", "") for row in ability_rows}
    if not any(row["name"] == NAME and row.get("kind") == "blue" and row.get("target_role") == "野手"
               for row in ability_rows):
        return
    for p in players:
        if (p.get("role") != "野手" or p.get("category") != "架空球団用"
                or not is_counted(p) or not p.get("npb_years")):
            continue
        power = ability_numeric_value(p["abilities"], "パワー")
        trajectory = ability_numeric_value(p["abilities"], "弾道")
        if power is None or trajectory is None:
            continue
        specials = p["special_abilities"]
        if NAME in specials:
            if power < MIN_POWER or trajectory < MIN_TRAJECTORY:
                p["special_abilities"] = [name for name in specials if name != NAME]
            continue
        if (not include_additions or power < 75 or trajectory != 4
                or p.get("weakness_profile") == "低パワー" or ADD_EXCLUSIONS.intersection(specials)
                or special_rivals(specials, NAME, group_of, conflicts)
                or not is_special_allowed_for_player(NAME, "野手", p["position"], p.get("sub_positions", []), None)):
            continue
        _, high = special_count_bounds("架空球団用", p.get("player_class"))
        if sum(is_countable_special(name) for name in specials) >= high:
            continue
        if make_sub_rng(p["seed"], ADD_SALT).random() < (0.15 if power < 80 else 0.30):
            p["special_abilities"] = [*specials, NAME]
