"""Soften the excess D-power band for team-mode foreign shortstops."""

NAMESPACE = "team_foreign_shortstop_power_v1"
CHANCE = .70


def adjust(players, *, ability, ability_numeric_value, make_sub_rng):
    for player in players:
        if (player.get("roster_origin") != "foreign_import" or player.get("role") != "野手"
                or player.get("position") != "遊撃手"):
            continue
        before = ability_numeric_value(player["abilities"], "パワー")
        if before is None or not 52 <= before <= 59:
            continue
        # Keep the weaker glove-first examples and the existing upper tail.
        rng = make_sub_rng(player["seed"], NAMESPACE)
        if rng.random() >= CHANCE:
            continue
        low = 60 if before < 56 else 61
        after = rng.randint(low, low + 3)
        player["abilities"] = {**player["abilities"], "パワー": ability(after)}
