from copy import deepcopy
from types import SimpleNamespace

import pytest

import app
from generator.team_wide_angle_power_fit import NAME, adjust


@pytest.mark.parametrize("power,roll,floor,extra,removed", [
    (59, 0, 1, {}, True), (60, 0, 1, {}, False), (59, 0.72, 1, {}, False),
    (59, 0, 2, {}, False), (59, 0, 1, {"role": "投手"}, False),
    (59, 0, 1, {"category": "ドラフト候補用"}, False),
    (59, 0, 1, {"npb_years": 0}, False),
    (59, 0, 1, {"roster_origin": "foreign_import", "nationality": "米国"}, False),
    (59, 0, 1, {"abilities": {}}, False),
    (59, 0, 1, {"special_abilities": ["初球○"]}, False),
])
def test_team_wide_angle_fit(power, roll, floor, extra, removed):
    p = {
        "role": "野手", "category": "架空球団用", "roster_origin": "domestic", "nationality": "日本",
        "npb_years": 5, "seed": 10, "uniform_number": "51", "position": "外野手",
        "abilities": {"パワー": app.ability(power)}, "special_abilities": [NAME, "初球○"], **extra,
    }
    expected = deepcopy(p)
    if removed:
        expected["special_abilities"].remove(NAME)
    adjust([p], ability_numeric_value=app.ability_numeric_value,
           special_count_bounds=lambda *_: (floor, 5), is_countable_special=lambda n: True,
           make_sub_rng=lambda *_: SimpleNamespace(random=lambda: roll))
    assert p == expected
