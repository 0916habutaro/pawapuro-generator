from copy import deepcopy
from types import SimpleNamespace

import app
from generator import team_foreign_shortstop_power as power


def player(seed, strength, position="遊撃手", origin="foreign_import", role="野手"):
    return {"seed": seed, "position": position, "role": role, "roster_origin": origin, "uniform_number": "7",
            "age": 30, "special_abilities": ["バント○"], "abilities": {"パワー": app.ability(strength), "守備力": app.ability(58)}}


def test_power_only_changes_eligible_shortstops_and_preserves_both_tails():
    data = [
        player(1, 52), player(2, 59), player(3, 51), player(4, 60), player(5, 80),
        player(6, 55, position="一塁手"), player(7, 55, origin="domestic"),
        player(8, 55, role="投手"), player(9, 55),
    ]
    before = deepcopy(data)
    def draw(seed, ns):
        assert ns == power.NAMESPACE
        return SimpleNamespace(random=lambda: .99 if seed == 9 else .0, randint=lambda a,b:b)

    power.adjust(data, ability=app.ability, ability_numeric_value=app.ability_numeric_value, make_sub_rng=draw)
    assert data[2:] == before[2:]
    for a,b,want in zip(before[:2],data[:2],(63,64),strict=True):
        assert b["abilities"]["パワー"] == app.ability(want)
        a["abilities"]["パワー"] = b["abilities"]["パワー"]
        assert a == b
