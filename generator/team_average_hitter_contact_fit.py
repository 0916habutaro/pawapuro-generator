"""Tie Average Hitter to final contact without changing roster allocation."""
from .tenure_floor import is_counted

NAME = "アベレージヒッター"
MIN_CONTACT = 60
MIN_ADD_CONTACT = 70
ADD_SALT = "team_average_hitter_contact_add_v1"
ADD_EXCLUSIONS = frozenset({"パワーヒッター", "ラインドライブ", "三振"})


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, special_count_bounds,
           is_countable_special, is_special_allowed_for_player, special_rivals, conflicts, include_additions=True):
    """Change just this trait for domestic team-mode position players."""
    group_of = {row["name"]: row.get("group", "") for row in ability_rows}
    if not any(row["name"] == NAME and row.get("kind") == "blue" and row.get("target_role") == "野手"
               for row in ability_rows):
        return
    for p in players:
        if (p.get("role") != "野手" or p.get("category") != "架空球団用"
                or not is_counted(p) or not p.get("npb_years")):
            continue
        contact = ability_numeric_value(p["abilities"], "ミート")
        if contact is None:
            continue
        specials = p["special_abilities"]
        _, high = special_count_bounds("架空球団用", p.get("player_class"))
        count = sum(is_countable_special(name) for name in specials)
        if NAME in specials:
            # The contact floor takes priority over the class's special-count floor.
            if contact < MIN_CONTACT:
                p["special_abilities"] = [name for name in specials if name != NAME]
            continue
        if (not include_additions or contact < MIN_ADD_CONTACT or count >= high or p.get("weakness_profile") == "低ミート"
                or ADD_EXCLUSIONS.intersection(specials) or special_rivals(specials, NAME, group_of, conflicts)
                or not is_special_allowed_for_player(NAME, "野手", p["position"], p.get("sub_positions", []), None)):
            continue
        if make_sub_rng(p["seed"], ADD_SALT).random() < (0.22 if contact < 75 else 0.35):
            p["special_abilities"] = [*specials, NAME]
