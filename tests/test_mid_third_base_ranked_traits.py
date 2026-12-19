from copy import deepcopy
from types import SimpleNamespace

import pytest

from generator.mid_third_base_ranked_traits import adjust


def player(**overrides):
    return {
        "role": "野手", "position": "三塁手", "category": "架空球団用", "roster_origin": "domestic",
        "nationality": "日本", "npb_years": 4, "seed": 42, "batting_throwing": "右投右打",
        "abilities": {
            "走力": {"value": 57}, "肩力": {"value": 62}, "守備力": {"value": 53}, "捕球": {"value": 49},
            "ranked_specials": {"走塁": "走塁C", "対左投手": "対左投手D", "送球": "送球C"},
        }, "sub_positions": [{"position": "一塁手"}], "uniform_number": 5, "special_abilities": ["広角打法"],
        **overrides,
    }


@pytest.mark.parametrize("years", [4, 7])
def test_only_two_rank_boundaries_change(years):
    card = player(npb_years=years)
    expected = deepcopy(card)
    old_abilities = card["abilities"]

    adjust([card], lambda *_: SimpleNamespace(random=lambda: 0))
    expected["abilities"]["ranked_specials"].update({"走塁": "走塁D", "対左投手": "対左投手C"})
    assert card == expected
    assert old_abilities["ranked_specials"] == {"走塁": "走塁C", "対左投手": "対左投手D", "送球": "送球C"}


@pytest.mark.parametrize("override", [
    {"npb_years": 3}, {"npb_years": 8}, {"role": "投手"}, {"position": "一塁手"},
    {"category": "架空選手"}, {"nationality": "米国"}, {"roster_origin": "foreign"},
])
def test_unrelated_players_do_not_consume_randomness(override):
    card = player(**override)
    expected = deepcopy(card)
    adjust([card], lambda *_: pytest.fail("out-of-scope card should not draw"))
    assert card == expected


@pytest.mark.parametrize("speed,running,bats,vs_left", [
    (74, "走塁B", "右投右打", "対左投手E"),
    (75, "走塁C", "右投両打", "対左投手D"),
    (None, "走塁C", "右投左打", "対左投手D"),
])
def test_protected_ranks_high_speed_and_batting_sides(speed, running, bats, vs_left):
    card = player(batting_throwing=bats)
    card["abilities"]["走力"] = {"value": speed}
    card["abilities"]["ranked_specials"].update({"走塁": running, "対左投手": vs_left})
    expected = deepcopy(card)
    adjust([card], lambda *_: pytest.fail("out-of-scope card should not draw"))
    assert card == expected


@pytest.mark.parametrize("speed,roll,expected", [(64, .50, "走塁D"), (65, .50, "走塁C"), (74, .24, "走塁D")])
def test_running_adjustment_remains_speed_sensitive(speed, roll, expected):
    card = player(batting_throwing="右投左打")
    card["abilities"]["走力"] = {"value": speed}
    adjust([card], lambda *_: SimpleNamespace(random=lambda: roll))
    assert card["abilities"]["ranked_specials"]["走塁"] == expected
