"""Lift the middle of the foreign first-base catching distribution in team mode."""


def catching_increment(value: int) -> int:
    # Preserve the very low and high ends. Smoothly taper on either side.
    return max(0, min(4, value - 36, (60 - value) // 2))


def adjust(players, *, ability, ability_numeric_value):
    for player in players:
        if (player.get("roster_origin") != "foreign_import" or player.get("role") != "野手"
                or player.get("position") != "一塁手" or player.get("weakness_profile") == "低捕球"):
            continue
        value = ability_numeric_value(player["abilities"], "捕球")
        if value is None:
            continue
        delta = catching_increment(value)
        if delta:
            player["abilities"] = {**player["abilities"], "捕球": ability(value + delta)}
