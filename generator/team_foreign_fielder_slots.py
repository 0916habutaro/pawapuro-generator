"""Exchange foreign and domestic fielding slots without rebuilding the roster."""

POSITION_RATES = {"長打": .82, "バランス": .73, "巧打": .68, "強肩": .58, "守備": .46, "俊足": .32}
NAMESPACE = "team_foreign_first_base_slot_v1"
SOURCE = "遊撃手"
DESTINATION = "一塁手"
INTERMEDIATE = ("三塁手", "二塁手", "外野手")
ACTIVE_APTITUDES = {"○", "◎"}
THRESHOLDS = {
    "遊撃手": {"走力": 55, "肩力": 54, "守備力": 42, "捕球": 38},
    "二塁手": {"走力": 50, "守備力": 45, "捕球": 45},
    "三塁手": {"肩力": 55},
    "外野手": {"走力": 48, "守備力": 37},
}


def candidate_index(players, *, first_base_target, make_sub_rng):
    if first_base_target < 2:
        return None
    fielders = [(i, p) for i, p in enumerate(players)
                if p.get("role") == "野手" and p.get("roster_origin") == "foreign_import"]
    if any(p.get("position") == DESTINATION for _, p in fielders):
        return None
    eligible = []
    for index, p in fielders:
        if p.get("position") != SOURCE:
            continue
        chance = POSITION_RATES.get(p.get("archetype"), 0.0)
        draw = make_sub_rng(p["seed"], NAMESPACE).random()
        if chance > 0 and draw < chance:
            eligible.append((draw / chance, index))
    return min(eligible)[1] if eligible else None


def valid_secondary(player, position, value):
    return (
        player.get("batting_throwing", "").startswith("右投")
        and any(p.get("position") == position and p.get("aptitude") in ACTIVE_APTITUDES
                for p in player.get("sub_positions", ()))
        and all((value(player["abilities"], k) or 0) >= v
                for k, v in THRESHOLDS[position].items())
    )


def plans(players, value):
    domestic = [(i, p) for i, p in enumerate(players)
                if p.get("role") == "野手" and p.get("roster_origin") == "domestic"]
    first = [(i, p) for i, p in domestic if p.get("position") == DESTINATION]
    # Prefer a single existing domestic player; use a second only when both
    # can play their new main position with an already strong secondary rating.
    for i, p in first:
        if valid_secondary(p, SOURCE, value):
            yield [(i, SOURCE)]
    for i, p in first:
        for j, q in domestic:
            mid = q.get("position")
            if mid in INTERMEDIATE and valid_secondary(p, mid, value) and valid_secondary(q, SOURCE, value):
                yield [(i, mid), (j, SOURCE)]
