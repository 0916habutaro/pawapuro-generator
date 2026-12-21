from copy import deepcopy
from types import SimpleNamespace

import pytest

from generator import team_line_drive_power_fit as fit


@pytest.mark.parametrize(("power", "trajectory", "roll", "floor", "override", "removed", "draw"), [
    (49, 2, .59, 2, {}, True, True),
    (49, 2, .60, 2, {}, False, True),
    (47, 1, .10, 2, {}, True, True),
    (49, 3, .05, 3, {}, False, False),
    (50, 2, .05, 2, {}, False, False),
    (None, 2, .05, 2, {}, False, False),
    (41, 2, .05, 2, {"nationality": "米国"}, False, False),
    (41, 2, .05, 2, {"role": "投手"}, False, False),
    (41, 2, .05, 2, {"category": "ドラフト候補用"}, False, False),
    (41, 2, .05, 2, {"npb_years": 0}, False, False),
])
def test_low_power_line_drive_is_soft_and_respects_class_floor(power, trajectory, roll, floor, override, removed, draw):
    p = {"seed": 8, "role": "野手", "category": "架空球団用", "nationality": "日本", "roster_origin": "domestic",
         "npb_years": 5, "uniform_number": "19", "abilities": {"パワー": power, "弾道": trajectory},
         "special_abilities": ["チャンスメイク", fit.NAME, "かく乱"], **override}
    expected = deepcopy(p)
    if removed:
        expected["special_abilities"].remove(fit.NAME)
    calls = []
    def rng(seed, ns):
        calls.append((seed, ns))
        return SimpleNamespace(random=lambda: roll)
    fit.adjust([p], ability_numeric_value=dict.get, special_count_bounds=lambda *_: (floor, 8),
               is_countable_special=lambda name: True, make_sub_rng=rng)
    assert p == expected
    assert calls == ([(8, fit.RNG_NAMESPACE)] if draw else [])
