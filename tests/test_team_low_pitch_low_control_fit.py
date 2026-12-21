from copy import deepcopy
from types import SimpleNamespace

import pytest

from generator import team_low_pitch_low_control_fit as fit


@pytest.mark.parametrize(("control", "primary", "floor", "roll", "overrides", "removed", "draw"), [
    (44, "先発", 2, .599, {}, True, True),
    (44, "先発", 2, .60, {}, False, True),
    (45, "先発", 2, .36, {}, False, True),
    (49, "先発", 2, .349, {}, True, True),
    (49, "先発", 2, .35, {}, False, True),
    (50, "先発", 2, .01, {}, False, False),
    (70, "先発", 2, .01, {}, False, False),
    (40, "先発", 3, .01, {}, False, False),
    (40, "救援", 2, .01, {}, False, False),
    (40, "先発", 2, .01, {"position": "中継ぎ"}, False, False),
    (40, "先発", 2, .01, {"nationality": "米国"}, False, False),
    (40, "先発", 2, .01, {"npb_years": 0}, False, False),
    (40, "先発", 2, .01, {"category":"ドラフト候補用"}, False, False),
    (None, "先発", 2, .01, {}, False, False),
])
def test_only_low_control_starters_with_room_are_adjusted(control, primary, floor, roll, overrides, removed, draw):
    p = {"seed": 8, "role": "投手", "category": "架空球団用", "nationality": "日本", "roster_origin": "domestic",
         "npb_years": 5, "position": "先発", "uniform_number": "19",
         "abilities": {"コントロール": control, "球速": 150},
         "special_abilities": ["打球反応○", fit.LOW_PITCH, "奪三振"], **overrides}
    expected = deepcopy(p)
    if removed:
        expected["special_abilities"].remove(fit.LOW_PITCH)
    calls = []
    def rng(seed, ns):
        calls.append((seed, ns))
        return SimpleNamespace(random=lambda: roll)
    fit.adjust([p], ability_numeric_value=dict.get, team_pitcher_role=lambda _:primary, special_count_bounds=lambda *_: (floor, 8),
               is_countable_special=lambda name: True, make_sub_rng=rng)
    assert p == expected
    assert calls == ([(8, fit.RNG_NAMESPACE)] if draw else [])
