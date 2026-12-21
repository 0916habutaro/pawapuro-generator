from copy import deepcopy
from types import SimpleNamespace

import pytest

from generator import team_disruption_speed_fit as fit


def hitter(speed, **kwargs):
    return {"seed": 10, "role": "野手", "category": "架空球団用", "nationality": "日本",
            "roster_origin": "domestic", "npb_years": 4, "player_class": "一軍主力級",
            "abilities": {"走力": speed, "守備力": 58}, "special_abilities": ["バント○", fit.NAME, "粘り打ち"],
            "uniform_number": "19", **kwargs}


def run(p, minimum, roll):
    calls = []
    def rng(seed, namespace):
        calls.append((seed, namespace))
        return SimpleNamespace(random=lambda: roll)
    fit.adjust([p], ability_numeric_value=dict.get, special_count_bounds=lambda *_: (minimum, 8),
               is_countable_special=lambda _: True, make_sub_rng=rng)
    return calls


@pytest.mark.parametrize(("speed", "minimum", "roll", "removed", "rolled"), [
    (59,3,.99,True,False), (60,2,.49,True,True), (60,3,.01,False,False),
    (69,2,.50,False,True), (69,2,.01,True,True), (70,2,.01,False,False), (None,2,.01,False,False),
])
def test_removal_only_changes_the_named_trait(speed, minimum, roll, removed, rolled):
    p = hitter(speed)
    expected = deepcopy(p)
    if removed:
        expected["special_abilities"].remove(fit.NAME)
    assert run(p, minimum, roll) == ([(10, fit.RNG_NAMESPACE)] if rolled else [])
    assert p == expected


@pytest.mark.parametrize("extra", [{"role": "投手"}, {"nationality": "米国"}, {"npb_years": 0},
    {"roster_origin": "foreign_import"}, {"category": "ドラフト候補用"}, {"special_abilities": ["粘り打ち"]}])
def test_untargeted_cards_unchanged(extra):
    p = hitter(40, **extra)
    original = deepcopy(p)
    assert not run(p, 2, .01)
    assert p == original
