from copy import deepcopy

import app
from generator import team_foreign_first_base_catching as catching


def test_first_base_only_and_unchanged_except_catching():
    p = dict(role="野手", position="一塁手", roster_origin="foreign_import",
             weakness_profile="低走力", uniform_number="00", special_abilities=["プルヒッター"],
             abilities={"捕球": app.ability(47), "守備力": app.ability(48), "パワー": app.ability(76)})
    players = [
        p, {**p, "position": "遊撃手"}, {**p, "roster_origin": "domestic"},
        {**p, "role": "投手"}, {**p, "weakness_profile": "低捕球"},
        {**p, "abilities": {"捕球": app.ability(36)}},
        {**p, "abilities": {"捕球": app.ability(59)}},
        {**p, "abilities": {}},
    ]
    old = deepcopy(players)
    catching.adjust(players, ability=app.ability, ability_numeric_value=app.ability_numeric_value)
    assert players[0]["abilities"]["捕球"] == app.ability(51)
    old[0]["abilities"] = {**old[0]["abilities"], "捕球": app.ability(51)}
    assert players == old


def test_catching_increment_limits_and_monotonicity():
    values = list(range(1, 100))
    assert max(map(catching.catching_increment, values)) == 4
    assert [v + catching.catching_increment(v) for v in values] == sorted(v + catching.catching_increment(v) for v in values)
    assert catching.catching_increment(36) == catching.catching_increment(59) == 0
